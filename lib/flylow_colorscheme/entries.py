# -*- coding: utf-8 -*-
"""Work out the entries a target colour scheme should end up with. Pure
Python.

An entry is a plain dict, read from (and turned back into) a Revit
ColorFillSchemeEntry by revit.py:

    {"storage": "string" | "integer" | "double" | "elementid",
     "value":   the parameter value (ids and patterns as ints),
     "color":   (r, g, b),
     "pattern": fill pattern id as an int,
     "visible": bool,
     "caption": legend text,
     "in_use":  bool (read only: some element has this value)}

Revit always keeps an entry for a value that's in use, and won't let one be
removed (ColorFillScheme.SetEntries leaves in-use entries it isn't given
alone), so Replace can only wipe the entries nobody uses.
"""

REPLACE = "replace"
MERGE = "merge"
MODES = (REPLACE, MERGE)

# What a copy carries across besides the value itself.
LOOKS = ("color", "pattern", "visible", "caption")


def value_key(entry):
    """A hashable key that says whether two entries hold the same value."""
    storage = entry.get("storage")
    value = entry.get("value")
    if storage == "double":
        return (storage, round(float(value), 6))
    if storage in ("integer", "elementid"):
        return (storage, int(value))
    return ("string", u"" if value is None else value)


def same_looks(a, b):
    return all(a.get(k) == b.get(k) for k in LOOKS)


def _with_looks(base, source):
    out = dict(base)
    for k in LOOKS:
        out[k] = source.get(k)
    return out


def plan(source, target, mode=REPLACE):
    """Entries to write to the target and what changes.

    source, target: lists of entry dicts, in legend order.
    Returns {"entries": [...], "added", "updated", "unchanged",
    "kept_in_use", "kept", "removed"}.

    Replace: the source's entries in the source's order; target entries
    that are in use but not in the source stay at the end, unchanged
    (Revit keeps them anyway); every other target entry goes.
    Merge: the target's entries in their order, with matching values given
    the source's colour, pattern, visibility and caption; values only the
    source has are added at the end. Nothing is removed.
    """
    if mode not in MODES:
        raise ValueError("unknown mode: %r" % (mode,))
    by_key = {}
    for entry in target:
        by_key.setdefault(value_key(entry), entry)
    source_keys = set()
    counts = {"added": 0, "updated": 0, "unchanged": 0, "kept_in_use": 0,
              "kept": 0, "removed": 0}

    def merged(src):
        old = by_key.get(value_key(src))
        if old is None:
            counts["added"] += 1
            new = dict(src)
            new["in_use"] = False
            return new
        counts["unchanged" if same_looks(old, src) else "updated"] += 1
        return _with_looks(old, src)

    out = []
    if mode == REPLACE:
        for src in source:
            key = value_key(src)
            if key in source_keys:
                continue
            source_keys.add(key)
            out.append(merged(src))
        for entry in target:
            if value_key(entry) in source_keys:
                continue
            if entry.get("in_use"):
                counts["kept_in_use"] += 1
                out.append(dict(entry))
            else:
                counts["removed"] += 1
    else:
        source_by_key = {}
        for src in source:
            source_by_key.setdefault(value_key(src), src)
        for entry in target:
            key = value_key(entry)
            src = source_by_key.get(key)
            if src is None:
                counts["kept"] += 1
                out.append(dict(entry))
            else:
                source_keys.add(key)
                counts["unchanged" if same_looks(entry, src)
                       else "updated"] += 1
                out.append(_with_looks(entry, src))
        for src in source:
            key = value_key(src)
            if key in source_keys:
                continue
            source_keys.add(key)
            counts["added"] += 1
            new = dict(src)
            new["in_use"] = False
            out.append(new)
    counts["entries"] = out
    return counts


def changes_anything(result):
    return bool(result["added"] or result["updated"] or result["removed"])
