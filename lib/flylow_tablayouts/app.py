# -*- coding: utf-8 -*-
"""Tab Layouts entry points. IronPython only.

    from flylow_tablayouts.app import save, load
    save(__revit__)
    load(__revit__)

The supported Revit API opens, closes and zooms views (revit.py). The tab
groups and floating windows go through dock.py, which is unsupported: if
it fails, the views are still opened and Revit's own Tile Views arranges
them instead.
"""
import datetime
import traceback

from pyrevit import forms, script

from flylow_tablayouts import CONFIG_SECTION, APP_NAME, dock, hints, \
    layout as L, revit as R, store

LOG = script.get_logger()


def _alert(text, warn=False, details=None):
    forms.alert(text, title=APP_NAME, expanded=details, warn_icon=warn)


def _uidoc(uiapp):
    uidoc = uiapp.ActiveUIDocument
    if uidoc is None:
        _alert(u"Open a project first.")
    return uidoc


def _load_store(path):
    try:
        return store.load(path)
    except ValueError as exc:
        _alert(u"Your saved tab layouts couldn't be read, so nothing was "
               u"changed. Move or fix the file and try again.", True,
               u"{0}".format(exc))
        return None


# ----- save ------------------------------------------------------------------

def capture(uiapp, uidoc):
    """The open tabs as a layout dict (without a name), plus the titles of
    tabs that couldn't be matched and any error from reading the tab
    groups."""
    pairs = R.open_ui_views(uidoc)
    uids = [v.UniqueId for _, v in pairs]
    docked, floating, unmatched, problem = None, [], [], None
    try:
        mgr = dock.manager(uiapp)
        uid_of, unmatched = dock.tab_views(mgr.Layout, uidoc.Document,
                                           R.view_rows(pairs))
        docked, floating = dock.read(mgr, uid_of)
    except Exception:
        problem = traceback.format_exc()
        LOG.debug(problem)
        docked, floating, unmatched = None, [], []
    layout = {"docked": docked, "floating": floating}
    if docked is None and not floating:
        layout["docked"] = L.pane(uids) if uids else None
    order = L.layout_views(layout)
    order += [u for u in uids if u not in order]
    layout["views"] = R.view_records(pairs, order)
    active = uidoc.ActiveView
    layout["active"] = active.UniqueId if active is not None and \
        active.UniqueId in uids else None
    layout["saved"] = datetime.datetime.now().strftime(u"%Y-%m-%d %H:%M")
    return layout, unmatched, problem


def save(uiapp):
    uidoc = _uidoc(uiapp)
    if uidoc is None:
        return
    doc = uidoc.Document
    path = store.default_path()
    data = _load_store(path)
    if data is None:
        return
    layout, unmatched, problem = capture(uiapp, uidoc)
    if not layout["views"]:
        _alert(u"No views are open in this project.")
        return
    summary = hints.save_summary(L.describe(layout), unmatched)
    if problem:
        summary += (u"\nThe tab groups couldn't be read, so this saves the "
                    u"views as plain tabs.")
    key = R.project_key(doc)
    names = store.sorted_names(data, key)

    from flylow_tablayouts.save_window import SaveWindow
    window = SaveWindow(uiapp, names, summary)
    window.ShowDialog()
    if not window.confirmed:
        return
    store.put(data, key, doc.Title, window.name, layout)
    try:
        store.save(path, data)
    except Exception:
        _alert(u"Couldn't save the layout.", True, traceback.format_exc())
        return
    if problem:
        _alert(u"Saved “{0}” as plain tabs: the tab groups couldn't be "
               u"read.".format(window.name), True, problem)


# ----- load ------------------------------------------------------------------

def _settings():
    cfg = script.get_config(CONFIG_SECTION)
    return cfg, cfg.get_option("close_others", True), \
        cfg.get_option("zoom", True)


def load(uiapp):
    uidoc = _uidoc(uiapp)
    if uidoc is None:
        return
    doc = uidoc.Document
    path = store.default_path()
    data = _load_store(path)
    if data is None:
        return
    key = R.project_key(doc)
    saved = store.layouts(data, key)
    if not saved:
        _alert(hints.NO_LAYOUTS)
        return
    every_uid = set()
    for item in saved.values():
        every_uid.update(L.layout_views(item))
    existing = set(R.openable(doc, every_uid))

    def delete(name):
        if not store.delete(data, key, name):
            return False
        try:
            store.save(path, data)
        except Exception:
            _alert(u"Couldn't delete the layout.", True,
                   traceback.format_exc())
            return False
        return True

    cfg, close_others, zoom = _settings()
    from flylow_tablayouts.load_window import LoadWindow
    window = LoadWindow(uiapp, dict(saved), existing, delete, close_others,
                        zoom)
    window.ShowDialog()
    if not window.confirmed:
        return
    try:
        setattr(cfg, "close_others", window.close_others)
        setattr(cfg, "zoom", window.zoom)
        script.save_config()
    except Exception:
        pass
    apply_layout(uiapp, uidoc, saved[window.name], window.close_others,
                 window.zoom)


def apply_layout(uiapp, uidoc, saved_layout, close_others, zoom):
    doc = uidoc.Document
    views = R.openable(doc, L.layout_views(saved_layout))
    layout, missing = L.for_load(saved_layout, set(views))
    order = L.layout_views(layout)
    if not order:
        _alert(u"None of this layout's views are in the model any more.")
        return

    # 1. Open the views (supported API). Each opens as a tab in the
    #    active tab group, in the saved order.
    opened = R.open_views(uidoc, [views[u] for u in order])
    closed = R.close_others(uidoc, set(order)) if close_others else 0
    dock.pump()

    # 2. Put the tabs back in their tab groups (unsupported; falls back).
    arranged, problem, fallback = True, None, None
    try:
        mgr = dock.manager(uiapp)
        pairs = R.open_ui_views(uidoc)
        uid_of, _ = dock.tab_views(mgr.Layout, doc, R.view_rows(pairs))
        dock.apply(mgr, uid_of, layout.get("docked"),
                   layout.get("floating"))
        dock.pump()
    except Exception:
        arranged = False
        problem = traceback.format_exc()
        LOG.debug(problem)

    # 3. Bring the saved active view to the front, then zoom.
    active = views.get(layout.get("active"))
    if active is not None:
        try:
            uidoc.ActiveView = active
        except Exception:
            pass
    if zoom:
        dock.pump()
        R.restore_zoom(uidoc, layout.get("views") or ())

    # Revit's own Tile Views runs after this script ends, so it goes last.
    if not arranged and L.is_tiled(layout) and R.post_tile_views(uiapp):
        fallback = u"Tile Views"
    if missing or not arranged:
        _alert(u"\n".join(hints.load_report(opened, missing,
                                            arranged, fallback,
                                            closed)),
               not arranged, problem)
