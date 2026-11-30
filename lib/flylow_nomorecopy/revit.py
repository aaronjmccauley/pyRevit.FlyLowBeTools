# -*- coding: utf-8 -*-
"""Read and write the model for NoMoreCopy1. IronPython (Revit) only.

The kind and uniqueness-group rules match Rename&Dup's collect.py, so both
tools agree on what counts as a view and which names may repeat.
"""
from Autodesk.Revit.DB import (
    ElementId, FilteredElementCollector, Transaction, TransactionStatus,
    View, ViewSchedule, ViewSheet, ViewType,
)

from flylow_nomorecopy import TRANSACTION_NAME

# View types that are never Project Browser items.
_SKIP_TYPES = set(["ProjectBrowser", "SystemBrowser", "Internal", "Undefined",
                   "Report", "CostReport", "LoadsReport", "PresureLossReport",
                   "PanelSchedule", "SystemsAnalysisReport"])


def eid_value(element_id):
    """An ElementId's number (Value in 2024+, IntegerValue before)."""
    if hasattr(element_id, "Value"):
        return element_id.Value
    return element_id.IntegerValue


def make_eid(value):
    from System import Int64
    return ElementId(Int64(value))


def kind_of(element):
    """'sheet' | 'view' | 'legend' | 'schedule', or None (not renameable
    here: templates, placeholders, internal views, anything not a view)."""
    if not isinstance(element, View):
        return None
    try:
        if element.IsTemplate:
            return None
        if u"{0}".format(element.ViewType) in _SKIP_TYPES:
            return None
        if isinstance(element, ViewSheet):
            return None if element.IsPlaceholder else "sheet"
        if isinstance(element, ViewSchedule):
            if element.IsTitleblockRevisionSchedule \
                    or element.IsInternalKeynoteSchedule:
                return None
            return "schedule"
        if element.ViewType == ViewType.Legend:
            return "legend"
    except Exception:
        return None
    return "view"


def group_of(view, kind):
    """Names must be unique within this group (None for sheets)."""
    if kind == "sheet":
        return None
    if kind == "schedule":
        return u"Schedule"
    return u"{0}".format(view.ViewType)


def describe_added(doc, element_ids):
    """[{"id", "kind"}] for added ElementIds, cheapest checks first."""
    out = []
    for element_id in element_ids:
        try:
            element = doc.GetElement(element_id)
            out.append({"id": eid_value(element_id),
                        "kind": kind_of(element)})
        except Exception:
            continue
    return out


def element_info(doc, value):
    """{"id", "name", "group", "number"} for a view or sheet id, or None
    if it's gone (for example the duplicate was undone)."""
    element = doc.GetElement(make_eid(value))
    if element is None or not element.IsValidObject:
        return None
    kind = kind_of(element)
    if kind is None:
        return None
    info = {"id": value, "kind": kind, "name": element.Name,
            "group": group_of(element, kind)}
    if kind == "sheet":
        info["number"] = element.SheetNumber
    return info


def existing_names(doc):
    """Every view name (per uniqueness group) and sheet number in use.
    Templates count too: being conservative only costs a warning."""
    names, numbers = {}, set()
    for view in FilteredElementCollector(doc).OfClass(View):
        try:
            if isinstance(view, ViewSheet):
                numbers.add(view.SheetNumber)
                continue
            kind = kind_of(view) or "view"
            group = group_of(view, kind)
            names.setdefault(group, set()).add(view.Name)
        except Exception:
            continue
    return {"names": names, "numbers": numbers}


def apply_rename(doc, target_id, changes):
    """Write the changes in one transaction. Returns a list of
    (what, why) for anything Revit refused; the rest is kept."""
    failures = []
    t = Transaction(doc, TRANSACTION_NAME)
    t.Start()
    try:
        element = doc.GetElement(make_eid(target_id))
        if changes.get("number") is not None:
            try:
                element.SheetNumber = changes["number"]
            except Exception as err:
                failures.append((u"Sheet number", u"{0}".format(err)))
        if changes.get("name") is not None:
            try:
                element.Name = changes["name"]
            except Exception as err:
                failures.append((u"Name", u"{0}".format(err)))
        for view_id, name in changes.get("views", ()):
            try:
                doc.GetElement(make_eid(view_id)).Name = name
            except Exception as err:
                failures.append((name, u"{0}".format(err)))
        if t.Commit() != TransactionStatus.Committed:
            failures.append((u"Rename", u"Revit didn't save the change."))
    except Exception:
        if t.HasStarted() and not t.HasEnded():
            t.RollBack()
        raise
    return failures


def project_browser_title(uiapp):
    """The Project Browser's title as Revit shows it (in Revit's own
    language), or u"Project Browser" if the API won't say."""
    try:
        from Autodesk.Revit.UI import DockablePanes
        pane = uiapp.GetDockablePane(
            DockablePanes.BuiltInDockablePanes.ProjectBrowser)
        title = pane.GetTitle()
        if title:
            return title
    except Exception:
        pass
    return u"Project Browser"
