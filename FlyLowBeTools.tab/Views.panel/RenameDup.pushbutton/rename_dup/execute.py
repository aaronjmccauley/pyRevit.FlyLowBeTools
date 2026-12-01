# -*- coding: utf-8 -*-
"""Make the changes in the model. IronPython only.

Runs from the launching script after the window closes, so it is inside
Revit's API context. The whole batch is one TransactionGroup (one Ctrl+Z).
Each item gets its own transaction: a failure rolls back that item only
and is reported, and the rest carry on.
"""
import math

from Autodesk.Revit.DB import (
    BuiltInParameter, ElementId, ElementTransformUtils,
    FailureProcessingResult, FailureSeverity, Group, IFailuresPreprocessor,
    SheetDuplicateOption, StorageType, Transaction, TransactionGroup,
    TransactionStatus, XYZ,
)
from System.Collections.Generic import List

from flylow_rename import plan
from rename_dup import APP_NAME
from rename_dup.collect import (
    VIEW_OPTION_ENUMS, eid_value, make_eid, name_of, set_name,
)

# (sheet detailing, placed views option) -> SheetDuplicateOption member name
_SHEET_OPTIONS = {
    (False, "none"): "DuplicateEmptySheet",
    (True, "none"): "DuplicateSheetWithDetailing",
    (True, "duplicate"): "DuplicateSheetWithViewsOnly",
    (True, "detailing"): "DuplicateSheetWithViewsAndDetailing",
    (True, "dependent"): "DuplicateSheetWithViewsAsDependent",
}


def sheet_option(settings):
    views = settings.get("sheet_views", "none")
    detailing = plan.effective_sheet_detailing(settings)
    name = _SHEET_OPTIONS[(detailing, views)]
    option = getattr(SheetDuplicateOption, name, None)
    if option is None:
        raise RuntimeError(u"This Revit version has no sheet option "
                           u"{0}".format(name))
    return option


class _QuietFailures(IFailuresPreprocessor):
    """Dismiss warnings (no Revit pop-ups mid-batch) and record errors,
    which roll the item's transaction back."""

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


class Result(object):
    def __init__(self):
        self.created = {"view": 0, "legend": 0, "schedule": 0, "sheet": 0,
                        "model_group": 0, "detail_group": 0}
        self.renamed = 0
        self.placed_renamed = 0
        self.parts_renamed = 0    # attached detail groups renamed on copies
        self.nested_made = 0      # nested group types copied
        self.swapped = 0          # placed groups moved to a new type
        self.failures = []      # (row display, reason)
        self.notes = []         # things worth knowing that aren't failures
        self.new_ids = []


def _transaction(doc, label):
    t = Transaction(doc, u"{0}: {1}".format(APP_NAME, label)[:200])
    options = t.GetFailureHandlingOptions()
    quiet = _QuietFailures()
    options.SetFailuresPreprocessor(quiet)
    options.SetClearAfterRollback(True)
    t.SetFailureHandlingOptions(options)
    return t, quiet


def _run_one(doc, label, func, result, row):
    """Run func() in its own transaction; record a failure on any error."""
    t, quiet = _transaction(doc, label)
    t.Start()
    try:
        func()
    except Exception as err:
        if t.HasStarted() and not t.HasEnded():
            t.RollBack()
        result.failures.append((row["old"], _reason(err)))
        return False
    status = t.Commit()
    if status != TransactionStatus.Committed:
        reason = u"; ".join(quiet.errors) or u"Revit rolled it back"
        result.failures.append((row["old"], reason))
        return False
    return True


def _reason(err):
    text = u"{0}".format(getattr(err, "Message", None) or err)
    return text.strip().splitlines()[0] if text.strip() else u"Unknown error"


def run(doc, collector, items, rows, settings):
    """Apply the plan. Returns a Result."""
    result = Result()
    group = TransactionGroup(doc, APP_NAME)
    group.Start()
    try:
        if settings.get("mode") == "rename":
            _rename_all(doc, collector, items, rows, result)
        else:
            _duplicate_all(doc, collector, rows, settings, result)
    except Exception:
        # Unexpected error (item failures are caught per item): undo the
        # whole batch so the model is left as it was.
        group.RollBack()
        raise
    group.Assimilate()
    return result


# ----- duplicate ---------------------------------------------------------------

def _duplicate_all(doc, collector, rows, settings, result):
    children = {}
    for row in rows:
        if row["parent"]:
            children.setdefault(row["parent"], []).append(row)
    for row in rows:
        if row["parent"] or row["status"] != "ok":
            continue
        source = collector.element(row["id"])
        if source is None:
            result.failures.append((row["old"], u"No longer in the model"))
            continue
        if row["kind"] == "sheet":
            def work(row=row, source=source):
                _duplicate_sheet(doc, collector, source, row,
                                 children.get(row["key"], []), settings,
                                 result)
        elif row["kind"] in plan.GROUP_KINDS:
            def work(row=row, source=source):
                _duplicate_group(doc, collector, source, row,
                                 children.get(row["key"], []), settings,
                                 result)
        else:
            def work(row=row, source=source):
                option = VIEW_OPTION_ENUMS[row["option_key"]]
                new = doc.GetElement(source.Duplicate(option))
                new.Name = row["new_name"]
                result.new_ids.append(eid_value(new.Id))
        if _run_one(doc, row["new"], work, result, row):
            result.created[row["kind"]] += 1


def _duplicate_sheet(doc, collector, source, row, child_rows, settings,
                     result):
    new = doc.GetElement(source.Duplicate(sheet_option(settings)))
    new.SheetNumber = row["new_number"]
    new.Name = row["new_name"]
    result.new_ids.append(eid_value(new.Id))
    if not child_rows:
        return
    doc.Regenerate()
    originals = dict((p["id"], p) for p in collector.placed(
        collector.by_id[row["id"]]))
    wanted = dict((r["id"], r) for r in child_rows if r["status"] == "ok")
    unclaimed = dict(originals)
    for vp_id in new.GetAllViewports():
        viewport = doc.GetElement(vp_id)
        view = doc.GetElement(viewport.ViewId)
        if view is None or eid_value(view.Id) in originals:
            continue   # legend, or a view Revit didn't copy
        center = viewport.GetBoxCenter()
        match = _nearest(unclaimed, u"{0}".format(view.ViewType),
                         (center.X, center.Y))
        if match is None:
            result.notes.append(u"{0}: a copied view on {1} couldn't be "
                                u"matched and keeps Revit's name ({2})"
                                .format(row["new"], row["new_number"],
                                        view.Name))
            continue
        del unclaimed[match["id"]]
        child = wanted.get(match["id"])
        if child is None:
            continue
        try:
            view.Name = child["new_name"]
            result.placed_renamed += 1
        except Exception as err:
            result.failures.append((child["old"], u"Copied, but not renamed "
                                    u"({0}); it's called {1}".format(
                                        _reason(err), view.Name)))


def _nearest(candidates, view_type, point):
    """The original placed view of the same type closest to point."""
    best, best_d = None, None
    for item in candidates.values():
        if item.get("view_type") != view_type:
            continue
        cx, cy = item["center"]
        d = math.hypot(cx - point[0], cy - point[1])
        if best_d is None or d < best_d:
            best, best_d = item, d
    return best


# ----- groups ------------------------------------------------------------------
#
# A group type is copied with ElementType.Duplicate. The copy points at the
# same nested group types as the original, and the API has no "edit group"
# mode, so giving it its own nested copies means rebuilding it: place the
# copy, ungroup it, switch each nested group to a copied nested type, group
# the elements again (a new type) and give that type the copy's name.
# Known side effects of the rebuild, reported in the summary:
#   - Revit picks the rebuilt group's origin, so it can move. Swapped
#     instances are moved to make up for it.
#   - the rebuilt type has no attached detail groups.
#   - type parameters are copied across, but only writable ones.

_NAME_PARAMS = (BuiltInParameter.SYMBOL_NAME_PARAM,
                BuiltInParameter.ALL_MODEL_TYPE_NAME)


def _duplicate_group(doc, collector, source, row, child_rows, settings,
                     result):
    attached = [r for r in child_rows if r["kind"] == "attached_group"]
    nested = [r for r in child_rows if r["kind"] == "nested_group"
              and r["status"] == "ok"]
    before = _attached_ids(source)
    new = source.Duplicate(row["new_name"])
    doc.Regenerate()
    origin = None
    if nested:
        new, origin = _rebuild_with_nested(doc, new, row, nested, result)
        if attached:
            result.notes.append(u"{0}: rebuilt to copy its nested groups, "
                                u"so it has no attached detail groups"
                                .format(row["new"]))
    elif attached:
        _rename_attached(doc, new, before, attached, row, result)
    result.new_ids.append(eid_value(new.Id))
    if row["copy"] == 1 and settings.get("group_swap"):
        _swap(doc, collector, row, new, origin, result)


def _attached_ids(group_type):
    try:
        return set(eid_value(i) for i in
                   group_type.GetAvailableAttachedDetailGroupTypeIds())
    except Exception:
        return set()


def _rename_attached(doc, new, before, attached_rows, row, result):
    """Rename the attached detail groups Revit made for the copy. They're
    matched to the originals by name (Revit's copy starts with the
    original's name, or is the only one left)."""
    made = [doc.GetElement(make_eid(i))
            for i in _attached_ids(new) - before]
    made = [m for m in made if m is not None]
    if not made:
        result.notes.append(u"{0}: Revit didn't copy its attached detail "
                            u"groups".format(row["new"]))
        return
    left = list(made)
    pending = []
    for child in attached_rows:
        old = child["old"].lower()
        match = None
        for candidate in left:
            if name_of(candidate).lower().startswith(old):
                match = candidate
                break
        if match is None:
            pending.append(child)
            continue
        left.remove(match)
        _rename_part(match, child, result)
    if len(pending) == 1 and len(left) == 1:
        _rename_part(left[0], pending[0], result)
        pending, left = [], []
    for child in pending:
        result.notes.append(u"{0}: an attached detail group copied from {1} "
                            u"couldn't be matched and keeps Revit's name"
                            .format(row["new"], child["old"]))


def _rename_part(element, child, result):
    if child["status"] != "ok":
        return
    try:
        set_name(element, child["new_name"])
        result.parts_renamed += 1
    except Exception as err:
        result.failures.append((child["old"], u"Copied, but not renamed "
                                u"({0}); it's called {1}".format(
                                    _reason(err), name_of(element))))


def _rebuild_with_nested(doc, copy_type, row, nested_rows, result):
    """Give copy_type its own copies of its nested group types. Returns
    (the rebuilt type, its origin offset as an XYZ)."""
    wanted = dict((r["id"], r) for r in nested_rows)
    temp = doc.Create.PlaceGroup(XYZ.Zero, copy_type)
    doc.Regenerate()
    members = list(temp.UngroupMembers())
    made = {}
    for member_id in members:
        member = doc.GetElement(member_id)
        if not isinstance(member, Group):
            continue
        old_type = member.GroupType
        child = wanted.get(eid_value(old_type.Id))
        if child is None:
            continue
        if child["id"] not in made:
            made[child["id"]] = old_type.Duplicate(child["new_name"])
            result.nested_made += 1
        member.GroupType = made[child["id"]]
    doc.Regenerate()
    members = [m for m in members if doc.GetElement(m) is not None]
    group = doc.Create.NewGroup(List[ElementId](members))
    rebuilt = group.GroupType
    _copy_type_params(copy_type, rebuilt)
    name = name_of(copy_type)
    doc.Delete(copy_type.Id)
    set_name(rebuilt, name)
    origin = group.Location.Point
    doc.Delete(group.Id)     # the type should stay; only this instance goes
    if not rebuilt.IsValidObject:
        raise RuntimeError(u"Revit removed the rebuilt group type with its "
                           u"temporary instance")
    return rebuilt, origin


def _copy_type_params(source, target):
    skip = set(int(p) for p in _NAME_PARAMS)
    for param in source.Parameters:
        try:
            if param.IsReadOnly or not param.HasValue:
                continue
            if eid_value(param.Id) in skip:
                continue
            other = target.get_Parameter(param.Definition)
            if other is None or other.IsReadOnly:
                continue
            kind = param.StorageType
            if kind == StorageType.String:
                other.Set(param.AsString() or u"")
            elif kind == StorageType.Integer:
                other.Set(param.AsInteger())
            elif kind == StorageType.Double:
                other.Set(param.AsDouble())
            elif kind == StorageType.ElementId:
                other.Set(param.AsElementId())
        except Exception:
            pass    # best effort: a value Revit won't take is left as is


def _swap(doc, collector, row, new_type, origin, result):
    """Move the placed groups selected at the start to the new type. If
    the type was rebuilt, its origin moved, so each group is moved by the
    same offset (turned with the group) to stay where it was."""
    for group_id in collector.selected_instances(row["id"]):
        group = doc.GetElement(make_eid(group_id))
        if group is None:
            continue
        try:
            group.GroupType = new_type
            if origin is not None and not origin.IsZeroLength():
                ElementTransformUtils.MoveElement(
                    doc, group.Id, _turned(origin, group))
            result.swapped += 1
        except Exception as err:
            result.failures.append((u"{0} (placed)".format(row["old"]),
                                    u"Not swapped: {0}".format(
                                        _reason(err))))


def _turned(offset, group):
    try:
        angle = group.Location.Rotation
    except Exception:
        angle = 0.0
    c, s = math.cos(angle), math.sin(angle)
    return XYZ(offset.X * c - offset.Y * s, offset.X * s + offset.Y * c,
               offset.Z)


# ----- rename only -------------------------------------------------------------

def _set_names(element, row, name=None, number=None):
    if row["kind"] == "sheet":
        element.SheetNumber = number if number is not None \
            else row["new_number"]
    set_name(element, name if name is not None else row["new_name"])


def _rename_all(doc, collector, items, rows, result):
    ok = [r for r in rows if r["status"] == "ok"]
    if not plan.swap_needed(ok, items):
        for row in ok:
            element = collector.element(row["id"])
            if element is None:
                result.failures.append((row["old"],
                                        u"No longer in the model"))
                continue
            if _run_one(doc, row["new"],
                        lambda e=element, r=row: _set_names(e, r),
                        result, row):
                result.renamed += 1
        return

    # Names swap between items (A -> B while B -> A): park every item on a
    # temporary name first, then give each its final name. One transaction,
    # so a failure puts the item back to its old name.
    t, quiet = _transaction(doc, u"rename")
    t.Start()
    parked = []
    for row in ok:
        element = collector.element(row["id"])
        item = collector.by_id[row["id"]]
        if element is None:
            result.failures.append((row["old"], u"No longer in the model"))
            continue
        tmp = u" rdtmp{0}".format(row["id"])   # safe in names and numbers
        try:
            _set_names(element, row, item["name"] + tmp,
                       (item.get("number") or u"") + tmp)
            parked.append((element, row, item))
        except Exception as err:
            result.failures.append((row["old"], _reason(err)))
    for element, row, item in parked:
        try:
            _set_names(element, row)
            result.renamed += 1
        except Exception as err:
            result.failures.append((row["old"], _reason(err)))
            try:
                _set_names(element, row, item["name"], item.get("number"))
            except Exception:
                result.notes.append(u"{0} was left as {1}".format(
                    row["old"], name_of(element)))
    if t.Commit() != TransactionStatus.Committed:
        result.renamed = 0
        result.failures.append((u"Rename", u"; ".join(quiet.errors)
                                or u"Revit rolled the renames back"))
