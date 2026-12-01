# -*- coding: utf-8 -*-
"""Read the model: which items can be duplicated or renamed. IronPython only.

Turns views, sheets and group types into the plain item dicts that
flylow_rename.plan works on (see its module docstring). Expensive details (placed views,
parameter values, owners) are read only for the items the user ticks, and
cached.
"""
import traceback

from Autodesk.Revit.DB import (
    BuiltInCategory, BuiltInParameter, CheckoutStatus, Element, ElementId,
    FilteredElementCollector, Group, GroupType, View, ViewDuplicateOption,
    ViewSchedule, ViewSheet, ViewType, Viewport, WorksharingUtils,
)

from pyrevit import script

from flylow_rename import plan

VIEW_OPTION_ENUMS = {
    "duplicate": ViewDuplicateOption.Duplicate,
    "detailing": ViewDuplicateOption.WithDetailing,
    "dependent": ViewDuplicateOption.AsDependent,
}

# View types that never appear as duplicatable Project Browser items.
_SKIP_TYPES = set(["ProjectBrowser", "SystemBrowser", "Internal", "Undefined",
                   "Report", "CostReport", "LoadsReport", "PresureLossReport",
                   "PanelSchedule", "SystemsAnalysisReport"])

KIND_LABELS = {"view": u"View", "legend": u"Legend", "schedule": u"Schedule",
               "sheet": u"Sheet", "model_group": u"Model group",
               "detail_group": u"Detail group",
               "attached_group": u"Attached detail group",
               "nested_group": u"Nested group"}

# Group kind -> uniqueness group for its type names (see plan docstring).
GROUP_NAME_KEYS = {"model_group": "ModelGroup", "nested_group": "ModelGroup",
                   "detail_group": "DetailGroup",
                   "attached_group": "AttachedDetailGroup"}

# Group type category -> kind. Group types are collected one category at a
# time, so no element's Category property needs reading.
_GROUP_CATEGORIES = (
    (BuiltInCategory.OST_IOSModelGroups, "model_group"),
    (BuiltInCategory.OST_IOSDetailGroups, "detail_group"),
    (BuiltInCategory.OST_IOSAttachedDetailGroups, "attached_group"),
)


def eid_value(element_id):
    """An ElementId's number (Value in 2024+, IntegerValue before)."""
    if hasattr(element_id, "Value"):
        return element_id.Value
    return element_id.IntegerValue


def make_eid(value):
    from System import Int64
    return ElementId(Int64(value))


def _valid(element_id):
    return element_id is not None and element_id != ElementId.InvalidElementId


def _type_label(view):
    """Readable view type, e.g. 'Floor Plan' from FloorPlan."""
    raw = u"{0}".format(view.ViewType)
    out = u""
    for i, ch in enumerate(raw):
        if i and ch.isupper() and not raw[i - 1].isupper():
            out += u" "
        out += ch
    return out.replace(u"Three D", u"3D").replace(u"Engineering Plan",
                                                  u"Structural Plan")


def _param_text(element, built_in):
    try:
        param = element.get_Parameter(built_in)
        if param is not None and param.HasValue:
            return param.AsString() or param.AsValueString()
    except Exception:
        pass
    return None


def _kind(view):
    """'view' | 'legend' | 'schedule' | 'sheet', or None to leave it out."""
    if view.IsTemplate:
        return None
    vtype = u"{0}".format(view.ViewType)
    if vtype in _SKIP_TYPES:
        return None
    if isinstance(view, ViewSheet):
        return None if view.IsPlaceholder else "sheet"
    if isinstance(view, ViewSchedule):
        if view.IsTitleblockRevisionSchedule or view.IsInternalKeynoteSchedule:
            return None
        return "schedule"
    if view.ViewType == ViewType.Legend:
        return "legend"
    return "view"


def name_of(element):
    """An element's name. IronPython can't read .Name on element types
    (GroupType and others raise AttributeError), so go through Element."""
    return Element.Name.__get__(element)


def set_name(element, name):
    """Set an element's name; see name_of."""
    Element.Name.__set__(element, name)


def _group(view, kind):
    if kind == "sheet":
        return None
    if kind == "schedule":
        return u"Schedule"
    return u"{0}".format(view.ViewType)


class Collector(object):
    """Every eligible item in the document, plus lazy details."""

    def __init__(self, doc):
        self.doc = doc
        self.items = []
        self.by_id = {}
        self._names = {}
        self._numbers = set()
        self._placed = {}
        self._details_done = set()
        self._owners = {}
        self._selected_groups = {}   # group type id -> placed instance ids
        self.top_ids = set()         # ids listed in the Items list
        for view in FilteredElementCollector(doc).OfClass(View):
            self._add(view)
        for built_in, kind in _GROUP_CATEGORIES:
            collector = (FilteredElementCollector(doc).OfClass(GroupType)
                         .OfCategory(built_in))
            for group_type in collector:
                self._add_group(group_type, kind)
        self.items.sort(key=lambda i: (i["sort"], i["display"].lower()))

    # ----- reading ----------------------------------------------------------

    def _add(self, view):
        try:
            kind = _kind(view)
            group = _group(view, kind) if kind else u"{0}".format(
                view.ViewType)
            name = view.Name
        except Exception:
            return
        if isinstance(view, ViewSheet):
            self._numbers.add(view.SheetNumber)
        elif group:
            # Templates count too: being conservative only costs a warning.
            self._names.setdefault(group, set()).add(name)
        if kind is None:
            return
        item = self._item(view, kind, group)
        self._list(item)

    def _list(self, item):
        self.items.append(item)
        self.by_id[item["id"]] = item
        self.top_ids.add(item["id"])

    def _add_group(self, group_type, kind):
        try:
            name = name_of(group_type)
        except Exception:
            script.get_logger().debug(traceback.format_exc())
            return
        self._names.setdefault(GROUP_NAME_KEYS[kind], set()).add(name)
        if kind != "attached_group":   # those show under their model group
            self._list(self._group_item(group_type, kind))

    def _group_item(self, group_type, kind):
        name = name_of(group_type)
        try:
            can_copy = bool(group_type.CanBeCopied)
        except Exception:
            can_copy = True
        return {
            "id": eid_value(group_type.Id), "kind": kind,
            "group": GROUP_NAME_KEYS[kind], "name": name, "tokens": {},
            "params": None, "allowed": (), "owned": None, "display": name,
            "type_label": KIND_LABELS[kind],
            "sort": {"model_group": 4, "detail_group": 5}.get(kind, 6),
            "can_copy": can_copy, "swap": 0,
        }

    def group_parts(self, item):
        """Fill in a group item's attached detail groups, nested group
        types and selected instance count (once per item)."""
        if item.get("parts_read"):
            return item
        item["parts_read"] = True
        item["attached"], item["nested"] = [], []
        item["nested_unknown"] = False
        item["swap"] = len(self._selected_groups.get(item["id"], ()))
        group_type = self.element(item["id"])
        if item["kind"] != "model_group" or group_type is None:
            return item
        try:
            attached_ids = list(
                group_type.GetAvailableAttachedDetailGroupTypeIds())
        except Exception:
            attached_ids = []
        for attached_id in attached_ids:
            attached = self.doc.GetElement(attached_id)
            if attached is None:
                continue
            child = self._group_item(attached, "attached_group")
            child["params"] = _ParamLookup(attached)
            self.by_id[child["id"]] = child   # rename-only looks it up
            item["attached"].append(child)
        item["attached"].sort(key=lambda c: c["name"].lower())
        instances = [g for g in group_type.Groups]
        if not instances:
            item["nested_unknown"] = True
            return item
        seen = set()
        for member_id in instances[0].GetMemberIds():
            member = self.doc.GetElement(member_id)
            if not isinstance(member, Group):
                continue
            nested_type = member.GroupType
            nested_id = eid_value(nested_type.Id)
            if nested_id in seen:
                continue
            seen.add(nested_id)
            child = self._group_item(nested_type, "nested_group")
            child["params"] = _ParamLookup(nested_type)
            item["nested"].append(child)
        item["nested"].sort(key=lambda c: c["name"].lower())
        return item

    def selected_instances(self, type_id):
        """Placed groups of this type that were selected at the start."""
        return list(self._selected_groups.get(type_id, ()))

    def _item(self, view, kind, group):
        item = {
            "id": eid_value(view.Id), "kind": kind, "group": group,
            "name": view.Name, "tokens": {}, "params": None,
            "allowed": (), "owned": None,
        }
        if kind == "sheet":
            item["number"] = view.SheetNumber
            item["display"] = plan.display("sheet", view.Name,
                                           view.SheetNumber)
            item["type_label"] = KIND_LABELS["sheet"]
            item["sort"] = 0
            item["allowed"] = plan.VIEW_OPTIONS
        else:
            item["display"] = view.Name
            item["type_label"] = (_type_label(view) if kind == "view"
                                  else KIND_LABELS[kind])
            item["sort"] = {"view": 1, "legend": 2, "schedule": 3}[kind]
            allowed = []
            for key in plan.VIEW_OPTIONS:
                try:
                    if view.CanViewBeDuplicated(VIEW_OPTION_ENUMS[key]):
                        allowed.append(key)
                except Exception:
                    pass
            item["allowed"] = tuple(allowed)
        return item

    def element(self, item_id):
        return self.doc.GetElement(make_eid(item_id))

    def details(self, item):
        """Fill in tokens and the parameter lookup (once per item)."""
        if item["id"] in self._details_done:
            return item
        self._details_done.add(item["id"])
        view = self.element(item["id"])
        if view is None:
            return item
        if item["kind"] in plan.GROUP_KINDS + plan.GROUP_PART_KINDS:
            item["params"] = _ParamLookup(view)
            return item
        tokens = item["tokens"]
        if item["kind"] == "sheet":
            tokens["number"] = view.SheetNumber
            tokens["sheetname"] = view.Name
        else:
            try:
                level = view.GenLevel
                if level is not None:
                    tokens["level"] = level.Name
            except Exception:
                pass
            tokens["number"] = _param_text(
                view, BuiltInParameter.VIEWPORT_SHEET_NUMBER)
            tokens["sheetname"] = _param_text(
                view, BuiltInParameter.VIEWPORT_SHEET_NAME)
        try:
            if _valid(view.ViewTemplateId):
                tokens["template"] = self.doc.GetElement(
                    view.ViewTemplateId).Name
        except Exception:
            pass
        item["params"] = _ParamLookup(view)
        return item

    def placed(self, sheet_item):
        """Views placed on a sheet (legends left out), with their viewport
        centres so the copies can be matched after duplication."""
        sheet_id = sheet_item["id"]
        if sheet_id in self._placed:
            return self._placed[sheet_id]
        result = []
        sheet = self.element(sheet_id)
        for vp_id in (sheet.GetAllViewports() if sheet else ()):
            viewport = self.doc.GetElement(vp_id)
            view = self.doc.GetElement(viewport.ViewId)
            if view is None or view.ViewType == ViewType.Legend:
                continue
            item = self._item(view, "view", _group(view, "view"))
            self.details(item)
            center = viewport.GetBoxCenter()
            item["center"] = (center.X, center.Y)
            item["view_type"] = u"{0}".format(view.ViewType)
            result.append(item)
        self._placed[sheet_id] = result
        return result

    def owner(self, item):
        """Who owns the item in a workshared model (None if free)."""
        if not self.doc.IsWorkshared:
            return None
        if item["id"] not in self._owners:
            owner = None
            try:
                eid = make_eid(item["id"])
                status = WorksharingUtils.GetCheckoutStatus(self.doc, eid)
                if status == CheckoutStatus.OwnedByOtherUser:
                    owner = WorksharingUtils.GetWorksharingTooltipInfo(
                        self.doc, eid).Owner or u"another user"
            except Exception:
                pass
            self._owners[item["id"]] = owner
        return self._owners[item["id"]]

    def existing(self):
        """Every name (per uniqueness group) and sheet number in use."""
        return {"names": self._names, "numbers": self._numbers}

    def ids_from_selection(self, uidoc):
        """Ids of eligible items selected in the Project Browser (or
        viewports selected on a sheet, which tick their views, or groups
        placed in the model, which tick their type and can be swapped to
        the copy). An attached detail group ticks its model group."""
        ids = []
        for eid in uidoc.Selection.GetElementIds():
            element = self.doc.GetElement(eid)
            if isinstance(element, Viewport):
                eid = element.ViewId
            elif isinstance(element, Group):
                if element.IsAttached:
                    element = self.doc.GetElement(element.AttachedParentId)
                    if not isinstance(element, Group):
                        continue
                else:
                    self._selected_groups.setdefault(
                        eid_value(element.GroupType.Id), []).append(
                            eid_value(element.Id))
                eid = element.GroupType.Id
            value = eid_value(eid)
            if value in self.top_ids and value not in ids:
                ids.append(value)
        return ids


class _ParamLookup(object):
    """{param:Name} values for one element, cached."""

    def __init__(self, element):
        self.element = element
        self.cache = {}

    def __call__(self, name):
        if name not in self.cache:
            value = None
            try:
                param = self.element.LookupParameter(name)
                if param is not None and param.HasValue:
                    value = param.AsString()
                    if value is None:
                        value = param.AsValueString()
            except Exception:
                pass
            self.cache[name] = value
        return self.cache[name]
