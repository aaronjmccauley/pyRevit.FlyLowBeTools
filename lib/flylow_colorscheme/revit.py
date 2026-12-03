# -*- coding: utf-8 -*-
"""ColorSchemeCopy: Revit side. IronPython only.

Reads every colour scheme for Areas, Rooms and Spaces into plain groups
(flylow_colorscheme.groups), checks each target before anything changes,
then copies one target at a time, each in its own transaction so one
failure doesn't spoil the rest. The caller wraps the run in one
TransactionGroup, so it is one undo step.

A scheme can't change category or area scheme, so a target with no scheme
of the chosen name gets one by duplicating an existing scheme there
(ColorFillScheme.Duplicate), which is then rewritten.
"""
import clr

from Autodesk.Revit.DB import (
    AreaScheme, BuiltInCategory, BuiltInParameter, CheckoutStatus, Color,
    ColorFillScheme, ColorFillSchemeEntry, ElementId, FailureProcessingResult,
    FailureSeverity, FilteredElementCollector, IFailuresPreprocessor,
    LabelUtils, ParameterElement, StorageType, Transaction,
    TransactionStatus, WorksharingUtils,
)
import System
from System.Collections.Generic import List

from flylow_colorscheme import APP_NAME, entries as E, groups as G

KIND_CATEGORY = {
    "areas": BuiltInCategory.OST_Areas,
    "rooms": BuiltInCategory.OST_Rooms,
    "spaces": BuiltInCategory.OST_MEPSpaces,
}

STORAGE_NAME = {
    StorageType.String: "string",
    StorageType.Integer: "integer",
    StorageType.Double: "double",
    StorageType.ElementId: "elementid",
}


# ----- small helpers ------------------------------------------------------------

def id_int(eid):
    try:
        return eid.Value          # Revit 2024+
    except AttributeError:
        return eid.IntegerValue


def eid(value):
    return ElementId(System.Int64(value))


def _category_int(bic):
    return int(bic)


class _Quiet(IFailuresPreprocessor):
    """Dismiss warnings; record errors, which roll the transaction back."""

    def __init__(self):
        self.errors = []

    def PreprocessFailures(self, accessor):
        has_error = False
        for failure in accessor.GetFailureMessages():
            if failure.GetSeverity() == FailureSeverity.Warning:
                accessor.DeleteWarning(failure)
            else:
                has_error = True
                self.errors.append(failure.GetDescriptionText())
        if has_error:
            return FailureProcessingResult.ProceedWithRollBack
        return FailureProcessingResult.Continue


def transaction(doc, label):
    t = Transaction(doc, u"{0}: {1}".format(APP_NAME, label))
    options = t.GetFailureHandlingOptions()
    quiet = _Quiet()
    options.SetFailuresPreprocessor(quiet)
    options.SetClearAfterRollback(True)
    t.SetFailureHandlingOptions(options)
    return t, quiet


def owner_of(doc, element_id):
    """Who else is editing the element, or None."""
    try:
        if WorksharingUtils.GetCheckoutStatus(doc, element_id) == \
                CheckoutStatus.OwnedByOtherUser:
            return WorksharingUtils.GetWorksharingTooltipInfo(
                doc, element_id).Owner or u"another user"
    except Exception:
        pass
    return None


def param_name(doc, param_id):
    """A parameter's name from its id: built-in or project/shared."""
    value = id_int(param_id)
    if value < 0:
        try:
            bip = System.Enum.ToObject(BuiltInParameter, int(value))
            return LabelUtils.GetLabelFor(bip)
        except Exception:
            pass
    element = doc.GetElement(param_id)
    if isinstance(element, ParameterElement):
        try:
            return element.GetDefinition().Name
        except Exception:
            pass
    return u"parameter {0}".format(value)


def param_info(doc, param_id):
    return {"id": id_int(param_id), "name": param_name(doc, param_id)}


# ----- reading ------------------------------------------------------------------

def read_groups(doc):
    """Every Areas (one per area scheme), Rooms and Spaces group, sorted as
    Revit lists them, with their colour schemes. Groups with no scheme are
    listed too, so the window can say why they can't take a copy."""
    kind_of = dict((_category_int(b), k) for k, b in KIND_CATEGORY.items())
    groups = {}
    area_names = {}
    collector = FilteredElementCollector(doc)
    for scheme in collector.OfClass(clr.GetClrType(AreaScheme)):
        area_names[id_int(scheme.Id)] = scheme.Name
    for key_int, name in area_names.items():
        key = (_category_int(KIND_CATEGORY["areas"]), key_int)
        groups[key] = {"key": key, "kind": "areas",
                       "label": G.label("areas", name), "schemes": []}
    for kind in ("rooms", "spaces"):
        key = (_category_int(KIND_CATEGORY[kind]), -1)
        groups[key] = {"key": key, "kind": kind, "label": G.label(kind),
                       "schemes": []}

    schemes = FilteredElementCollector(doc).OfClass(
        clr.GetClrType(ColorFillScheme))
    for scheme in schemes:
        cat = id_int(scheme.CategoryId)
        kind = kind_of.get(cat)
        if kind is None:
            continue    # Ducts, Pipes, HVAC Zones: out of scope
        area = id_int(scheme.AreaSchemeId) if kind == "areas" else -1
        group = groups.get((cat, area))
        if group is None:
            continue
        group["schemes"].append({"id": id_int(scheme.Id),
                                 "name": scheme.Name,
                                 "by_range": bool(scheme.IsByRange)})
    out = G.sort_groups(groups.values())
    for group in out:
        group["schemes"] = G.sort_schemes(group["schemes"])
    return out


def _color(entry):
    try:
        c = entry.Color
        if c is not None and c.IsValid:
            return (int(c.Red), int(c.Green), int(c.Blue))
    except Exception:
        pass
    return None


def _value(entry, storage):
    if storage == "string":
        return entry.GetStringValue()
    if storage == "integer":
        return entry.GetIntegerValue()
    if storage == "double":
        return entry.GetDoubleValue()
    return id_int(entry.GetElementIdValue())


def read_entries(scheme):
    """The scheme's entries as plain dicts (flylow_colorscheme.entries)."""
    out = []
    for entry in scheme.GetEntries():
        storage = STORAGE_NAME.get(entry.StorageType)
        if storage is None:
            continue
        out.append({
            "storage": storage,
            "value": _value(entry, storage),
            "color": _color(entry),
            "pattern": id_int(entry.FillPatternId),
            "visible": bool(entry.IsVisible),
            "caption": entry.Caption,
            "in_use": bool(entry.IsInUse),
        })
    return out


def read_source(doc, scheme_id):
    scheme = doc.GetElement(eid(scheme_id))
    return {
        "id": scheme_id,
        "name": scheme.Name,
        "title": scheme.Title,
        "param": param_info(doc, scheme.ParameterDefinition),
        "storage": STORAGE_NAME.get(scheme.StorageType),
        "by_range": bool(scheme.IsByRange),
        "links": _linked(scheme),
        "entries": read_entries(scheme),
    }


def _linked(scheme):
    try:
        return bool(scheme.IsLinkedFilesIncluded)
    except Exception:
        return None


def supported_params(doc, scheme):
    return [param_info(doc, pid) for pid in scheme.GetSupportedParameterIds()]


# ----- checking -----------------------------------------------------------------

def plan_targets(doc, source, targets, name):
    """(jobs, problems) for the picked target groups, before any change.

    jobs: [{"group", "action", "scheme_id" (existing or base), "param"}];
    problems: [(label, reason)].
    """
    jobs, problems = [], []
    pname = source["param"]["name"]
    for group in targets:
        act, existing = G.action(group, name, source["id"])
        if act == G.SKIP_SOURCE:
            problems.append((group["label"], u"that's the source scheme; "
                             u"pick another name to copy within it"))
            continue
        if act == G.NO_BASE:
            problems.append((group["label"], u"has no colour scheme to "
                             u"start from. Open Edit Color Scheme on it "
                             u"once, then run again"))
            continue
        ref = existing if act == G.UPDATE else G.base_scheme(group)
        scheme = doc.GetElement(eid(ref["id"]))
        if act == G.UPDATE:
            if scheme.IsByRange:
                problems.append((group["label"], u"“{0}” is By range; "
                                 u"v0.1 writes By value schemes "
                                 u"only".format(existing["name"])))
                continue
            owner = owner_of(doc, scheme.Id)
            if owner:
                problems.append((group["label"], u"“{0}” is being "
                                 u"edited by {1}".format(existing["name"],
                                                          owner)))
                continue
        param = G.match_parameter(source["param"],
                                  supported_params(doc, scheme))
        if param is None:
            problems.append((group["label"], u"has no “{0}” "
                             u"parameter to colour by".format(pname)))
            continue
        jobs.append({"group": group, "action": act, "scheme_id": ref["id"],
                     "param": param})
    return jobs, problems


# ----- writing ------------------------------------------------------------------

_STORAGE_TYPE = dict((v, k) for k, v in STORAGE_NAME.items())


def _revit_entry(data, storage):
    entry = ColorFillSchemeEntry(_STORAGE_TYPE[storage])
    value = data["value"]
    if storage == "string":
        entry.SetStringValue(value or u"")
    elif storage == "integer":
        entry.SetIntegerValue(int(value))
    elif storage == "double":
        entry.SetDoubleValue(float(value))
    else:
        entry.SetElementIdValue(eid(value))
    if data.get("color"):
        r, g, b = data["color"]
        entry.Color = Color(System.Byte(r), System.Byte(g), System.Byte(b))
    if data.get("pattern") is not None and data["pattern"] >= 0:
        entry.FillPatternId = eid(data["pattern"])
    entry.IsVisible = bool(data.get("visible", True))
    if data.get("caption"):
        try:
            entry.Caption = data["caption"]
        except Exception:
            pass
    return entry


def _set_entries(scheme, plan, storage):
    entries = List[ColorFillSchemeEntry]()
    for data in plan["entries"]:
        if data["storage"] == storage:
            entries.Add(_revit_entry(data, storage))
    scheme.SetEntries(entries)


def copy_one(doc, source, job, name, mode):
    """Copy the source into one target group, in its own transaction.

    Returns a result dict for hints.target_line; never raises.
    """
    t, quiet = transaction(doc, job["group"]["label"])
    t.Start()
    try:
        result = _copy(doc, source, job, name, mode)
    except Exception as exc:
        t.RollBack()
        return {"status": "failed", "name": name,
                "reason": u"{0}".format(exc).strip() or u"see details"}
    if t.Commit() != TransactionStatus.Committed:
        return {"status": "failed", "name": name,
                "reason": u"; ".join(quiet.errors) or u"Revit rolled it back"}
    return result


def _copy(doc, source, job, name, mode):
    base = doc.GetElement(eid(job["scheme_id"]))
    if job["action"] == G.CREATE:
        if not base.IsValidSchemeName(name):
            raise ValueError(u"Revit won't take “{0}” as a scheme "
                             u"name".format(name))
        target = doc.GetElement(base.Duplicate(name))
        status = "created"
    else:
        target = base
        status = "updated"

    changed_param = id_int(target.ParameterDefinition) != job["param"]["id"]
    if changed_param:
        target.ParameterDefinition = eid(job["param"]["id"])  # clears entries
    if target.IsByRange:
        try:
            target.IsByRange = False
        except Exception:
            raise ValueError(u"the scheme is By range and Revit won't "
                             u"switch it to By value")
    storage = STORAGE_NAME.get(target.StorageType)
    if storage != source["storage"]:
        raise ValueError(u"“{0}” holds a different kind of value "
                         u"here".format(job["param"]["name"]))
    try:
        target.Title = source["title"]
    except Exception:
        pass
    if source["links"] is not None:
        try:
            target.IsLinkedFilesIncluded = source["links"]
        except Exception:
            pass

    plan = E.plan(source["entries"], read_entries(target), mode)
    if status == "created" or changed_param or E.changes_anything(plan):
        _set_entries(target, plan, storage)
    plan.pop("entries")
    plan.update({"status": status, "name": name,
                 "parameter_changed": changed_param})
    return plan
