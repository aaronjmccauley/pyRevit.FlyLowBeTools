# -*- coding: utf-8 -*-
"""Rename&Dup settings: defaults, and safe loading of saved ones. Pure Python.

The window saves the last-used settings as JSON in pyRevit's config, so a
repeat job is open, Run. Anything missing or malformed in the saved copy
falls back to the default, so an old or hand-edited config can't break
the tool.
"""
import copy
import json

from flylow_rename import plan, rules as R, sheetnum

RULE_SETS = ("views", "sheet_number", "sheet_name", "sheet_views",
             "groups", "group_parts")


def defaults():
    """A fresh copy of the default settings."""
    return {
        "mode": "duplicate",            # duplicate | rename
        "copies": 1,
        "view_option": "duplicate",     # plan.VIEW_OPTIONS
        "sheet_detailing": True,
        "sheet_views": "none",          # plan.SHEET_VIEW_OPTIONS
        "sheet_views_same": True,
        "group_parts_same": True,       # attached/nested follow the group
        "group_swap": False,            # swap selected placed groups
        "group_nested": False,          # copy nested group types too
        "number_mode": "letter",        # sheetnum.MODES
        "counter": dict(R.DEFAULT_COUNTER),
        "rules": dict((name, dict(R.DEFAULT_RULES)) for name in RULE_SETS),
    }


def _pick(value, choices, default):
    return value if value in choices else default


def _int(value, default, low, high):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _text(value, default):
    # json gives unicode on IronPython 2.7 and str on CPython 3.
    return value if isinstance(value, (type(u""), str)) else default


def _clean_rules(saved):
    clean = dict(R.DEFAULT_RULES)
    if not isinstance(saved, dict):
        return clean
    for key, default in R.DEFAULT_RULES.items():
        if key not in saved:
            continue
        value = saved[key]
        if isinstance(default, bool):
            clean[key] = bool(value)
        elif key == "case":
            clean[key] = _pick(value, R.CASES, default)
        else:
            clean[key] = _text(value, default)
    return clean


def clean(saved):
    """Settings built from a saved dict, with every value checked."""
    result = defaults()
    if not isinstance(saved, dict):
        return result
    result["mode"] = _pick(saved.get("mode"), ("duplicate", "rename"),
                           result["mode"])
    result["copies"] = _int(saved.get("copies"), 1, 1, plan.MAX_COPIES)
    result["view_option"] = _pick(saved.get("view_option"),
                                  plan.VIEW_OPTIONS, result["view_option"])
    result["sheet_detailing"] = bool(saved.get("sheet_detailing", True))
    result["sheet_views"] = _pick(saved.get("sheet_views"),
                                  plan.SHEET_VIEW_OPTIONS,
                                  result["sheet_views"])
    result["sheet_views_same"] = bool(saved.get("sheet_views_same", True))
    result["group_parts_same"] = bool(saved.get("group_parts_same", True))
    result["group_swap"] = bool(saved.get("group_swap", False))
    result["group_nested"] = bool(saved.get("group_nested", False))
    result["number_mode"] = _pick(saved.get("number_mode"), sheetnum.MODES,
                                  result["number_mode"])
    counter = saved.get("counter") if isinstance(saved.get("counter"),
                                                 dict) else {}
    result["counter"] = {
        "start": _int(counter.get("start"), 1, -999999, 999999),
        "step": _int(counter.get("step"), 1, -9999, 9999),
        "pad": _int(counter.get("pad"), 1, 1, 6),
        "style": _pick(counter.get("style"), R.COUNTER_STYLES, "number"),
        "list": _text(counter.get("list"), u""),
    }
    saved_rules = saved.get("rules") if isinstance(saved.get("rules"),
                                                   dict) else {}
    for name in RULE_SETS:
        result["rules"][name] = _clean_rules(saved_rules.get(name))
    return result


def to_json(settings):
    return json.dumps(settings, sort_keys=True)


def from_json(text):
    """Settings from saved JSON; defaults if it's missing or broken."""
    try:
        return clean(json.loads(text)) if text else defaults()
    except (ValueError, TypeError):
        return defaults()


def copy_of(settings):
    return copy.deepcopy(settings)
