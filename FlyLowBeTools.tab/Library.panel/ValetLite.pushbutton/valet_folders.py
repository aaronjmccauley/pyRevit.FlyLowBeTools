# -*- coding: utf-8 -*-
"""Folder exclusions for Valet Lite. Pure Python (IronPython 2.7 and
CPython 3), so the rules are unit-tested off Revit machines.

Three ways to skip a folder, all applied while scanning (a skipped folder
is never walked) and when showing families from the saved index:
- ticked off in Settings: one folder in one library, with everything in it
- "named": a folder whose whole name matches, at any depth ("Archive")
- "containing": a folder whose name contains the text, at any depth ("old")
Matching ignores case. Folder paths are relative to their library root.
"""
import re

ENTRY_SEP = u"|"   # between saved exclusions ("|" can't be in a path)
LIB_SEP = u">"     # between library and folder (">" can't be in a path)
MAX_DEPTH = 64     # guards against folder loops (junctions)


def split_rules(text):
    """'Archive, _old; Superseded' -> ['archive', '_old', 'superseded']."""
    out = []
    for part in re.split(u"[,;\\n]", text or u""):
        part = part.strip().lower()
        if part and part not in out:
            out.append(part)
    return out


def norm_rel(rel):
    """A folder path relative to its library, normalised for comparing."""
    rel = (rel or u"").replace(u"/", u"\\")
    parts = [p for p in rel.split(u"\\") if p and p != u"."]
    return u"\\".join(parts).lower()


def lib_key(lib):
    """A library root, normalised for comparing."""
    return (lib or u"").replace(u"/", u"\\").rstrip(u"\\").lower()


def parse_excluded(raw):
    """Saved text -> {lib_key: set of norm_rel}."""
    out = {}
    for entry in (raw or u"").split(ENTRY_SEP):
        if LIB_SEP not in entry:
            continue
        lib, rel = entry.split(LIB_SEP, 1)
        lib, rel = lib_key(lib), norm_rel(rel)
        if lib and rel:
            out.setdefault(lib, set()).add(rel)
    return out


def format_excluded(excluded):
    """{lib: folders} -> saved text (sorted, so it diffs cleanly)."""
    entries = []
    for lib in sorted(excluded):
        for rel in sorted(excluded[lib]):
            if rel:
                entries.append(lib_key(lib) + LIB_SEP + norm_rel(rel))
    return ENTRY_SEP.join(entries)


class FolderFilter(object):
    """Decides which folders of one library are skipped."""

    def __init__(self, excluded=(), named=(), containing=()):
        self.excluded = set(r for r in (norm_rel(e) for e in excluded) if r)
        self.named = set(n.lower() for n in named if n)
        self.containing = [c.lower() for c in containing if c]

    def rule_for(self, name):
        """Why a folder name is skipped by the name rules, or None."""
        low = (name or u"").lower()
        if low in self.named:
            return u"named '{0}'".format(low)
        for text in self.containing:
            if text in low:
                return u"contains '{0}'".format(text)
        return None

    def skips_dir(self, rel):
        """True if this folder itself is skipped (its contents go with it)."""
        rel = norm_rel(rel)
        if not rel:
            return False   # the library root is never skipped
        if rel in self.excluded:
            return True
        return self.rule_for(rel.rsplit(u"\\", 1)[-1]) is not None

    def hides(self, rel):
        """True if a folder, or any folder above it, is skipped."""
        parts = norm_rel(rel).split(u"\\")
        for i in range(1, len(parts) + 1):
            if parts[0] and self.skips_dir(u"\\".join(parts[:i])):
                return True
        return False

    def is_empty(self):
        return not (self.excluded or self.named or self.containing)


def walk(root, list_subdirs, folder_filter, strict=False):
    """Yield (path, rel) for root and every folder under it that isn't
    skipped. Skipped folders aren't opened at all.

    list_subdirs(path) -> [(full path, name)]. An error skips that folder,
    or with strict=True is raised (a scan must not mistake an unreachable
    drive for an empty one and drop its families from the index).
    """
    stack = [(root, u"", 0)]
    while stack:
        path, rel, depth = stack.pop()
        yield path, rel
        if depth >= MAX_DEPTH:
            continue
        try:
            subdirs = list(list_subdirs(path))
        except Exception:
            if strict:
                raise
            continue
        for full, name in sorted(subdirs, key=lambda d: d[1].lower(),
                                 reverse=True):
            child = name if not rel else rel + u"\\" + name
            if not folder_filter.skips_dir(child):
                stack.append((full, child, depth + 1))
