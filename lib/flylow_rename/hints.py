# -*- coding: utf-8 -*-
"""Rename&Dup keyboard hints (ui-standards §5). Pure Python.

The window shows hint(context) bottom-left and shortcut_list() in the "?"
tooltip beside it.
"""

SHORTCUTS = (
    (u"Space", u"tick or untick the selected items"),
    (u"Ctrl or Shift + click", u"select several rows"),
    (u"Up / Down in Copies of each", u"add or take away one copy"),
    (u"Double-click or F2", u"type a name in the preview's New column"),
    (u"Enter", u"keep the typed name"),
    (u"Esc", u"cancel typing, or close the window"),
    (u"Ctrl+Z in Revit", u"undo the whole batch afterwards"),
)

_HINTS = {
    "items": u"Space tick selected  ·  Ctrl/Shift+click select several",
    "preview": u"Double-click or F2 type a name  ·  "
               u"Ctrl/Shift+click select rows",
    "editing": u"Enter keep  ·  Esc cancel",
    "copies": u"Up/Down change the count  ·  Esc close",
}
_DEFAULT = u"Esc close"


def hint(context):
    """The hint line for where the keyboard focus is now."""
    return _HINTS.get(context, _DEFAULT)


def shortcut_list():
    """Every shortcut, one per line, for the "?" tooltip."""
    return u"\n".join(u"{0}: {1}".format(k, v) for k, v in SHORTCUTS)
