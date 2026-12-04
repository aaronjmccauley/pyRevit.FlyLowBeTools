# -*- coding: utf-8 -*-
"""The Save Tab Layout window. IronPython only.

Modal. It only asks for a name: when the user presses Save (or Enter) it
closes with .confirmed and .name set and app.py does the saving.
"""
import os

from System.Windows.Controls import TextChangedEventHandler
from System.Windows.Controls.Primitives import TextBoxBase
from System.Windows.Interop import WindowInteropHelper

from pyrevit import forms

from flylow_tablayouts import APP_NAME, __version__, hints, layout as L
from flylow_ui import theme

XAML = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "save_window.xaml")


class SaveWindow(forms.WPFWindow):

    def __init__(self, uiapp, existing, summary, suggested=u""):
        forms.WPFWindow.__init__(self, XAML)
        theme.load_styles(self)
        theme.apply(self, theme.revit_theme())
        try:
            WindowInteropHelper(self).Owner = uiapp.MainWindowHandle
        except Exception:
            pass
        self.Title = u"Save Tab Layout  ({0} v{1})".format(APP_NAME,
                                                           __version__)
        self.HintText.Text = hints.SAVE_HINT
        self.SummaryText.Text = summary
        self.existing = list(existing)
        self.confirmed = False
        self.name = u""
        for name in self.existing:
            self.NameBox.Items.Add(name)
        self.NameBox.Text = suggested
        # An editable ComboBox has no TextChanged event of its own; its
        # inner TextBox's bubbles up.
        self.NameBox.AddHandler(TextBoxBase.TextChangedEvent,
                                TextChangedEventHandler(self.on_text))
        self.NameBox.SelectionChanged += self.on_pick
        self.SaveButton.Click += self.on_save
        self.CancelButton.Click += self.on_cancel
        self.Loaded += self.on_loaded
        self._refresh()

    def on_loaded(self, sender, args):
        self.NameBox.Focus()

    def _refresh(self, text=None):
        ok, name, replaces = L.check_name(
            self.NameBox.Text if text is None else text, self.existing)
        self.ReplaceText.Text = hints.replace_note(name) if replaces else u""

    def on_text(self, sender, args):
        self._refresh()

    def on_pick(self, sender, args):
        item = self.NameBox.SelectedItem
        if item is not None:
            self._refresh(item)

    def on_save(self, sender, args):
        ok, name, _ = L.check_name(self.NameBox.Text, self.existing)
        if not ok:
            self.HintText.Text = name
            return
        self.name = name
        self.confirmed = True
        self.Close()

    def on_cancel(self, sender, args):
        self.Close()
