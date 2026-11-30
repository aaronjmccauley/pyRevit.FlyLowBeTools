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

from flylow_nomorecopy import placement, revit, screen
from flylow_ui import theme

XAML = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "rename_dialog.xaml")

TITLES = {"view": u"Rename View", "legend": u"Rename Legend",
          "schedule": u"Rename Schedule", "sheet": u"Rename Sheet"}


class RenameDialog(forms.WPFWindow):
    """Shows a RenameForm. .confirmed is True after Rename (Enter).

    It opens centred on the Project Browser, like Revit's own Sheet Title
    box, or centred on Revit if that panel is closed. This box is the one
    exception to "dialogs open centred on Revit" (docs/ui-standards.md
    section 3).
    """

    def __init__(self, uiapp, form, logger=None):
        forms.WPFWindow.__init__(self, XAML)
        theme.load_styles(self)
        theme.apply(self, theme.revit_theme())
        try:
            WindowInteropHelper(self).Owner = uiapp.MainWindowHandle
        except Exception:
            pass
        self.form = form
        self.logger = logger
        self._placed_size = None
        self._owner_rect = None     # what the box centres on, found once
        self.pane_title = revit.project_browser_title(uiapp)
        self.owner_handle = None
        try:
            self.owner_handle = uiapp.MainWindowHandle.ToInt64()
        except Exception:
            pass
        # The XAML opens it centred on Revit (CenterOwner). It's then
        # moved onto the Project Browser in _loaded, so if anything in
        # that move fails the box is still centred on Revit, never left
        # wherever Windows' default position happens to be.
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
        # Let SizeToContent finish so the measured size is the real one.
        self.UpdateLayout()
        self._place()
        self.NameBox.Focus()
        self.NameBox.SelectAll()

    def _rendered(self, sender, args):
        # Last check after the first paint, in case WPF re-applied its
        # centring once SizeToContent settled.
        self._placed_size = None
        self._place()

    def _size_changed(self, sender, args):
        # A late size change (fonts, the views list) could push the box
        # off-screen or off-centre: place it again.
        if self._placed_size is not None:
            self._place()

    def _debug(self, text):
        if self.logger is not None:
            try:
                self.logger.debug(u"NoMoreCopy1: " + text)
            except Exception:
                pass

    def _find_owner(self):
        """The Project Browser's rect, else Revit's main window rect,
        else None. Looked up once per box."""
        if self._owner_rect is None:
            pane = placement.pick_pane(
                screen.revit_windows(self.owner_handle), self.pane_title)
            main = screen.window_rect(self.owner_handle) \
                if self.owner_handle else None
            self._owner_rect = pane or main
            self._debug(u"Project Browser {0!r} at {1}; Revit window {2}"
                        .format(self.pane_title, pane, main))
        return self._owner_rect

    def _place(self):
        """Centre on the Project Browser (or Revit), kept on that
        monitor. Loaded comes before the first paint, so the window never
        shows in the wrong place."""
        try:
            hwnd = WindowInteropHelper(self).Handle.ToInt64()
            rect = screen.window_rect(hwnd)
            if rect is None:
                return
            size = (rect[2] - rect[0], rect[3] - rect[1])
            if size == self._placed_size:
                return
            owner = self._find_owner()
            if owner is None:
                return
            work = screen.work_area(placement.centre_point(owner))
            x, y = placement.place(owner, size, work)
            moved = screen.move_window(hwnd, x, y)
            self._placed_size = size
            self._debug(u"place owner={0} size={1} work={2} -> ({3}, {4}) "
                        u"moved={5} now={6}".format(
                            owner, size, work, x, y, moved,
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
