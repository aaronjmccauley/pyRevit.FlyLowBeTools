# -*- coding: utf-8 -*-
"""Pre-save review: every change, conflict and skip, plus the borrow count."""
import os

import clr
from System import String
from System.Data import DataTable
from System.Windows import Visibility

from pyrevit import forms

from schedule_editor import config
from schedule_editor.ui import theme

XAML = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "review_dialog.xaml")

RESULT_TEXT = {
    "ok": u"Will save",
    "conflict": u"Conflict: {detail} Skipped unless overwritten.",
    "owned": u"Skipped: owned by {detail}.",
    "reload": u"Skipped: needs Reload Latest.",
    "deleted": u"Skipped: deleted.",
    "missing": u"Skipped: {detail}",
    "readonly": u"Skipped: {detail}",
    "invalid": u"Skipped: invalid value. {detail}",
}


class ReviewDialog(forms.WPFWindow):
    """Modal. After ShowDialog(), read .confirmed and .keep_mine."""

    def __init__(self, owner, items, preflight, invalid_count, theme_name):
        forms.WPFWindow.__init__(self, XAML)
        theme.load_styles(self)
        theme.apply(self, theme_name)
        self.Owner = owner
        self.confirmed = False
        self.keep_mine = False
        self.report = preflight["items"]
        self.items = items

        table = DataTable()
        for name in ("element", "field", "old", "new", "result"):
            table.Columns.Add(name, clr.GetClrType(String))
        self.counts = {"ok": 0, "conflict": 0, "skip": 0}
        flags = 0
        for item in items:
            entry = self.report.get(item["key"], {"status": "ok"})
            status = entry["status"]
            text = RESULT_TEXT.get(status, status).format(
                detail=entry.get("detail", u""))
            if entry.get("flag"):
                text += u"  " + entry["flag"]
                flags += 1
            if item["is_type"]:
                text += u"  (type: {0} row(s))".format(len(item["rows"]))
            if status == "ok":
                self.counts["ok"] += 1
            elif status == "conflict":
                self.counts["conflict"] += 1
            else:
                self.counts["skip"] += 1
            target = (u"Type {0}" if item["is_type"] else u"{0}").format(
                item["target_id"])
            table.Rows.Add(target, item["heading"],
                           entry.get("current_text", item["old_text"]),
                           entry.get("new_text") or item["text"], text)
        self.ChangeGrid.ItemsSource = table.DefaultView

        details = []
        if preflight.get("workshared"):
            details.append(u"{0} element(s) will be borrowed until you "
                           u"synchronize.".format(preflight.get("borrow", 0)))
        if flags:
            details.append(u"{0} length(s) change by more than {1:g}x; check "
                           u"them.".format(flags, config.LENGTH_CHANGE_FACTOR))
        if invalid_count:
            details.append(u"{0} invalid cell(s) are not included; fix or "
                           u"clear them in the grid.".format(invalid_count))
        details.append(u"The save is one Revit undo step.")
        self.Details.Text = u" ".join(details)
        if self.counts["conflict"]:
            self.KeepMine.Visibility = Visibility.Visible
        self._update()

    def _update(self):
        saving = self.counts["ok"] + (self.counts["conflict"]
                                      if self.keep_mine else 0)
        skipped = self.counts["skip"] + (0 if self.keep_mine
                                         else self.counts["conflict"])
        self.Headline.Text = u"{0} change(s) will be saved{1}.".format(
            saving, u", {0} skipped".format(skipped) if skipped else u"")
        self.SaveButton.Content = u"Save {0} change(s)".format(saving)
        self.SaveButton.IsEnabled = saving > 0

    def on_keep_mine(self, sender, args):
        self.keep_mine = bool(self.KeepMine.IsChecked)
        self._update()

    def on_confirm(self, sender, args):
        self.confirmed = True
        self.Close()

    def on_cancel(self, sender, args):
        self.Close()
