# -*- coding: utf-8 -*-
"""Tab Layouts' Revit API side: which views are open, opening, closing and
zooming them. IronPython only. Everything here is the supported Revit API;
the tab groups themselves are dock.py's job.
"""
from Autodesk.Revit.DB import ModelPathUtils, View, XYZ
from Autodesk.Revit.UI import PostableCommand, RevitCommandId

from flylow_tablayouts import layout as L


def project_key(doc):
    central = None
    try:
        if doc.IsWorkshared:
            central = ModelPathUtils.ConvertModelPathToUserVisiblePath(
                doc.GetWorksharingCentralModelPath())
    except Exception:
        central = None
    return L.project_key(central, doc.PathName, doc.Title)


def open_ui_views(uidoc):
    """[(UIView, View)] for this project's open view windows."""
    doc = uidoc.Document
    out = []
    for ui_view in uidoc.GetOpenUIViews():
        view = doc.GetElement(ui_view.ViewId)
        if isinstance(view, View):
            out.append((ui_view, view))
    return out


def view_rows(pairs):
    """[(uid, title, name)] for layout.match_tabs."""
    return [(v.UniqueId, v.Title, v.Name) for _, v in pairs]


def zoom_of(ui_view):
    try:
        corners = ui_view.GetZoomCorners()
        a, b = corners[0], corners[1]
        return [a.X, a.Y, a.Z, b.X, b.Y, b.Z]
    except Exception:
        return None


def view_records(pairs, order):
    """layout "views" entries for open views, in the given uid order."""
    by_uid = dict((v.UniqueId, (u, v)) for u, v in pairs)
    out = []
    for uid in order:
        if uid in by_uid:
            ui_view, view = by_uid[uid]
            out.append({"uid": uid, "title": view.Title,
                        "zoom": zoom_of(ui_view)})
    return out


def openable(doc, uids):
    """{uid: View} for saved views that still exist and can be opened."""
    out = {}
    for uid in uids:
        try:
            view = doc.GetElement(uid)
        except Exception:
            view = None
        if isinstance(view, View) and not view.IsTemplate:
            out[uid] = view
    return out


def open_views(uidoc, views_in_order):
    """Open each view (as a tab in the active tab group). Setting
    ActiveView is how the API opens a view."""
    opened = 0
    for view in views_in_order:
        try:
            uidoc.ActiveView = view
            opened += 1
        except Exception:
            pass
    return opened


def close_others(uidoc, keep_uids):
    """Close this project's open views that aren't in keep_uids. Revit
    refuses to close the last open view, which can't happen here because
    the layout's views are opened first."""
    closed = 0
    for ui_view, view in open_ui_views(uidoc):
        if view.UniqueId in keep_uids:
            continue
        try:
            ui_view.Close()
            closed += 1
        except Exception:
            pass
    return closed


def restore_zoom(uidoc, records):
    by_uid = dict((r["uid"], r.get("zoom")) for r in records)
    for ui_view, view in open_ui_views(uidoc):
        zoom = by_uid.get(view.UniqueId)
        if not zoom:
            continue
        try:
            ui_view.ZoomAndCenterRectangle(XYZ(*zoom[:3]), XYZ(*zoom[3:]))
        except Exception:
            pass


def post_tile_views(uiapp):
    """Ask Revit to run its own Tile Views once this script ends."""
    try:
        uiapp.PostCommand(RevitCommandId.LookupPostableCommandId(
            PostableCommand.TileViews))
        return True
    except Exception:
        return False
