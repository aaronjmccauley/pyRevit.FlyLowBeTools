# -*- coding: utf-8 -*-
"""Work out and check every new name for a batch. Pure Python.

The Revit side describes each item as a plain dict, and this module
returns one preview row per new or renamed element. Nothing here touches
the model, so the preview can be rebuilt on every keystroke.

Item dict (from the Revit collector, or tests):
    id        element id (number)
    kind      "view" | "legend" | "schedule" | "sheet" | "model_group" |
              "detail_group" (and, as children of a model group only,
              "attached_group" | "nested_group")
    group     uniqueness group for the name: views must be unique within
              their view type ("FloorPlan"), legends within legends,
              schedules within schedules, group types within their kind
              ("ModelGroup", "DetailGroup", "AttachedDetailGroup"). None
              for sheets (sheet names may repeat; sheet numbers may not).
    name      current name (the sheet name, for sheets)
    number    current sheet number (sheets only)
    tokens    {"level": ..., "template": ..., "number": ..., "sheetname": ...}
    params    {"Title on Sheet": ...} or a callable(name) -> text or None
    allowed   duplicate options Revit allows: subset of VIEW_OPTIONS
    owned     who owns it in a workshared model, or None
    placed    sheets only: item dicts for the views placed on the sheet
              (legends left out: a duplicated sheet shows the same legend)
    attached  model groups only: item dicts for its attached detail groups,
              renamed (or copied) along with it
    nested    model groups only: item dicts for the group types placed
              directly inside it, copied only with settings "group_nested"
    nested_unknown  True if the group isn't placed anywhere, so its
              nested groups couldn't be read
    swap      groups only: how many placed instances were selected, which
              settings "group_swap" moves to the first copy
    can_copy  groups only: False if Revit says the type can't be copied

existing: {"names": {group: set of lower-cased names}, "numbers": set}
holds every name and sheet number in the model, originals included.
"""
from flylow_rename import rules as R
from flylow_rename import sheetnum

VIEW_OPTIONS = ("duplicate", "detailing", "dependent")
SHEET_VIEW_OPTIONS = ("none",) + VIEW_OPTIONS
GROUP_KINDS = ("model_group", "detail_group")
GROUP_PART_KINDS = ("attached_group", "nested_group")

OPTION_LABELS = {
    "duplicate": u"Duplicate",
    "detailing": u"With Detailing",
    "dependent": u"As Dependent",
    "none": u"Sheet only",
    "rename": u"Rename",
    "type": u"New type",
    "with_group": u"With the group",
}

# Characters Revit refuses in view and sheet names and numbers.
FORBIDDEN = u"\\:{}[]|;<>?`~"

# Row statuses, most serious first. Each maps to a palette state colour in
# the UI (see palette.STATE_MEANINGS).
BLOCKING = ("invalid", "conflict")
STATUSES = ("owned", "skipped", "invalid", "conflict", "unchanged", "ok")

MAX_COPIES = 50


def step_copies(text, delta):
    """The copies count after the spinner arrows (or Up/Down keys) move it
    by delta, kept between 1 and MAX_COPIES. Text that isn't a whole number
    resets to 1."""
    try:
        value = int(u"{0}".format(text).strip())
    except (TypeError, ValueError):
        return 1
    return max(1, min(MAX_COPIES, value + delta))


def bad_chars(text):
    """The forbidden characters in text, each once, in order."""
    seen = []
    for ch in text:
        if ch in FORBIDDEN and ch not in seen:
            seen.append(ch)
    return u"".join(seen)


def check_text(text, what):
    """A problem with a new name or number, or None."""
    if not text:
        return u"{0} is empty".format(what)
    bad = bad_chars(text)
    if bad:
        return u"{0} can't contain {1}".format(what, u" ".join(bad))
    return None


def display(kind, name, number=None):
    if kind == "sheet":
        return u"{0} - {1}".format(number or u"", name)
    return name


class _Taken(object):
    """Names (per group) and sheet numbers already in use, case-insensitive.

    `uses` counts the names this batch assigns, so two new rows with the
    same name are both flagged.
    """

    def __init__(self, existing, freed_names=(), freed_numbers=()):
        names = existing.get("names", {})
        self.names = dict((g, set(n.lower() for n in s))
                          for g, s in names.items())
        self.numbers = set(n.lower() for n in existing.get("numbers", ()))
        for group, name in freed_names:
            self.names.get(group, set()).discard(name.lower())
        for number in freed_numbers:
            self.numbers.discard(number.lower())
        self.uses = {}

    def name_free(self, group, name):
        return name.lower() not in self.names.get(group, set())

    def claim_name(self, group, name):
        key = (group, name.lower())
        self.uses[key] = self.uses.get(key, 0) + 1

    def claim_number(self, number):
        self.numbers.add(number.lower())


def _param_lookup(item):
    params = item.get("params")
    if callable(params):
        return params
    params = params or {}
    return lambda name: params.get(name)


def _lookup(item, extra=None):
    tokens = dict(item.get("tokens") or {})
    if extra:
        tokens.update(extra)
    params = _param_lookup(item)

    def look(key):
        if key.startswith(R.PARAM_PREFIX):
            value = params(key[len(R.PARAM_PREFIX):])
        else:
            value = tokens.get(key)
        if value is None or value == u"":
            return None
        return u"{0}".format(value)
    return look


def _row(key, item, copy, parent=None):
    return {
        "key": key, "id": item["id"], "kind": item["kind"], "copy": copy,
        "parent": parent, "group": item.get("group"),
        "old": display(item["kind"], item["name"], item.get("number")),
        "new": u"", "new_name": u"", "new_number": None,
        "option": u"", "option_key": None, "rule_group": 0,
        "rule_name": u"", "manual": False,
        "status": "ok", "messages": [],
    }


def _set_status(row, status, message=None):
    if STATUSES.index(status) < STATUSES.index(row["status"]):
        row["status"] = status
    if message:
        row["messages"].append(message)


def main_group(settings):
    """The rule group every row uses unless it's moved to another group."""
    return {"name": u"Main", "rules": settings["rules"],
            "sheet_views_same": settings.get("sheet_views_same", True),
            "group_parts_same": settings.get("group_parts_same", True)}


def group_sheet_view_rules(group):
    """Rules for views copied with a sheet, for one rule group."""
    rules = group["rules"]
    if group.get("sheet_views_same", True):
        return R.make_rules(suffix=rules["sheet_name"].get("suffix", u""),
                            strip_copy=True)
    return rules["sheet_views"]


def group_part_rules(group):
    """Rules for attached and nested groups, for one rule group. By
    default they get the same suffix as the group type rules."""
    rules = group["rules"]
    if group.get("group_parts_same", True):
        return R.make_rules(suffix=rules["groups"].get("suffix", u""),
                            strip_copy=True)
    return rules["group_parts"]


def _freed(items):
    """(uniqueness group, name) of every item a rename gives up, attached
    detail groups included."""
    freed = []
    for item in items:
        for each in [item] + list(item.get("attached") or ()):
            if each.get("group"):
                freed.append((each["group"], each["name"]))
    return freed


def sheet_view_rules(settings):
    """Rules for views copied with a sheet, for the main group."""
    return group_sheet_view_rules(main_group(settings))


def effective_sheet_detailing(settings):
    """Copying placed views always copies the sheet's detailing too."""
    if settings.get("sheet_views", "none") != "none":
        return True
    return bool(settings.get("sheet_detailing", True))


class _Counter(object):
    """The counter for one row: its text, or why it has none."""

    def __init__(self, counter, index):
        text, self.error = R.counter_text(counter, index)
        self.text = text if text is not None else u"{#}"

    def check(self, rules, row):
        """Flag the row if its rules use {#} and the counter failed."""
        if self.error and R.uses_counter(rules):
            _set_status(row, "invalid", self.error)


def build(items, settings, existing, overrides=None, fix=False,
          groups=None, assign=None, manual=None):
    """Return the preview rows for a batch, parents before their children.

    overrides  row key -> duplicate option for that row
    fix        True appends " (2)", " (3)" ... to names that would clash
    groups     extra rule groups, each {"name", "rules", "sheet_views_same"};
               group 0 is always the main group from settings
    assign     row key -> group number (1 = groups[0]); rows not listed use
               the main group, and views copied with a sheet follow their
               sheet unless listed themselves
    manual     row key -> a name typed by hand (views only), which replaces
               the rules' result but is still checked
    """
    overrides = overrides or {}
    assign = assign or {}
    manual = manual or {}
    all_groups = [main_group(settings)] + list(groups or [])
    rename_only = settings.get("mode") == "rename"
    copies = 1 if rename_only else max(1, min(MAX_COPIES,
                                              int(settings.get("copies", 1))))
    counter = settings.get("counter") or R.DEFAULT_COUNTER
    number_mode = settings.get("number_mode", "letter")

    def group_of(key, parent=None):
        index = assign.get(key)
        if index is None and parent is not None:
            index = assign.get(parent)
        if index is None or not 0 <= index < len(all_groups):
            index = 0
        return index

    if rename_only:
        taken = _Taken(existing, _freed(items),
                       [i["number"] for i in items if i["kind"] == "sheet"])
    else:
        taken = _Taken(existing)

    rows = []
    position = 0
    for item in items:
        for copy in range(1, copies + 1):
            index = copy - 1 if copies > 1 else position
            count = _Counter(counter, index)
            key = u"{0}:{1}".format(item["id"], copy)
            row = _row(key, item, copy)
            row["rule_group"] = group_of(key)
            rows.append(row)
            if item["kind"] == "sheet":
                rows.extend(_sheet(row, item, settings, all_groups, count,
                                   taken, number_mode, rename_only,
                                   group_of, manual))
            elif item["kind"] in GROUP_KINDS:
                rows.extend(_group_type(row, item, settings, all_groups,
                                        count, rename_only, group_of,
                                        manual))
            else:
                _view(row, item, all_groups[row["rule_group"]]["rules"]
                      ["views"], count, rename_only, overrides.get(key)
                      or settings.get("view_option", "duplicate"), manual)
        position += 1

    _flag_clashes(rows, taken, fix)
    for row in rows:
        row["message"] = u"; ".join(row["messages"])
    return rows


def _name_from(row, rules, name, lookup, count, manual):
    """Set the row's new name from the rules, or from a typed name."""
    new, errors = R.apply(rules, name, lookup, count.text)
    row["rule_name"] = new
    typed = manual.get(row["key"])
    if typed is not None:
        new = typed.strip()
        row["manual"] = True
        _set_status(row, "ok", u"Typed by hand (clear it to use the rules)")
    else:
        for err in errors:
            _set_status(row, "invalid", err)
        count.check(rules, row)
    row["new_name"] = row["new"] = new
    problem = check_text(new, u"Name")
    if problem:
        _set_status(row, "invalid", problem)
    return new


def _view(row, item, rules, count, rename_only, option, manual):
    new = _name_from(row, rules, item["name"], _lookup(item), count, manual)
    if rename_only:
        row["option"] = OPTION_LABELS["rename"]
        if item.get("owned"):
            _set_status(row, "owned",
                        u"Owned by {0}".format(item["owned"]))
        if new == item["name"]:
            _set_status(row, "unchanged", u"Name doesn't change")
    else:
        row["option_key"] = option
        row["option"] = OPTION_LABELS.get(option, option)
        allowed = item.get("allowed", VIEW_OPTIONS)
        if option not in allowed:
            _set_status(row, "skipped", u"Revit can't duplicate this "
                        u"{0}".format(OPTION_LABELS[option].lower()))


def _sheet(row, item, settings, all_groups, count, taken, number_mode,
           rename_only, group_of, manual):
    group = all_groups[row["rule_group"]]
    look = _lookup(item)
    number_rules = group["rules"]["sheet_number"]
    name_rules = group["rules"]["sheet_name"]
    number, errors = R.apply(number_rules, item["number"], look, count.text)
    name, name_errors = R.apply(name_rules, item["name"], look, count.text)
    errors += name_errors
    if rename_only and number.lower() == item["number"].lower() \
            and number.lower() not in taken.numbers:
        pass   # keeps its own number
    elif not check_text(number, u"Number"):
        free = sheetnum.next_free(number, taken.numbers, number_mode)
        if free is None:
            errors.append(u"No free sheet number found")
        else:
            number = free
    if number:
        taken.claim_number(number)
    row["new_number"] = number
    row["new_name"] = name
    row["new"] = display("sheet", name, number)
    for err in errors:
        _set_status(row, "invalid", err)
    count.check(number_rules, row)
    count.check(name_rules, row)
    for problem in (check_text(number, u"Number"), check_text(name, u"Name")):
        if problem:
            _set_status(row, "invalid", problem)

    if rename_only:
        row["option"] = OPTION_LABELS["rename"]
        if item.get("owned"):
            _set_status(row, "owned", u"Owned by {0}".format(item["owned"]))
        if number == item["number"] and name == item["name"]:
            _set_status(row, "unchanged", u"Number and name don't change")
        return []

    views = settings.get("sheet_views", "none")
    detailing = effective_sheet_detailing(settings)
    row["option_key"] = views
    if views == "none":
        row["option"] = (u"With Detailing" if detailing else u"Empty sheet")
        return []
    row["option"] = u"Views: {0}".format(OPTION_LABELS[views])

    children = []
    sheet_tokens = {"number": number, "sheetname": name}
    for view in item.get("placed") or ():
        key = u"{0}:v{1}".format(row["key"], view["id"])
        child = _row(key, view, row["copy"], parent=row["key"])
        child["rule_group"] = group_of(key, row["key"])
        child["option_key"] = views
        child["option"] = OPTION_LABELS[views]
        if views not in view.get("allowed", VIEW_OPTIONS):
            _set_status(child, "skipped", u"Revit can't duplicate this view "
                        u"{0}; it won't be renamed".format(
                            OPTION_LABELS[views].lower()))
            child["new"] = child["old"]
            children.append(child)
            continue
        rules = group_sheet_view_rules(all_groups[child["rule_group"]])
        _name_from(child, rules, view["name"], _lookup(view, sheet_tokens),
                   count, manual)
        children.append(child)
    return children


def _rename_status(row, item, new):
    row["option"] = OPTION_LABELS["rename"]
    if item.get("owned"):
        _set_status(row, "owned", u"Owned by {0}".format(item["owned"]))
    if new == item["name"]:
        _set_status(row, "unchanged", u"Name doesn't change")


def _group_type(row, item, settings, all_groups, count, rename_only,
                group_of, manual):
    """A model or detail group type, plus rows for its attached detail
    groups and (when copying nested groups) its nested group types."""
    group = all_groups[row["rule_group"]]
    new = _name_from(row, group["rules"]["groups"], item["name"],
                     _lookup(item), count, manual)
    nested = []
    if rename_only:
        _rename_status(row, item, new)
    else:
        row["option_key"] = "type"
        row["option"] = OPTION_LABELS["type"]
        swap = item.get("swap") or 0
        if settings.get("group_swap") and swap and row["copy"] == 1:
            row["option"] += u" \u00B7 swap {0} placed".format(swap)
        if item.get("can_copy") is False:
            _set_status(row, "skipped", u"Revit can't copy this group type")
        if settings.get("group_nested") and item["kind"] == "model_group":
            nested = list(item.get("nested") or ())
            if item.get("nested_unknown"):
                row["messages"].append(
                    u"Not placed anywhere, so its nested groups can't be "
                    u"read; they stay shared with the original")

    children = []
    parts = [(a, "a") for a in item.get("attached") or ()]
    parts += [(n, "n") for n in nested]
    for part, tag in parts:
        key = u"{0}:{1}{2}".format(row["key"], tag, part["id"])
        child = _row(key, part, row["copy"], parent=row["key"])
        child["rule_group"] = group_of(key, row["key"])
        rules = group_part_rules(all_groups[child["rule_group"]])
        child_new = _name_from(child, rules, part["name"],
                               _lookup(part, {"group": new}), count, manual)
        if rename_only:
            _rename_status(child, part, child_new)
        else:
            option = "with_group" if tag == "a" else "type"
            child["option_key"] = option
            child["option"] = OPTION_LABELS[option]
            if row["status"] == "skipped":
                _set_status(child, "skipped", u"Its group isn't copied")
        children.append(child)
    return children


def _names_to_check(rows):
    return [r for r in rows if r.get("group") and r["new_name"]
            and r["status"] not in ("skipped", "owned", "unchanged")]


def _flag_clashes(rows, taken, fix):
    """Mark (or fix) names already in the model or repeated in the batch."""
    checked = _names_to_check(rows)
    for row in rows:   # unchanged names stay in use
        if row["status"] == "unchanged" and row.get("group"):
            taken.claim_name(row["group"], row["new_name"])
    if fix:
        for row in checked:
            group, base = row["group"], row["new_name"]
            name, n = base, 1
            while (not taken.name_free(group, name)
                   or taken.uses.get((group, name.lower()))):
                n += 1
                name = u"{0} ({1})".format(base, n)
            if name != base:
                row["new_name"] = name
                row["new"] = name
            taken.claim_name(group, name)
        return
    for row in checked:
        taken.claim_name(row["group"], row["new_name"])
    for row in checked:
        group, name = row["group"], row["new_name"]
        if not taken.name_free(group, name):
            _set_status(row, "conflict", u"A {0} with this name already "
                        u"exists".format(_noun(row["kind"])))
        elif taken.uses.get((group, name.lower()), 0) > 1:
            _set_status(row, "conflict", u"Another row gets the same name")


def _noun(kind):
    return {"legend": u"legend", "schedule": u"schedule",
            "model_group": u"model group", "nested_group": u"model group",
            "detail_group": u"detail group",
            "attached_group": u"attached detail group"}.get(kind, u"view")


def summary(rows):
    """Counts per status, and whether the batch can run."""
    counts = dict((s, 0) for s in STATUSES)
    for row in rows:
        counts[row["status"]] += 1
    runnable = counts["ok"] > 0 and not any(counts[s] for s in BLOCKING)
    counts["runnable"] = runnable
    counts["total"] = len(rows)
    return counts


def swap_needed(rows, items):
    """True if a rename gives one item another batch item's current name,
    so names must go through a temporary value first."""
    current = set((g, n.lower()) for g, n in _freed(items))
    numbers = set(i["number"].lower() for i in items if i["kind"] == "sheet")
    for row in rows:
        if row["status"] != "ok":
            continue
        if row.get("group") and (row["group"],
                                 row["new_name"].lower()) in current:
            return True
        if row["new_number"] and row["new_number"].lower() in numbers:
            return True
    return False
