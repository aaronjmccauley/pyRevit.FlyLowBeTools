# -*- coding: utf-8 -*-
"""Colour scheme groups and target decisions. Pure Python.

A group is one row of the Category list in Revit's Edit Color Scheme
dialog: an area scheme ("Areas (Rentable)"), Rooms or Spaces. Each holds
its own colour schemes, and a scheme can't move between groups.

    {"key": (category id, area scheme id) as ints,
     "kind": "areas" | "rooms" | "spaces",
     "label": "Areas (Rentable)",
     "schemes": [{"id": int, "name": u"...", "by_range": bool}, ...]}
"""

KINDS = ("areas", "rooms", "spaces")
KIND_LABEL = {"rooms": u"Rooms", "spaces": u"Spaces"}

# Characters Revit refuses in element names.
BAD_NAME_CHARS = u"\\:{}[]|;<>?`~"

CREATE = "create"           # duplicate a scheme in the group, then fill it
UPDATE = "update"           # the group already has a scheme with the name
SKIP_SOURCE = "source"      # that's the source scheme itself
NO_BASE = "no_base"         # the group has no scheme to duplicate


def label(kind, area_scheme_name=None):
    """The group's name as Revit's Edit Color Scheme dialog shows it."""
    if kind == "areas":
        return u"Areas ({0})".format(area_scheme_name or u"?")
    return KIND_LABEL[kind]


def sort_groups(groups):
    """Same order as Revit's Category list: alphabetical."""
    return sorted(groups, key=lambda g: g["label"].lower())


def sort_schemes(schemes):
    return sorted(schemes, key=lambda s: s["name"].lower())


def find_scheme(group, name):
    """The group's scheme called name (exact first, then ignoring case)."""
    for scheme in group["schemes"]:
        if scheme["name"] == name:
            return scheme
    low = name.lower()
    for scheme in group["schemes"]:
        if scheme["name"].lower() == low:
            return scheme
    return None


def check_name(name):
    """(ok, cleaned name or error message) for the scheme name in targets."""
    cleaned = (name or u"").strip()
    if not cleaned:
        return False, u"Give the scheme a name."
    bad = sorted(set(c for c in cleaned if c in BAD_NAME_CHARS))
    if bad:
        return False, u"Names can't contain {0}".format(u" ".join(bad))
    return True, cleaned


def action(group, name, source_id):
    """(what to do in this target group, the existing scheme or None)."""
    existing = find_scheme(group, name)
    if existing is not None:
        if existing["id"] == source_id:
            return SKIP_SOURCE, existing
        return UPDATE, existing
    if not group["schemes"]:
        return NO_BASE, None
    return CREATE, None


def base_scheme(group):
    """The scheme to duplicate when a group has none with the name yet:
    the first by name, preferring one that's By value."""
    schemes = sort_schemes(group["schemes"])
    for scheme in schemes:
        if not scheme.get("by_range"):
            return scheme
    return schemes[0] if schemes else None


def match_parameter(source, supported):
    """The target's version of the source's Color By parameter, or None.

    source: {"id": int, "name": u"..."}; supported: the same for every
    parameter the target scheme can colour by. Same id first (built-in
    parameters such as Name and Department, and shared parameters, keep
    their id across categories), then the same name ignoring case.
    """
    for param in supported:
        if param["id"] == source["id"]:
            return param
    low = (source.get("name") or u"").lower()
    if not low:
        return None
    for param in supported:
        if (param.get("name") or u"").lower() == low:
            return param
    return None
