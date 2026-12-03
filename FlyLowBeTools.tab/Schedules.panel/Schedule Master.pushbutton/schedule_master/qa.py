# -*- coding: utf-8 -*-
"""QA/QC view options: the parameter pane, the filter pane and the
"All areas" view. Pure Python, 2/3 compatible.

None of this ever changes the Revit schedule. Extra parameter columns live
only in the tool, a switched-off filter only changes which rows the tool
shows, and Save & Update still writes parameter values to elements only.
An element joins the schedule by itself once its values pass the
schedule's filters.
"""

# Keys of the tool's own read-only columns (see Column.key).
IN_SCHEDULE_KEY = u"in_schedule"
SCHEME_KEY = u"scheme"

# Picker entry for every area in the model, across area schemes. Offered
# only while an area schedule is open.
ALL_AREAS = u"all_areas"
ALL_AREAS_LABEL = u"All areas (every scheme)"

IN_SCHEDULE_LOCK = (u"Shows whether the Revit schedule lists this element. "
                    u"Change its values so it passes the schedule's filters, "
                    u"then Save & Update.")
SCHEME_LOCK = u"Area scheme. Change it in Revit."

# ScheduleFilterType name -> how the filter pane reads it.
OPERATORS = {
    "Equal": u"equals",
    "NotEqual": u"does not equal",
    "GreaterThan": u"is greater than",
    "GreaterThanOrEqual": u"is at least",
    "LessThan": u"is less than",
    "LessThanOrEqual": u"is at most",
    "Contains": u"contains",
    "NotContains": u"does not contain",
    "BeginsWith": u"begins with",
    "NotBeginsWith": u"does not begin with",
    "EndsWith": u"ends with",
    "NotEndsWith": u"does not end with",
    "HasParameter": u"has the parameter",
    "HasValue": u"has a value",
    "HasNoValue": u"has no value",
}
NO_VALUE_TYPES = ("HasParameter", "HasValue", "HasNoValue")


def field_key(param_id, is_type):
    """Stable key of a parameter column across reloads."""
    return u"p{0}:{1}".format(param_id, u"type" if is_type else u"inst")


def filter_label(field_name, filter_type, value_text=u""):
    """'Is Unit? equals Yes' for one schedule filter."""
    op = OPERATORS.get(filter_type, filter_type)
    if filter_type in NO_VALUE_TYPES:
        return u"{0} {1}".format(field_name, op)
    value = value_text if value_text not in (None, u"") else u"(blank)"
    return u"{0} {1} {2}".format(field_name, op, value)


def exclusion_text(reasons):
    """Tooltip for a row the schedule doesn't list."""
    if not reasons:
        return u"Not in the Revit schedule."
    lines = [u"Not in the Revit schedule. Excluded by:"]
    lines.extend(u"  " + r for r in reasons)
    return u"\n".join(lines)


class ViewOptions(object):
    """What the tool shows on top of the schedule.

    extra     parameter keys added from the pane, in the order added
              ([(key, param_id, is_type, name)])
    disabled  indexes of schedule filters switched off in the filter pane
    all_areas every area in the model, across schemes (area schedules only)
    """

    def __init__(self, extra=None, disabled=None, all_areas=False):
        self.extra = list(extra or [])
        self.disabled = set(disabled or ())
        self.all_areas = bool(all_areas)

    def copy(self):
        return ViewOptions(self.extra, self.disabled, self.all_areas)

    def extra_keys(self):
        return [e[0] for e in self.extra]

    def add_extra(self, key, param_id, is_type, name):
        if key not in self.extra_keys():
            self.extra.append((key, param_id, is_type, name))

    def shows_excluded(self):
        """True when the grid can hold rows the schedule doesn't list."""
        return self.all_areas or bool(self.disabled)

    def hides_rows_of(self, old):
        """True when moving from `old` to these options can drop rows (a
        filter switched back on, or leaving All areas), so edits on those
        rows would be lost."""
        if old.all_areas and not self.all_areas:
            return True
        if self.all_areas:
            return False
        return bool(old.disabled - self.disabled)


def pane_items(available, columns):
    """Rows of the parameter pane.

    available: [{"key", "name", "param_id", "is_type"}] from the schedule's
    schedulable fields. columns: the model's columns. Returns
    [{"key", "name", "tag", "checked", "column", "hidden"}] in the order:
    the schedule's visible fields, its hidden fields, then every other
    parameter by name. `column` is the model column index or None.
    `hidden` marks the schedule's hidden fields, which the pane shows in
    their own Hidden group.
    """
    by_key = {}
    for c, column in enumerate(columns):
        if column.key and not getattr(column, "virtual", False):
            by_key[column.key] = c
    seen, first, second, rest = set(), [], [], []
    for c, column in enumerate(columns):
        if getattr(column, "virtual", False) or not column.param_id:
            continue
        if column.key in seen:
            continue
        seen.add(column.key)
        if column.extra:
            tag = u"tool only"
        elif column.hidden_field:
            tag = u""  # its own group says so
        else:
            tag = u"in schedule"
        if column.is_type:
            tag = (tag + u" · type") if tag else u"type"
        item = {"key": column.key, "name": column.heading, "tag": tag,
                "checked": bool(column.shown), "column": c,
                "hidden": bool(column.hidden_field)}
        (second if column.hidden_field else first).append(item)
    for field in available:
        if field["key"] in seen:
            continue
        seen.add(field["key"])
        rest.append({"key": field["key"], "name": field["name"],
                     "tag": u"type" if field["is_type"] else u"",
                     "checked": False, "column": by_key.get(field["key"]),
                     "hidden": False})
    rest.sort(key=lambda item: item["name"].lower())
    return first + second + rest


def yesno_filter_label(f):
    """Relabel a filter on a Yes/No field: '... equals 1' -> '... equals
    Yes'. `f` is a filter dict from the reader; returns its label."""
    value = f.get("value")
    if value in (u"0", u"1"):
        return filter_label(f["name"], f["type"],
                            u"Yes" if value == u"1" else u"No")
    return f["label"]


def matches(item, needle):
    """Parameter pane search."""
    needle = (needle or u"").strip().lower()
    return not needle or needle in item["name"].lower()
