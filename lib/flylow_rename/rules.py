# -*- coding: utf-8 -*-
"""Rename rules: one name in, one new name out. Pure Python.

A rule set is a plain dict (see DEFAULT_RULES). Rules run in a fixed order,
which the UI shows in its tooltips so the result is predictable:

1. Start from the original name, or the full-rename pattern if `full`.
2. Strip Revit's " Copy 1" ending from the original name (`strip_copy`).
3. Find / replace (plain text or regex, optional match case).
4. Add prefix and suffix.
5. Change case.

Tokens such as {name}, {#} or {param:Title on Sheet} work in the pattern,
prefix, suffix and replace fields. Find is always taken literally (or as a
regex), never as tokens.
"""
import re

DEFAULT_RULES = {
    "prefix": u"",
    "suffix": u"",
    "find": u"",
    "replace": u"",
    "match_case": False,
    "regex": False,
    "full": False,
    "pattern": u"{name}",
    "case": "keep",        # keep | upper | title | lower
    "strip_copy": True,
}

DEFAULT_COUNTER = {"start": 1, "step": 1, "pad": 1, "style": "number",
                   "list": u""}

# Counter styles: 1 2 3 / A B C / a b c / your own list (comma-separated).
COUNTER_STYLES = ("number", "upper", "lower", "list")

CASES = ("keep", "upper", "title", "lower")

# Tokens every item can answer. Item-specific ones ({level} etc.) may come
# back empty, which is reported rather than silently left blank.
KNOWN_TOKENS = ("name", "#", "level", "number", "sheetname", "template",
                "group")
PARAM_PREFIX = "param:"

TOKEN_RE = re.compile(r"\{([^{}]*)\}")
COPY_RE = re.compile(r"\s+Copy(\s+\d+)?\s*$", re.IGNORECASE)


def make_rules(**overrides):
    """A full rule set: the defaults with the given fields changed."""
    rules = dict(DEFAULT_RULES)
    rules.update(overrides)
    return rules


def strip_copy(name):
    """Remove Revit's automatic ' Copy' or ' Copy 3' ending."""
    return COPY_RE.sub(u"", name)


def format_counter(value, pad):
    """Counter as text, zero-padded to `pad` digits (pad 3: 7 -> 007)."""
    text = u"{0}".format(abs(int(value)))
    text = text.zfill(max(1, int(pad)))
    return (u"-" if value < 0 else u"") + text


def counter_value(counter, index):
    """The counter for the index-th position (0-based)."""
    return int(counter.get("start", 1)) + index * int(counter.get("step", 1))


def letters(n):
    """1 -> A, 26 -> Z, 27 -> AA, 28 -> AB ..."""
    text = u""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        text = u"ABCDEFGHIJKLMNOPQRSTUVWXYZ"[rem] + text
    return text


def counter_list(text):
    """The values of a custom counter list: comma-separated, trimmed."""
    return [v.strip() for v in (text or u"").split(u",") if v.strip()]


def counter_text(counter, index):
    """(text, error) for the counter at the index-th position (0-based).

    error is None when fine. Numbers are zero-padded to `pad`; letters
    and list values count from 1 (start 1 = A, or the first list value).
    """
    value = counter_value(counter, index)
    style = counter.get("style", "number")
    if style in ("upper", "lower"):
        if value < 1:
            return None, u"Letter counters start at 1 (A)"
        text = letters(value)
        return (text.lower() if style == "lower" else text), None
    if style == "list":
        values = counter_list(counter.get("list"))
        if not values:
            return None, u"The counter list is empty"
        if not 1 <= value <= len(values):
            return None, (u"The counter list has {0} value{1}; this row "
                          u"needs number {2}".format(
                              len(values), u"" if len(values) == 1 else u"s",
                              value))
        return values[value - 1], None
    return format_counter(value, counter.get("pad", 1)), None


def tokens_in(text):
    """Every token name used in a piece of text, in order."""
    return TOKEN_RE.findall(text or u"")


def uses_counter(rules):
    """True if any field of the rule set uses the {#} counter."""
    fields = [rules.get("prefix"), rules.get("suffix"), rules.get("replace")]
    if rules.get("full"):
        fields.append(rules.get("pattern"))
    return any("#" in tokens_in(f) for f in fields)


def expand(text, lookup, errors):
    """Replace each {token} in text using lookup(token) -> text or None.

    lookup returns None for a token it doesn't know or that has no value
    for this item; the problem is added to `errors` and the token is left
    in place, so the name stays visibly wrong (and fails validation).
    """
    def sub(match):
        key = match.group(1)
        value = lookup(key)
        if value is None:
            if key in KNOWN_TOKENS or key.startswith(PARAM_PREFIX):
                errors.append(u"{{{0}}} has no value here".format(key))
            else:
                errors.append(u"Unknown token {{{0}}}".format(key))
            return match.group(0)
        return value
    return TOKEN_RE.sub(sub, text or u"")


def change_case(text, case):
    if case == "upper":
        return text.upper()
    if case == "lower":
        return text.lower()
    if case == "title":
        # Capitalise the first letter of each word; leave the rest alone so
        # acronyms like HVAC survive.
        return u" ".join(w[:1].upper() + w[1:] for w in text.split(u" "))
    return text


def find_replace(text, rules, replacement, errors):
    find = rules.get("find") or u""
    if not find:
        return text
    flags = 0 if rules.get("match_case") else re.IGNORECASE
    if rules.get("regex"):
        try:
            return re.sub(find, replacement, text, flags=flags)
        except Exception as err:   # noqa: BLE001 - IronPython's re raises
            # more than re.error (e.g. IndexError for a bad group number)
            errors.append(u"Regex: {0}".format(err))
            return text
    return re.sub(re.escape(find), lambda m: replacement, text, flags=flags)


def apply(rules, name, lookup=None, counter=u"1"):
    """Return (new_name, errors) for one name.

    lookup(token) answers item tokens ({level}, {param:X} ...); {name} and
    {#} are answered here. counter is the already formatted counter text.
    """
    errors = []
    original = strip_copy(name) if rules.get("strip_copy") else name

    def look(key):
        if key == "name":
            return original
        if key == "#":
            return counter
        if lookup is None:
            return None
        return lookup(key)

    if rules.get("full"):
        base = expand(rules.get("pattern") or u"", look, errors)
    else:
        base = original
    replacement = expand(rules.get("replace"), look, errors)
    base = find_replace(base, rules, replacement, errors)
    result = (expand(rules.get("prefix"), look, errors) + base
              + expand(rules.get("suffix"), look, errors))
    result = change_case(result, rules.get("case", "keep"))
    return result.strip(), errors
