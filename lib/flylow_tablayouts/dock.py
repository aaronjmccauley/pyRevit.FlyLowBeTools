# -*- coding: utf-8 -*-
"""Read and rebuild Revit's view tab groups. IronPython only. UNSUPPORTED.

Revit's API has no call for tab groups, tiling or floating view windows.
Revit draws them with the AvalonDock docking library (Xceed.Wpf.AvalonDock,
the same one pyRevit's tab colouring reads), so this module works on that
library's layout model directly:

    LayoutRoot.RootPanel        LayoutPanel holding the document area
      LayoutDocumentPaneGroup   tab groups split side by side or stacked
        LayoutDocumentPane      one tab group (a stack of tabs)
          LayoutDocument        one view tab
    LayoutRoot.FloatingWindows  views dragged out of Revit's window

Moving a LayoutDocument between panes is what AvalonDock itself does when
you drag a tab, and the view stays open throughout. Nothing here is
documented by Autodesk, so every public function raises DockError (or
anything else) on surprise and the caller falls back to Revit's own Tile
Views command. Types are looked up by name from the loaded assembly, so
this keeps working if Revit renames the namespace.

Tabs are matched to views by title (layout.match_tabs), limited to the
project's own tabs the way pyRevit's tab colouring does it.
"""
import clr

for _name in ("PresentationCore", "PresentationFramework", "WindowsBase"):
    clr.AddReference(_name)

from System import Action, Activator  # noqa: E402
from System.Reflection import BindingFlags  # noqa: E402
from System.Windows import GridLength, GridUnitType  # noqa: E402
from System.Windows.Controls import Orientation  # noqa: E402
from System.Windows.Interop import HwndSource  # noqa: E402
from System.Windows.Media import VisualTreeHelper  # noqa: E402
from System.Windows.Threading import (  # noqa: E402
    Dispatcher, DispatcherPriority,
)

from flylow_tablayouts import layout as L  # noqa: E402

DOC = "LayoutDocument"
PANE_T = "LayoutDocumentPane"
GROUP_T = "LayoutDocumentPaneGroup"
PANEL_T = "LayoutPanel"
FLOAT_T = "LayoutDocumentFloatingWindow"


class DockError(Exception):
    pass


def _tname(obj):
    try:
        return obj.GetType().Name
    except Exception:
        return u""


def pump():
    """Let WPF finish pending layout work (new tabs, floating windows)
    before reading the layout again: a DoEvents for the Revit UI thread."""
    Dispatcher.CurrentDispatcher.Invoke(
        DispatcherPriority.Background, Action(lambda: None))


# ----- finding the docking manager -------------------------------------------

def _walk_visuals(root, limit=200000):
    queue = [root]
    seen = 0
    while queue and seen < limit:
        node = queue.pop(0)
        seen += 1
        yield node
        try:
            count = VisualTreeHelper.GetChildrenCount(node)
        except Exception:
            continue
        for i in range(count):
            queue.append(VisualTreeHelper.GetChild(node, i))


def manager(uiapp):
    """Revit's document DockingManager: the first one whose layout holds a
    view tab."""
    try:
        root = HwndSource.FromHwnd(uiapp.MainWindowHandle).RootVisual
    except Exception:
        root = None
    if root is None:
        raise DockError(u"Couldn't reach Revit's main window.")
    for node in _walk_visuals(root):
        if _tname(node) == "DockingManager":
            try:
                if documents(node.Layout):
                    return node
            except Exception:
                continue
    raise DockError(u"Couldn't find Revit's view tabs.")


# ----- walking the layout model ----------------------------------------------

def _kids(element):
    try:
        return list(element.Children)
    except Exception:
        return []


def _float_root(window):
    """A floating window's content: RootPanel in newer AvalonDock,
    RootDocument in older."""
    for attr in ("RootPanel", "RootDocument"):
        node = getattr(window, attr, None)
        if node is not None:
            return node
    return None


def _descend(element, out):
    if element is None:
        return
    if _tname(element) == DOC:
        out.append(element)
        return
    for child in _kids(element):
        _descend(child, out)


def documents(root):
    """Every view tab, docked and floating."""
    out = []
    _descend(root.RootPanel, out)
    for window in list(root.FloatingWindows):
        if _tname(window) == FLOAT_T:
            _descend(_float_root(window), out)
    return out


def _doc_roots(element, out):
    """Top-most tab groups or panes under the main panel."""
    name = _tname(element)
    if name in (PANE_T, GROUP_T):
        out.append(element)
        return
    for child in _kids(element):
        _doc_roots(child, out)


# ----- which project and view each tab shows ---------------------------------

def _native_doc(document):
    """Revit's native pointer for a Document, as pyRevit reads it, or None."""
    try:
        flags = BindingFlags.Instance | BindingFlags.NonPublic
        method = document.GetType().GetMethod("getMFCDoc", flags)
        native = method.Invoke(document, None)
        pointer = native.GetType().GetMethod("GetPointerValue", flags)
        return pointer.Invoke(native, None).ToInt64()
    except Exception:
        return None


def _tab_doc(layout_doc):
    try:
        return layout_doc.Content.Content.document.ToInt64()
    except Exception:
        return None


def tab_views(root, document, views):
    """{LayoutDocument key: view uid} for this project's tabs, plus the
    titles of this project's tabs that couldn't be matched.

    views: [(uid, title, name)] for the project's open views."""
    target = _native_doc(document)
    tabs = []
    by_key = {}
    for i, ld in enumerate(documents(root)):
        key = i
        by_key[key] = ld
        pointer = _tab_doc(ld) if target is not None else None
        same = None if pointer is None else pointer == target
        tabs.append((key, ld.Title, same))
    pairs = L.match_tabs(tabs, views, document.Title)
    own = [t for t in tabs if t[2] is not False]
    if own and all(t[2] is None for t in own):
        own = [t for t in own if document.Title in (t[1] or u"")] or own
    unmatched = [t[1] for t in own if t[0] not in pairs]
    mapped = dict((by_key[k], uid) for k, uid in pairs.items())
    return mapped, unmatched


# ----- reading ---------------------------------------------------------------

def _size(element):
    size = {}
    for key, attr in (("w", "DockWidth"), ("h", "DockHeight")):
        try:
            length = getattr(element, attr)
            size[key] = [length.Value, str(length.GridUnitType)]
        except Exception:
            pass
    return size or None


def _read_node(element, uid_of):
    name = _tname(element)
    if name == PANE_T:
        views = []
        selected = None
        for i, child in enumerate(_kids(element)):
            uid = uid_of.get(child)
            if uid is None:
                continue
            views.append(uid)
            try:
                if child.IsSelected:
                    selected = uid
            except Exception:
                pass
        if not views:
            return None
        return L.pane(views, selected, _size(element))
    if name in (GROUP_T, PANEL_T):
        children = [c for c in (_read_node(k, uid_of) for k in
                                _kids(element)) if c]
        if not children:
            return None
        orientation = (L.VERTICAL if element.Orientation ==
                       Orientation.Vertical else L.HORIZONTAL)
        if len(children) == 1:
            return children[0]
        return L.group(orientation, children, _size(element))
    return None


def _window_rect(mgr, model):
    """Screen position of a floating window, from its WPF window when it
    can be found, else from the first tab's floating size."""
    try:
        for control in mgr.FloatingWindows:
            if control.Model is model:
                return {"left": control.Left, "top": control.Top,
                        "width": control.Width, "height": control.Height}
    except Exception:
        pass
    docs = []
    _descend(_float_root(model), docs)
    if docs:
        d = docs[0]
        return {"left": d.FloatingLeft, "top": d.FloatingTop,
                "width": d.FloatingWidth, "height": d.FloatingHeight}
    return None


def read(mgr, uid_of):
    """(docked node, floating list) for the tabs in uid_of
    ({LayoutDocument: uid})."""
    root = mgr.Layout
    roots = []
    _doc_roots(root.RootPanel, roots)
    nodes = [n for n in (_read_node(r, uid_of) for r in roots) if n]
    if not nodes:
        docked = None
    elif len(nodes) == 1:
        docked = nodes[0]
    else:
        parent = roots[0].Parent
        orientation = (L.VERTICAL if getattr(parent, "Orientation", None)
                       == Orientation.Vertical else L.HORIZONTAL)
        docked = L.group(orientation, nodes)
    floating = []
    for window in list(root.FloatingWindows):
        if _tname(window) != FLOAT_T:
            continue
        node = _read_node(_float_root(window), uid_of)
        if not node:
            continue
        item = _window_rect(mgr, window) or {}
        item["node"] = node
        floating.append(item)
    return docked, floating


# ----- rebuilding ------------------------------------------------------------

def _types(root):
    asm = root.GetType().Assembly
    space = root.GetType().Namespace
    types = {}
    for name in (PANE_T, GROUP_T):
        found = asm.GetType(space + "." + name)
        if found is None:
            raise DockError(u"AvalonDock type {0} not found.".format(name))
        types[name] = found
    return types


def _set_size(element, size):
    for key, attr in (("w", "DockWidth"), ("h", "DockHeight")):
        value = (size or {}).get(key)
        if not value:
            continue
        try:
            unit = getattr(GridUnitType, value[1])
            setattr(element, attr, GridLength(float(value[0]), unit))
        except Exception:
            pass


def _build(node, types, made):
    """Empty panes and groups for a node; made collects (pane element,
    pane node) pairs to fill afterwards."""
    if node["kind"] == L.PANE:
        element = Activator.CreateInstance(types[PANE_T])
        made.append((element, node))
    else:
        element = Activator.CreateInstance(types[GROUP_T])
        element.Orientation = (Orientation.Vertical if node.get(
            "orientation") == L.VERTICAL else Orientation.Horizontal)
        for child in node.get("children") or ():
            element.Children.Add(_build(child, types, made))
    _set_size(element, node.get("size"))
    return element


def _move(layout_doc, target):
    """Move a tab into a tab group. A floating tab is docked first, so
    AvalonDock clears its floating state."""
    if layout_doc.Parent is target:
        return
    try:
        if layout_doc.IsFloating:
            layout_doc.DockAsDocument()
    except Exception:
        pass
    target.Children.Add(layout_doc)


def _select(element, layout_doc):
    try:
        element.SelectedContentIndex = element.IndexOfChild(layout_doc)
    except Exception:
        pass


def _fill(made, by_uid, placed):
    for element, node in made:
        for uid in node.get("views") or ():
            ld = by_uid.get(uid)
            if ld is None or ld in placed:
                continue
            _move(ld, element)
            placed.add(ld)
        sel = by_uid.get(node.get("selected"))
        if sel is not None and sel.Parent is element:
            _select(element, sel)


def apply(mgr, uid_of, docked, floating):
    """Rebuild the tab groups. uid_of: {LayoutDocument: uid} for the tabs
    open now. Docked tabs the layout doesn't place (tabs kept open, other
    projects' tabs) go at the end of the first tab group."""
    root = mgr.Layout
    types = _types(root)
    by_uid = dict((uid, ld) for ld, uid in uid_of.items())
    old_roots = []
    _doc_roots(root.RootPanel, old_roots)
    if not old_roots:
        raise DockError(u"No tab area found.")
    anchor = old_roots[0]
    parent = anchor.Parent
    placed = set()

    if docked:
        made = []
        new_root = _build(docked, types, made)
        parent.InsertChildAt(parent.IndexOfChild(anchor), new_root)
        _fill(made, by_uid, placed)
        first = made[0][0]
        for old in old_roots:
            leftovers = []
            _descend(old, leftovers)
            for ld in leftovers:
                if ld not in placed:
                    first.Children.Add(ld)
        for old in old_roots:
            leftovers = []
            _descend(old, leftovers)
            if not leftovers and old.Parent is not None:
                old.Parent.RemoveChild(old)
        root.CollectGarbage()

    for item in floating or ():
        uids = [u for u in L.node_views(item.get("node")) if
                by_uid.get(u) is not None and by_uid[u] not in placed]
        if not uids:
            continue
        lead = by_uid[uids[0]]
        for attr, key in (("FloatingLeft", "left"), ("FloatingTop", "top"),
                          ("FloatingWidth", "width"),
                          ("FloatingHeight", "height")):
            if item.get(key) is not None:
                setattr(lead, attr, float(item[key]))
        if not lead.IsFloating:
            lead.Float()
        pump()
        target = lead.Parent
        placed.add(lead)
        for uid in uids[1:]:
            ld = by_uid[uid]
            target.Children.Add(ld)
            placed.add(ld)
        selected = by_uid.get(L.panes(item.get("node"))[0].get("selected"))
        if selected is not None and selected.Parent is target:
            _select(target, selected)
        _place_window(mgr, lead, item)
    root.CollectGarbage()


def _place_window(mgr, layout_doc, item):
    """Put a floating window back where it was saved."""
    pump()
    try:
        for control in mgr.FloatingWindows:
            docs = []
            _descend(_float_root(control.Model), docs)
            if layout_doc in docs:
                for attr, key in (("Left", "left"), ("Top", "top"),
                                  ("Width", "width"), ("Height", "height")):
                    if item.get(key) is not None:
                        setattr(control, attr, float(item[key]))
                return
    except Exception:
        pass
