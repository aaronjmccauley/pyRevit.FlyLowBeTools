# -*- coding: utf-8 -*-
"""The rename dialog. IronPython (Revit) only.

Small, modal and keyboard-first, like Revit's own Rename box: the name is
selected on open so typing replaces it, Enter renames, Esc keeps Revit's
name. All naming logic and checks are in flylow_nomorecopy.names; this
module moves text between the boxes and the RenameForm.
"""
import os

from System.Windows import Thickness, Visibility
from System.Windows.Controls import StackPanel, TextBlock, TextBox
from System.Windows.Interop import WindowInteropHelper

from pyrevit import forms

from flylow_ui import theme

XAML = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "rename_dialog.xaml")

TITLES = {"view": u"Rename View", "legend": u"Rename Legend",
          "schedule": u"Rename Schedule", "sheet": u"Rename Sheet"}


class RenameDialog(forms.WPFWindow):
    """Shows a RenameForm. .confirmed is True after Rename (Enter)."""

    def __init__(self, uiapp, form):
        forms.WPFWindow.__init__(self, XAML)
        theme.load_styles(self)
        theme.apply(self, theme.revit_theme())
        try:
            WindowInteropHelper(self).Owner = uiapp.MainWindowHandle
        except Exception:
            pass
        self.form = form
        self.confirmed = False
        self._updating = False
        self._view_boxes = {}   # view id -> (TextBox, message TextBlock)
        self.Title = TITLES.get(form.kind, u"Rename")

        self.NameBox.Text = form.name
        self.NameBox.TextChanged += self._name_changed
        if form.is_sheet:
            self.NumberPanel.Visibility = Visibility.Visible
            self.NumberBox.Text = form.number
            self.NumberBox.TextChanged += self._number_changed
            if form.views:
                self._build_view_rows()
                self.ViewsPanel.Visibility = Visibility.Visible
                self.SuffixBox.Text = form.suffix
                self.SuffixBox.TextChanged += self._suffix_changed
        self.OkButton.Click += self._ok
        self.Loaded += self._loaded
        self._refresh()

    # ----- setup ------------------------------------------------------

    def _build_view_rows(self):
        for row in self.form.views:
            panel = StackPanel()
            panel.Margin = Thickness(0, 0, 0, 6)
            label = TextBlock()
            label.Text = u"Revit named it: {0}".format(row["current"])
            label.Style = self.FindResource("Muted")
            label.Margin = Thickness(0, 0, 0, 2)
            box = TextBox()
            box.Height = 26
            box.Text = row["name"]
            box.Tag = row["id"]
            box.ToolTip = (u"This view's new name. It follows the suffix "
                           u"until you type over it.")
            box.TextChanged += self._view_changed
            message = TextBlock()
            message.Style = self.FindResource("Muted")
            message.Margin = Thickness(0, 2, 0, 0)
            message.Visibility = Visibility.Collapsed
            panel.Children.Add(label)
            panel.Children.Add(box)
            panel.Children.Add(message)
            self.ViewRows.Children.Add(panel)
            self._view_boxes[row["id"]] = (box, message)

    def _loaded(self, sender, args):
        self.NameBox.Focus()
        self.NameBox.SelectAll()

    # ----- edits ------------------------------------------------------

    def _name_changed(self, sender, args):
        if self._updating:
            return
        self.form.set_name(self.NameBox.Text)
        self._refresh()

    def _number_changed(self, sender, args):
        if self._updating:
            return
        self.form.set_number(self.NumberBox.Text)
        self._refresh()

    def _suffix_changed(self, sender, args):
        if self._updating:
            return
        self.form.set_suffix(self.SuffixBox.Text)
        self._refresh()

    def _view_changed(self, sender, args):
        if self._updating:
            return
        self.form.set_view_name(sender.Tag, sender.Text)
        self._refresh()

    # ----- display ----------------------------------------------------

    def _show(self, box, message, problem):
        if problem:
            message.Text = problem
            message.Visibility = Visibility.Visible
            box.BorderBrush = self.FindResource("InvalidBorder")
        else:
            message.Visibility = Visibility.Collapsed
            box.ClearValue(TextBox.BorderBrushProperty)

    def _refresh(self):
        """Copy the form's suggestions into the boxes the user hasn't
        typed in, then show every problem and enable Rename if none."""
        self._updating = True
        try:
            if self.form.is_sheet and self.form.views:
                if self.SuffixBox.Text != self.form.suffix:
                    self.SuffixBox.Text = self.form.suffix
                for row in self.form.views:
                    box, _ = self._view_boxes[row["id"]]
                    if box.Text != row["name"]:
                        box.Text = row["name"]
        finally:
            self._updating = False
        errors = self.form.errors()
        self._show(self.NameBox, self.NameMsg, errors.get("name"))
        if self.form.is_sheet:
            self._show(self.NumberBox, self.NumberMsg, errors.get("number"))
            for view_id, (box, message) in self._view_boxes.items():
                self._show(box, message, errors.get(("view", view_id)))
        self.OkButton.IsEnabled = not errors

    def _ok(self, sender, args):
        if self.form.errors():
            return
        self.confirmed = True
        self.Close()
