# -*- coding: utf-8 -*-
"""Valet Lite "This model" mode: the pure-Python parts (no Revit, no WPF), so
pytest can check them under CPython 3. script.py does the Revit and window
work.

- The "/" key: toggles this model on and off; the search text stays.
- Revit busy (editing a group): when a queued action is too old to run.
- Type labels with how many of each type are placed.
- The keyboard hint line and the "?" shortcut list (docs/ui-standards.md §5).
"""

MODE_KEY = u"/"
MODEL_KEY = u"This model"          # FamilyItem.lib for families in the model
MODEL_PATH_PREFIX = u"model:"      # rec["path"] for a family in the model


def is_mode_key(text):
    """True for the keystroke that toggles "This model". It's never typed
    into the search box, so the search text stays as it is."""
    return text == MODE_KEY


# ---------------------------------------------------------------------------
# Revit busy. Revit runs no add-in code while you edit a group (or another
# edit mode), so Valet's queued actions wait until you finish. Reading the
# model can wait; placing or selecting would surprise you later, so those
# are dropped once they're older than this.
# ---------------------------------------------------------------------------
BUSY_AFTER_S = 1.5      # no answer from Revit after this long: say why
ACTION_MAX_AGE_S = 5.0  # a place/select request older than this is dropped

BUSY_TEXT = (u"Revit isn't taking requests right now. If you're editing a group, "
             u"click Finish (or Cancel) first, then try again.")


def is_stale(queued_at, now, max_age=ACTION_MAX_AGE_S):
    """True when a queued action is too old to run. max_age None never expires."""
    if max_age is None:
        return False
    return (now - queued_at) > max_age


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
    (u"/", u"switch between your libraries and this model (keeps the search)"),
    (u"Esc", u"clear the search"),
    (u"Enter", u"place the picked type (library families load first)"),
    (u"Double-click a tile", u"same as Enter"),
    (u"Ctrl or Shift + click", u"pick several types"),
)

_HINTS = {
    "library": u"Type to search  ·  / this model  ·  Enter load + place  ·  Esc clear",
    "model": u"Type to search  ·  / back to libraries  ·  Enter place",
    "model_search": u"Enter place  ·  / back to libraries  ·  Esc clear",
}


def hint(context):
    """The hint line for the current mode: "library", "model" or
    "model_search" (in the model with search text)."""
    return _HINTS.get(context, _HINTS["library"])


def shortcut_list():
    """Every shortcut, one per line, for the "?" tooltip."""
    return u"\n".join(u"{0}: {1}".format(k, v) for k, v in SHORTCUTS)
