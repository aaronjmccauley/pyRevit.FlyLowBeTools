# -*- coding: utf-8 -*-
"""Saved tab layouts as plain data. Pure Python (IronPython 2.7 and
CPython 3), so the tests can check it off Revit.

A layout is a dict:

    {
      "name": u"Plans + sections",
      "saved": u"2026-12-04 14:05",
      "views": [{"uid": ..., "title": u"Floor Plan: Level 1",
                 "zoom": [x1, y1, z1, x2, y2, z2] or None}, ...],
      "active": uid or None,
      "docked": node or None,        # the tiled tab groups in Revit's window
      "floating": [{"left", "top", "width", "height", "node": node}, ...],
    }

A node is either a pane (one tab group: a stack of tabs) or a group of
nodes split side by side ("horizontal") or one above the other
("vertical"):

    {"kind": "pane", "views": [uid, ...], "selected": uid, "size": size}
    {"kind": "group", "orientation": "horizontal", "children": [...],
     "size": size}

size is {"w": [value, unit], "h": [value, unit]} with unit "Star",
"Pixel" or "Auto", copied from the docking library's DockWidth and
DockHeight; it may be missing.

Views are saved by UniqueId, which stays the same in every local copy of a
workshared model, with their title for display and matching.
"""
import re

PANE = "pane"
GROUP = "group"
HORIZONTAL = "horizontal"
VERTICAL = "vertical"

NAME_MAX = 60
_BAD_NAME = re.compile(u"[\\x00-\\x1f]")


# ----- names -----------------------------------------------------------------

def check_name(text, existing=()):
    """(ok, name or message, replaces) for a layout name typed by the user.

    Names are trimmed; matching an existing name ignores case, and then
    the existing spelling is what gets replaced."""
    name = (text or u"").strip()
    if not name:
        return False, u"Type a name for the layout.", False
    if len(name) > NAME_MAX:
        return False, u"Keep the name under {0} characters.".format(
            NAME_MAX), False
    if _BAD_NAME.search(name):
        return False, u"The name can't hold tabs or line breaks.", False
    for other in existing:
        if other.lower() == name.lower():
            return True, other, True
    return True, name, False


# ----- trees -----------------------------------------------------------------

def pane(views, selected=None, size=None):
    node = {"kind": PANE, "views": list(views),
            "selected": selected if selected in views else (
                views[0] if views else None)}
    if size:
        node["size"] = size
    return node


def group(orientation, children, size=None):
    node = {"kind": GROUP, "orientation": orientation,
            "children": list(children)}
    if size:
        node["size"] = size
    return node


def panes(node):
    """Every pane in a node, left to right / top to bottom."""
    if not node:
        return []
    if node.get("kind") == PANE:
        return [node]
    out = []
    for child in node.get("children") or ():
        out.extend(panes(child))
    return out


def node_views(node):
    out = []
    for p in panes(node):
        out.extend(p.get("views") or ())
    return out


def layout_views(layout):
    """Every view uid the layout places, docked first, without repeats."""
    seen = set()
    out = []
    nodes = [layout.get("docked")] + [f.get("node") for f in
                                      layout.get("floating") or ()]
    for node in nodes:
        for uid in node_views(node):
            if uid not in seen:
                seen.add(uid)
                out.append(uid)
    for view in layout.get("views") or ():
        if view.get("uid") not in seen:
            seen.add(view.get("uid"))
            out.append(view.get("uid"))
    return out


def prune(node, keep):
    """A copy of node holding only views in keep (a set of uids). Empty
    panes go, and a group left with one child is replaced by that child,
    keeping the group's size. Returns None when nothing is left."""
    if not node:
        return None
    if node.get("kind") == PANE:
        views = [v for v in node.get("views") or () if v in keep]
        if not views:
            return None
        return pane(views, node.get("selected"), node.get("size"))
    children = [c for c in (prune(c, keep) for c in
                            node.get("children") or ()) if c]
    if not children:
        return None
    if len(children) == 1:
        only = dict(children[0])
        if node.get("size"):
            only["size"] = node["size"]
        return only
    return group(node.get("orientation") or HORIZONTAL, children,
                 node.get("size"))


def for_load(layout, available):
    """The layout cut down to the views that still exist (available: set
    of uids). Returns (layout copy, missing titles)."""
    keep = set(available)
    out = dict(layout)
    out["views"] = [v for v in layout.get("views") or ()
                    if v.get("uid") in keep]
    out["docked"] = prune(layout.get("docked"), keep)
    floating = []
    for f in layout.get("floating") or ():
        node = prune(f.get("node"), keep)
        if node:
            item = dict(f)
            item["node"] = node
            floating.append(item)
    out["floating"] = floating
    if out.get("active") not in keep:
        out["active"] = None
    missing = [v.get("title") or v.get("uid") for v in
               layout.get("views") or () if v.get("uid") not in keep]
    return out, missing


def is_tiled(layout):
    """True when the layout has more than one tab group in Revit's window,
    or any floating window: something Revit's plain tab list can't show."""
    return (len(panes(layout.get("docked"))) > 1
            or bool(layout.get("floating")))


# ----- matching view tabs to views -------------------------------------------

def _score(tab_title, view_title, view_name):
    """How well a tab's title names a view: 3 exact title, 2 title with the
    project name before or after it, 1 name only, 0 no match."""
    t = (tab_title or u"").strip()
    vt = (view_title or u"").strip()
    vn = (view_name or u"").strip()
    if not t:
        return 0
    if vt and t == vt:
        return 3
    if vt and (t.endswith(u" - " + vt) or t.startswith(vt + u" - ")):
        return 2
    if vn and (t == vn or t.endswith(u" - " + vn)
               or t.startswith(vn + u" - ")):
        return 1
    return 0


def match_tabs(tabs, views, doc_title=None):
    """Pair Revit's view tabs with views.

    tabs: [(key, tab title, same_doc)], same_doc True, False or None when
    the tab's project couldn't be read. views: [(uid, title, name)].
    Returns {key: uid}. A tab is only paired when exactly one free view
    fits it best, so two views with the same title stay unpaired rather
    than risk a swap."""
    tabs = [t for t in tabs if t[2] is not False]
    if doc_title and tabs and all(t[2] is None for t in tabs):
        # The project couldn't be read from the tabs: if some titles name
        # this project, the others belong to other open projects.
        named = [t for t in tabs if doc_title in (t[1] or u"")]
        if named:
            tabs = named
    result = {}
    used = set()
    # A tab is only matched at the best level any view reaches for it, so
    # a tab whose own view was taken never falls back to a looser match.
    best = dict((key, max([_score(title, vt, vn) for _, vt, vn in views]
                          or [0])) for key, title, _ in tabs)
    for level in (3, 2, 1):
        changed = True
        while changed:
            changed = False
            for key, title, _ in tabs:
                if key in result or best[key] != level:
                    continue
                fits = [uid for uid, vt, vn in views
                        if uid not in used and _score(title, vt, vn) == level]
                if len(fits) == 1:
                    result[key] = fits[0]
                    used.add(fits[0])
                    changed = True
    return result


# ----- describing ------------------------------------------------------------

def plural(n, word, many=None):
    return u"{0} {1}".format(n, word if n == 1 else (many or word + u"s"))


def describe(layout):
    """One line: '8 views · 3 tab groups · 1 floating window'."""
    parts = [plural(len(layout_views(layout)), u"view")]
    groups = len(panes(layout.get("docked")))
    if groups > 1:
        parts.append(plural(groups, u"tab group"))
    floats = len(layout.get("floating") or ())
    if floats:
        parts.append(plural(floats, u"floating window"))
    return u"  ·  ".join(parts)


def titles(layout):
    """View titles in tab order, for the details list."""
    by_uid = dict((v.get("uid"), v.get("title") or u"") for v in
                  layout.get("views") or ())
    return [by_uid.get(uid, uid) for uid in layout_views(layout)]


# ----- projects --------------------------------------------------------------

def project_key(central_path, path, title):
    """Which project a layout belongs to. A workshared model's central path
    is shared by every local copy; otherwise the file path; an unsaved
    model falls back to its title."""
    for value in (central_path, path):
        if value and value.strip():
            return value.strip().lower()
    return u"unsaved:" + (title or u"").strip().lower()
