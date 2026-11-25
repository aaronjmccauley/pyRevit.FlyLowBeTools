# -*- coding: utf-8 -*-
"""Decide whether a model change is a duplicate, and what to rename.
Pure Python.

The Revit side passes in plain values (the change's operation name, its
transaction names, whether a Duplicate command just started, and the
kinds of the elements it added), so every rule here can be tested off
Revit.

Two ways to spot a duplicate:
1. "Armed": the listener saw one of Revit's Duplicate commands start
   (a command binding). Works in any Revit language.
2. Fallback: a transaction name says "Duplicate". English Revit only,
   but it catches duplicate commands that can't be bound.
"""
import re

COMMITTED = "TransactionCommitted"

# Transactions from our own tools are never a native duplicate. Rename&Dup
# names its transactions "Rename&Dup: <new name>", which could contain
# the word "Duplicate".
IGNORED_PREFIXES = (u"Rename&Dup", u"NoMoreCopy1")

DUPLICATE_RE = re.compile(r"\bduplicat", re.IGNORECASE)

# Element kinds the Revit side reports (see revit.kind_of).
VIEW_KINDS = ("view", "legend", "schedule")
SHEET = "sheet"


def _ours(name):
    return any(name.startswith(prefix) for prefix in IGNORED_PREFIXES)


def is_duplicate_change(operation, names, armed):
    """True if this change could be a native Duplicate.

    operation: DocumentChanged's Operation as text. Only a normal commit
               counts; undo, redo and rollbacks never do.
    names:     the change's transaction names.
    armed:     a Duplicate command started and hasn't been handled yet.
    """
    if operation != COMMITTED:
        return False
    names = [u"{0}".format(n) for n in (names or ())]
    if any(_ours(n) for n in names):
        return False
    if armed:
        return True
    return any(DUPLICATE_RE.search(n) for n in names)


def pick_target(added):
    """What to rename, from the elements a duplicate added.

    added: [{"id": number, "kind": "sheet" | "view" | "legend" |
            "schedule" | None}, ...] in the order Revit reported them.
            Kind None means "not a renameable view" (templates, title
            blocks, viewports, detail lines ...).

    Returns one of:
        {"kind": "sheet", "id": n, "views": [ids of views copied with it]}
        {"kind": "view" | "legend" | "schedule", "id": n}
        None: nothing to do (no new view, or several items duplicated at
              once, which is Rename&Dup's job).
    """
    seen = set()
    sheets, views = [], []
    for item in added or ():
        element_id = item.get("id")
        if element_id in seen:
            continue
        seen.add(element_id)
        kind = item.get("kind")
        if kind == SHEET:
            sheets.append(element_id)
        elif kind in VIEW_KINDS:
            views.append((element_id, kind))
    if len(sheets) == 1:
        return {"kind": SHEET, "id": sheets[0],
                "views": [element_id for element_id, _ in views]}
    if sheets:
        return None
    if len(views) == 1:
        return {"kind": views[0][1], "id": views[0][0]}
    return None
