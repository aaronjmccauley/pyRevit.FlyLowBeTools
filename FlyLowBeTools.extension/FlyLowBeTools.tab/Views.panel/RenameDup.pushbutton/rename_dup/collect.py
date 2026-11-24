# -*- coding: utf-8 -*-
"""Read the model: which items can be duplicated or renamed. IronPython only.

Turns views and sheets into the plain item dicts that flylow_rename.plan
works on (see its module docstring). Expensive details (placed views,
parameter values, owners) are read only for the items the user ticks, and
cached.
"""
from Autodesk.Revit.DB import (
    BuiltInParameter, CheckoutStatus, ElementId, FilteredElementCollector,
    View, ViewDuplicateOption, ViewSchedule, ViewSheet, ViewType, Viewport,
    WorksharingUtils,
)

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
               "sheet": u"Sheet"}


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
        for view in FilteredElementCollector(doc).OfClass(View):
            self._add(view)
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
        self.items.append(item)
        self.by_id[item["id"]] = item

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
        viewports selected on a sheet, which tick their views)."""
        ids = []
        for eid in uidoc.Selection.GetElementIds():
            element = self.doc.GetElement(eid)
            if isinstance(element, Viewport):
                eid = element.ViewId
            value = eid_value(eid)
            if value in self.by_id and value not in ids:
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
