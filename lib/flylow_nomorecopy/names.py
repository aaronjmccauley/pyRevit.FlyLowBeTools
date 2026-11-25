# -*- coding: utf-8 -*-
"""The rename form's logic. Pure Python.

RenameForm holds what the dialog shows (name, sheet number, the suffix for
views copied with a sheet, and each of those views' names), suggests
names as the user types, and checks every field the way Revit will:
forbidden characters, view names unique within their view type, sheet
numbers unique. The dialog only moves text between its boxes and this
object, so all of it is tested off Revit.

Views copied with a sheet (decided by Aaron, 2026-11-25): they're renamed
too. Their suggested name is the view's own name without Revit's
" Copy 1", plus the sheet's suffix: whatever the user added after the
sheet's original name. "Plans" renamed "Plans - Option B" gives the
suffix " - Option B", so "Level 1 Copy 1" becomes "Level 1 - Option B".
The suffix and each view name can be typed over. With no suffix, the
views keep Revit's names.

existing: {"names": {group: set of names}, "numbers": set of numbers}
for the whole model, the new elements included. Comparisons ignore
capitals, as Revit's do.
"""
from flylow_rename import plan
from flylow_rename import rules as R

# Uniqueness groups (see revit.group_of) that read better by hand.
_GROUP_LABELS = {
    u"Schedule": u"schedule",
    u"Legend": u"legend",
    u"ThreeD": u"3D view",
    u"DraftingView": u"drafting view",
    u"EngineeringPlan": u"structural plan",
    u"CeilingPlan": u"ceiling plan",
    u"AreaPlan": u"area plan",
}


def group_label(group):
    """'FloorPlan' -> 'floor plan', for messages."""
    if not group:
        return u"view"
    if group in _GROUP_LABELS:
        return _GROUP_LABELS[group]
    out = u""
    for i, ch in enumerate(group):
        if i and ch.isupper() and not group[i - 1].isupper():
            out += u" "
        out += ch
    return out.lower()


def _lower_sets(existing):
    names = dict((g, set(n.lower() for n in s))
                 for g, s in (existing or {}).get("names", {}).items())
    numbers = set(n.lower() for n in (existing or {}).get("numbers", ()))
    return names, numbers


def derive_suffix(base, new_name):
    """What the user added after the original name, or u"".

    base is the original name (without " Copy 1"). Revit's own " Copy 1"
    is never part of the suffix.
    """
    new_name = R.strip_copy(new_name or u"")
    if base and new_name.lower().startswith(base.lower()):
        return new_name[len(base):]
    return u""


def view_name(current, suffix):
    """Suggested name for a view copied with a sheet."""
    if not suffix:
        return current
    return R.strip_copy(current) + suffix


class RenameForm(object):
    """State and checks for one rename.

    kind:     "sheet", or "view" | "legend" | "schedule"
    element:  {"id", "name", "group", "number" (sheets)}; name and
              number are Revit's defaults for the new element.
    views:    sheets only: [{"id", "name", "group"}] copied with it.
    """

    def __init__(self, kind, element, existing, views=()):
        self.kind = kind
        self.is_sheet = kind == "sheet"
        self.element = element
        self.current_name = element.get("name") or u""
        self.current_number = element.get("number") or u""
        self.name = self.current_name
        self.number = self.current_number
        self.base_name = R.strip_copy(self.current_name)
        self.suffix = derive_suffix(self.base_name, self.name)
        self.suffix_typed = False
        self.views = [{"id": v["id"], "current": v.get("name") or u"",
                       "group": v.get("group"), "name": v.get("name") or u"",
                       "typed": False} for v in views or ()]
        self._names, self._numbers = _lower_sets(existing)
        self._refresh_views()

    # ----- edits ------------------------------------------------------

    def set_name(self, text):
        self.name = text or u""
        if self.is_sheet and not self.suffix_typed:
            self.suffix = derive_suffix(self.base_name, self.name)
            self._refresh_views()

    def set_number(self, text):
        self.number = text or u""

    def set_suffix(self, text):
        text = text or u""
        self.suffix = text
        self.suffix_typed = text != derive_suffix(self.base_name, self.name)
        self._refresh_views()

    def set_view_name(self, view_id, text):
        row = self._row(view_id)
        if row is None:
            return
        row["name"] = text or u""
        row["typed"] = row["name"] != view_name(row["current"], self.suffix)

    def suggested(self, view_id):
        row = self._row(view_id)
        return view_name(row["current"], self.suffix) if row else u""

    def _row(self, view_id):
        for row in self.views:
            if row["id"] == view_id:
                return row
        return None

    def _refresh_views(self):
        for row in self.views:
            if not row["typed"]:
                row["name"] = view_name(row["current"], self.suffix)

    # ----- checks -----------------------------------------------------

    def _name_taken(self, group, name, current):
        if name.lower() == current.lower():
            return False
        return name.lower() in self._names.get(group, set())

    def errors(self):
        """{field: message} for every problem. Fields: "name", "number",
        and ("view", id) for views copied with a sheet."""
        found = {}
        what = u"The sheet name" if self.is_sheet else u"The name"
        problem = plan.check_text(self.name, what)
        if problem is None and not self.is_sheet and self._name_taken(
                self.element.get("group"), self.name, self.current_name):
            problem = u"Another {0} already has this name.".format(
                group_label(self.element.get("group")))
        if problem:
            found["name"] = problem
        if self.is_sheet:
            problem = plan.check_text(self.number, u"The sheet number")
            if problem is None \
                    and self.number.lower() != self.current_number.lower() \
                    and self.number.lower() in self._numbers:
                problem = u"Another sheet already has this number."
            if problem:
                found["number"] = problem
            found.update(self._view_errors())
        return found

    def _view_errors(self):
        found = {}
        uses = {}
        for row in self.views:
            key = (row["group"], row["name"].lower())
            uses[key] = uses.get(key, 0) + 1
        for row in self.views:
            problem = plan.check_text(row["name"], u"The view name")
            if problem is None and self._name_taken(row["group"], row["name"],
                                                    row["current"]):
                problem = u"Another {0} already has this name.".format(
                    group_label(row["group"]))
            if problem is None and uses[(row["group"],
                                         row["name"].lower())] > 1:
                problem = u"Two views on this sheet would get this name."
            if problem:
                found[("view", row["id"])] = problem
        return found

    def ok(self):
        return not self.errors()

    # ----- result -----------------------------------------------------

    def changes(self):
        """What to write: {"name", "number", "views": [(id, name)]}, with
        None (or no entry) for anything left as Revit named it."""
        result = {
            "name": self.name if self.name != self.current_name else None,
            "number": None,
            "views": [(row["id"], row["name"]) for row in self.views
                      if row["name"] != row["current"]],
        }
        if self.is_sheet and self.number != self.current_number:
            result["number"] = self.number
        return result

    def has_changes(self):
        c = self.changes()
        return bool(c["name"] is not None or c["number"] is not None
                    or c["views"])
