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

from flylow_nomorecopy import placement, screen
from flylow_ui import theme

XAML = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "rename_dialog.xaml")

TITLES = {"view": u"Rename View", "legend": u"Rename Legend",
          "schedule": u"Rename Schedule", "sheet": u"Rename Sheet"}


class RenameDialog(forms.WPFWindow):
    """Shows a RenameForm. .confirmed is True after Rename (Enter).

    anchor: the mouse pointer (x, y) in physical pixels to open at, or
    None to open centred on Revit. This box is the one exception to
    "dialogs open centred" (docs/ui-standards.md section 3).
    """

    def __init__(self, uiapp, form, anchor=None, logger=None):
        forms.WPFWindow.__init__(self, XAML)
        theme.load_styles(self)
        theme.apply(self, theme.revit_theme())
        try:
            WindowInteropHelper(self).Owner = uiapp.MainWindowHandle
        except Exception:
            pass
        self.form = form
        self.anchor = anchor
        self.logger = logger
        self._placed_size = None
        self.owner_handle = None
        try:
            self.owner_handle = uiapp.MainWindowHandle.ToInt64()
        except Exception:
            pass
        # The XAML opens it centred on Revit (CenterOwner). With an anchor
        # it's then moved to the pointer in _loaded, so if anything in
        # that move fails the box is still centred, never left wherever
        # Windows' default position happens to be.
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
        self.SizeChanged += self._size_changed
        self.ContentRendered += self._rendered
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
        if self.anchor is not None:
            # Let SizeToContent finish so the measured size is the real one.
            self.UpdateLayout()
            self._place()
        self.NameBox.Focus()
        self.NameBox.SelectAll()

    def _rendered(self, sender, args):
        # Last check after the first paint, in case WPF re-applied its
        # centring once SizeToContent settled.
        if self.anchor is not None:
            self._placed_size = None
            self._place()

    def _size_changed(self, sender, args):
        # A late size change (fonts, the views list) could push the box
        # off-screen or away from the pointer: place it again.
        if self.anchor is not None and self._placed_size is not None:
            self._place()

    def _debug(self, text):
        if self.logger is not None:
            try:
                self.logger.debug(u"NoMoreCopy1: " + text)
            except Exception:
                pass

    def _place(self):
        """Move to the pointer, kept on its monitor; centred on Revit if
        Win32 can't tell us enough. Loaded comes before the first paint,
        so the window never shows in the wrong place."""
        try:
            hwnd = WindowInteropHelper(self).Handle.ToInt64()
            rect = screen.window_rect(hwnd)
            if rect is None:
                return
            size = (rect[2] - rect[0], rect[3] - rect[1])
            if size == self._placed_size:
                return
            work = screen.work_area(self.anchor)
            if work is not None:
                offset = placement.scaled_offset(
                    screen.dpi_scale(self.anchor))
                x, y = placement.place(self.anchor, size, work, offset)
            else:
                owner = screen.window_rect(self.owner_handle) \
                    if self.owner_handle else None
                if owner is None:
                    return
                x, y = placement.centre_on(owner, size)
            moved = screen.move_window(hwnd, x, y)
            self._placed_size = size
            self._debug(u"place anchor={0} size={1} work={2} -> ({3}, {4}) "
                        u"moved={5} now={6}".format(
                            self.anchor, size, work, x, y, moved,
                            screen.window_rect(hwnd)))
        except Exception as err:
            self._debug(u"place failed: {0}".format(err))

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
