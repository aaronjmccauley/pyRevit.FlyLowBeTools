# -*- coding: utf-8 -*-
"""Valet Lite "This model" mode: the pure-Python parts (no Revit, no WPF), so
pytest can check them under CPython 3. script.py does the Revit and window
work.

- The "/" prefix: typing "/" first in the search box switches to this model.
- Type labels with how many of each type are placed.
- The keyboard hint line and the "?" shortcut list (docs/ui-standards.md §5).
"""

MODE_PREFIX = u"/"
MODEL_KEY = u"This model"          # FamilyItem.lib for families in the model
MODEL_PATH_PREFIX = u"model:"      # rec["path"] for a family in the model


def take_mode_prefix(text):
    """(switch, rest): switch is True when the search text starts with "/",
    and rest is the text without it. Leading spaces before the "/" count too,
    so " /door" still switches."""
    text = text or u""
    stripped = text.lstrip()
    if stripped.startswith(MODE_PREFIX):
        return True, stripped[len(MODE_PREFIX):]
    return False, text


def model_path(unique_id):
    return MODEL_PATH_PREFIX + (unique_id or u"")


def is_model_path(path):
    return (path or u"").startswith(MODEL_PATH_PREFIX)


def unique_id_of(path):
    return path[len(MODEL_PATH_PREFIX):] if is_model_path(path) else None


def placed_text(count):
    if not count:
        return u"not placed"
    return u"1 placed" if count == 1 else u"{0:,} placed".format(count)


def type_label(name, count=None):
    """What the types list shows. count None means a library family (no
    count shown)."""
    if count is None:
        return name
    return u"{0}   ({1})".format(name, placed_text(count))


def family_summary(type_counts):
    """Details-pane line for a family in the model, from {type: count}."""
    n_types = len(type_counts)
    total = sum(type_counts.values())
    types = u"1 type" if n_types == 1 else u"{0} types".format(n_types)
    return u"{0}, {1}".format(types, placed_text(total))


# ---------------------------------------------------------------------------
# Keyboard hints (bottom-left of the status bar, plus the "?" tooltip)
# ---------------------------------------------------------------------------
SHORTCUTS = (
    (u"Just type", u"search, from anywhere in the window"),
    (u"/ (first)", u"search only the families in this model"),
    (u"Esc", u"clear the search; again to go back to the libraries"),
    (u"Enter", u"place the picked type (library families load first)"),
    (u"Double-click a tile", u"same as Enter"),
    (u"Ctrl or Shift + click", u"pick several types"),
)

_HINTS = {
    "library": u"Type to search  ·  / this model  ·  Enter load + place  ·  Esc clear",
    "model": u"Type to search  ·  Enter place  ·  Esc back to libraries",
    "model_search": u"Enter place  ·  Esc clear  ·  Esc again back to libraries",
}


def hint(context):
    """The hint line for the current mode: "library", "model" or
    "model_search" (in the model with search text)."""
    return _HINTS.get(context, _HINTS["library"])


def shortcut_list():
    """Every shortcut, one per line, for the "?" tooltip."""
    return u"\n".join(u"{0}: {1}".format(k, v) for k, v in SHORTCUTS)


def esc_action(has_text, model_mode):
    """What Esc does: "clear" the search, "leave" this-model mode, or None."""
    if has_text:
        return "clear"
    if model_mode:
        return "leave"
    return None
