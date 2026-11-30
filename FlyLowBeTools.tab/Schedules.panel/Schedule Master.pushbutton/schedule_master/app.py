# -*- coding: utf-8 -*-
"""Entry point: finds the starting schedule and opens the window."""
from Autodesk.Revit.DB import ViewSchedule

from pyrevit import forms
from System import AppDomain

from flylow_session import SCHEDULE_MASTER_SLOT
from schedule_master.revit_common import eid_value
from schedule_master.revit_reader import is_eligible

_window = None


def _publish(window):
    """Let FlyLow > Reload see the open window (it waits for it to close)."""
    try:
        AppDomain.CurrentDomain.SetData(SCHEDULE_MASTER_SLOT, window)
    except Exception:
        pass


def _forget():
    global _window
    _window = None
    _publish(None)


def _start_schedule(uidoc):
    """Active view if it's an eligible schedule, else one selected in the
    Project Browser, else None."""
    view = uidoc.ActiveView
    if isinstance(view, ViewSchedule) and is_eligible(view):
        return eid_value(view.Id)
    doc = uidoc.Document
    for element_id in uidoc.Selection.GetElementIds():
        element = doc.GetElement(element_id)
        if isinstance(element, ViewSchedule) and is_eligible(element):
            return eid_value(element.Id)
    return None


def launch(uiapp):
    """Open the editor, or bring the open one to the front."""
    global _window
    if _window is not None:
        try:
            if _window.IsVisible:
                _window.Activate()
                return
        except Exception:
            pass
        _window = None

    uidoc = uiapp.ActiveUIDocument
    if uidoc is None:
        forms.alert("Open a project first.")
        return
    doc = uidoc.Document
    if doc.IsFamilyDocument:
        forms.alert("Schedule Master works in project files, not families.")
        return
    if doc.IsReadOnly:
        forms.alert("This document is read-only.")
        return

    from schedule_master.ui.main_window import MainWindow
    _window = MainWindow(uiapp, doc, _start_schedule(uidoc), on_gone=_forget)
    _publish(_window)
    _window.show()
