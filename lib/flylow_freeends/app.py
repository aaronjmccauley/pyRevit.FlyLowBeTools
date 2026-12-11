# -*- coding: utf-8 -*-
"""Free End Join: entry point. IronPython only.

* Walls selected: flip their free ends together, one undo step, and say
  what happened in a balloon.
* No walls selected: Trim-style loop. Click a wall, its free ends flip
  (one undo step per click), the status bar prompt says what happened,
  and the loop waits for the next wall until Esc.

Revit runs no add-in commands while in Edit Group (or other edit modes),
so this can't run there.
"""
from Autodesk.Revit.Exceptions import OperationCanceledException
from Autodesk.Revit.UI import TaskDialog
from Autodesk.Revit.UI.Selection import ObjectType

from flylow_freeends import APP_NAME, plan as P, revit as R


def _tell(text):
    """Non-blocking note in Revit's InfoCenter balloon; a TaskDialog when
    the balloon isn't available (pyRevit moved it between versions)."""
    show = None
    try:
        from pyrevit.forms import show_balloon as show
    except Exception:
        try:
            from pyrevit.forms.notify import show_balloon as show
        except Exception:
            show = None
    if show is not None:
        try:
            show(APP_NAME, text)
            return
        except Exception:
            pass
    TaskDialog.Show(APP_NAME + u" - Done", text)


def _problem(exc):
    TaskDialog.Show(
        APP_NAME + u" - Problem",
        u"Revit was unable to change the wall joins, so nothing changed.\n\n"
        u"Details: %s\n\nUndo anything unexpected with Ctrl+Z, then try "
        u"again on fewer walls to find the one Revit refuses." % exc)


def _run_selection(doc, walls):
    try:
        result = R.flip(doc, walls)
    except Exception as exc:
        _problem(exc)
        return
    _tell(P.result_text(result))


def _run_pick_loop(doc, uidoc):
    wall_filter = R.WallFilter()
    last = None
    while True:
        try:
            ref = uidoc.Selection.PickObject(
                ObjectType.Element, wall_filter, P.pick_prompt(last))
        except OperationCanceledException:
            return
        wall = doc.GetElement(ref.ElementId)
        try:
            last = R.flip(doc, [wall])
        except Exception as exc:
            _problem(exc)
            return


def launch(uiapp):
    uidoc = uiapp.ActiveUIDocument
    if uidoc is None:
        return
    doc = uidoc.Document
    selected = [doc.GetElement(i) for i in uidoc.Selection.GetElementIds()]
    walls = R.walls_only(selected)
    if walls:
        _run_selection(doc, walls)
    else:
        _run_pick_loop(doc, uidoc)
