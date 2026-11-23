# -*- coding: utf-8 -*-
"""The modeless Schedule Editor window. IronPython only.

Every Revit call goes through self.bridge; UI handlers never touch the API.
"""
import os
import traceback
from datetime import datetime

from System import Action, TimeSpan
from System.Collections.Generic import List
from System.Windows import Clipboard, Visibility
from System.Windows.Controls import (
    DataGrid, DataGridEditAction, DataGridEditingUnit,
)
from System.Windows.Controls.Primitives import DataGridRowHeader
from System.Windows.Input import Cursors, Key, Keyboard, ModifierKeys
from System.Windows.Interop import WindowInteropHelper
from System.Windows.Media import VisualTreeHelper
from System.Windows.Threading import DispatcherPriority, DispatcherTimer

from Autodesk.Revit.DB import ElementId

from pyrevit import forms, script

from schedule_editor import clipboard, config
from schedule_editor.bridge import Bridge
from schedule_editor.doc_watch import DocWatch
from schedule_editor.revit_common import make_eid
from schedule_editor.revit_reader import (
    eligible_schedules, parse_requests, read_schedule, schedule_element_ids,
)
from schedule_editor.revit_writer import preflight, save
from schedule_editor.ui import theme
from schedule_editor.ui.grid_adapter import GridAdapter
from schedule_editor.ui.review_dialog import ReviewDialog

XAML = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    "main_window.xaml")


def _ctrl():
    return (Keyboard.Modifiers & ModifierKeys.Control) == ModifierKeys.Control


def _plural(n, word):
    return u"{0} {1}{2}".format(n, word, u"" if n == 1 else u"s")


class MainWindow(forms.WPFWindow):
    """Grid editor bound to one document."""

    def __init__(self, uiapp, doc, start_schedule_id=None, on_gone=None):
        forms.WPFWindow.__init__(self, XAML)
        self.logger = script.get_logger()
        theme.load_styles(self)
        self.theme_name = theme.revit_theme()
        theme.apply(self, self.theme_name)
        try:
            WindowInteropHelper(self).Owner = uiapp.MainWindowHandle
        except Exception:
            pass

        self.uiapp = uiapp
        self.doc = doc
        self.on_gone = on_gone
        self.model = None
        self.schedules = []
        self.picker_ids = []
        self.busy = False
        self.locked = None
        self.editing = False
        self.clip_cache = None
        self.banner_callback = None
        self.closing_confirmed = False

        self.bridge = Bridge(self.logger)
        self.bridge.start()
        self.watch = DocWatch(uiapp, doc, self.on_stale, self.on_lock,
                              self.on_unlock)
        self.watch.subscribe()
        self.adapter = GridAdapter(self.MainGrid, self.on_cell_tooltip)

        self.parse_timer = self._timer(config.PARSE_DELAY_MS, self.on_parse_tick)
        self.filter_timer = self._timer(250, self.on_filter_tick)

        self.PreviewKeyDown += self.on_window_key
        self.Closing += self.on_closing
        self.Closed += self.on_closed
        self._restore_size()

        self.StatusDoc.Text = doc.Title
        self.update_pending()
        self.load_schedule_list(start_schedule_id)

    # ----- small helpers -------------------------------------------------------

    def _timer(self, ms, handler):
        timer = DispatcherTimer()
        timer.Interval = TimeSpan.FromMilliseconds(ms)
        timer.Tick += handler
        return timer

    def later(self, func, priority=DispatcherPriority.Background):
        """Run func after the current event (and API context) has finished."""
        def run():
            try:
                func()
            except Exception:
                self.report_error("Unexpected error", traceback.format_exc())
        self.Dispatcher.BeginInvoke(priority, Action(run))

    def status(self, text):
        self.StatusMessage.Text = text or u""

    def report_error(self, title, details):
        self.logger.error(u"{0}\n{1}".format(title, details))
        last = [line for line in details.strip().splitlines() if line][-1:]
        self.show_banner(u"{0}: {1}".format(title, u"".join(last)), warn=True)

    def set_busy(self, busy, message=None):
        self.busy = busy
        self.Cursor = Cursors.Wait if busy else None
        if message is not None:
            self.status(message)
        self.update_buttons()

    def update_buttons(self):
        idle = not self.busy and self.locked is None
        self.PickerButton.IsEnabled = idle
        self.RefreshButton.IsEnabled = idle and self.model is not None
        self.SaveButton.IsEnabled = (idle and self.model is not None
                                     and self.model.pending_count() > 0)
        self.MainGrid.IsReadOnly = not idle

    def check_doc(self):
        """Raise if the bound document can't be used (call in the bridge)."""
        if not self.doc.IsValidObject:
            raise RuntimeError("The document was closed.")
        if self.locked:
            raise RuntimeError("The document isn't active.")

    def show_banner(self, text, warn=False, action=None):
        """Show the banner; action is (label, callback) or None."""
        self.BannerText.Text = text
        self.Banner.Background = self.FindResource(
            "BannerWarn" if warn else "BannerInfo")
        self.banner_callback = action[1] if action else None
        if action:
            self.BannerAction.Content = action[0]
            self.BannerAction.Visibility = Visibility.Visible
        else:
            self.BannerAction.Visibility = Visibility.Collapsed
        self.Banner.Visibility = Visibility.Visible

    def hide_banner(self):
        self.Banner.Visibility = Visibility.Collapsed
        self.banner_callback = None

    def on_banner_action(self, sender, args):
        callback = self.banner_callback
        self.hide_banner()
        if callback:
            callback()

    def on_banner_close(self, sender, args):
        self.hide_banner()

    # ----- window size ---------------------------------------------------------

    def _restore_size(self):
        try:
            cfg = script.get_config()
            width = float(cfg.get_option("window_width", 0))
            height = float(cfg.get_option("window_height", 0))
            if width > 400 and height > 300:
                self.Width, self.Height = width, height
        except Exception:
            pass

    def _save_size(self):
        try:
            cfg = script.get_config()
            cfg.set_option("window_width", int(self.ActualWidth))
            cfg.set_option("window_height", int(self.ActualHeight))
            script.save_config()
        except Exception:
            pass

    # ----- loading -------------------------------------------------------------

    def load_schedule_list(self, then_load=None):
        def work(uiapp):
            self.check_doc()
            return eligible_schedules(self.doc)

        def done(result, error):
            if error:
                self.report_error(u"Couldn't list schedules", str(error))
                return
            self.schedules = result
            if then_load is not None:
                self.load_schedule(then_load)
            else:
                self.EmptyText.Text = (u"Choose a schedule to edit." if result
                                       else u"This project has no editable "
                                            u"schedules.")
                if result:
                    self.later(self.open_picker)

        self.bridge.submit("list schedules", work, done)

    def load_schedule(self, schedule_id, keep_edits_from=None):
        self.set_busy(True, u"Loading...")

        def work(uiapp):
            self.check_doc()
            return read_schedule(self.doc, schedule_id)

        def done(result, error):
            self.set_busy(False, u"")
            if error:
                self.report_error(u"Couldn't load the schedule", str(error))
                return
            model, stats = result
            message = u""
            if keep_edits_from is not None:
                kept, conflicts, dropped = model.carry_edits_from(
                    keep_edits_from)
                if kept or conflicts or dropped:
                    message = u"Refreshed. Kept {0}; {1}; {2} no longer apply."\
                        .format(_plural(kept, u"edit"),
                                _plural(conflicts, u"conflict"), dropped)
            self.set_model(model, stats)
            self.status(message)

        self.bridge.submit("read schedule", work, done)

    def set_model(self, model, stats):
        self.model = model
        self.clip_cache = None
        self.adapter.build(model)
        ids = set(row.element_id for row in model.rows)
        ids.update(row.type_id for row in model.rows if row.type_id is not None)
        self.watch.loaded_ids = ids
        self.PickerText.Text = model.schedule_name
        self.StatusRows.Text = u"{0} · {1} · read in {2:.1f} s".format(
            _plural(stats["rows"], u"row"), _plural(stats["columns"], u"column"),
            stats["ms"] / 1000.0)
        self.StatusTime.Text = u"Refreshed {0}".format(
            datetime.now().strftime("%H:%M"))
        if model.rows:
            self.EmptyText.Visibility = Visibility.Collapsed
        else:
            self.EmptyText.Text = u"This schedule has no rows."
            self.EmptyText.Visibility = Visibility.Visible
        self.adapter.apply_filter(self.FilterBox.Text)
        self.hide_banner()
        self.update_pending()
        if stats["rows"] > config.LARGE_SCHEDULE_ROWS:
            self.status(u"Large schedule: scrolling and saving may be slower.")

    # ----- schedule picker -----------------------------------------------------

    def open_picker(self):
        self.PickerFilter.Text = u""
        self.fill_picker()
        self.PickerPopup.IsOpen = True
        self.PickerFilter.Focus()

    def fill_picker(self):
        needle = (self.PickerFilter.Text or u"").strip().lower()
        self.PickerList.Items.Clear()
        self.picker_ids = []
        for schedule_id, name in self.schedules:
            if needle and needle not in name.lower():
                continue
            self.PickerList.Items.Add(name)
            self.picker_ids.append(schedule_id)
        if self.picker_ids:
            self.PickerList.SelectedIndex = 0

    def on_picker_open(self, sender, args):
        if not self.schedules:
            self.load_schedule_list()
        else:
            self.open_picker()

    def on_picker_filter(self, sender, args):
        self.fill_picker()

    def on_picker_key(self, sender, args):
        if args.Key == Key.Enter:
            self.choose_schedule()
            args.Handled = True
        elif args.Key == Key.Escape:
            self.PickerPopup.IsOpen = False
            args.Handled = True
        elif args.Key == Key.Down and sender is self.PickerFilter:
            self.PickerList.Focus()

    def on_picker_choose(self, sender, args):
        self.choose_schedule()

    def choose_schedule(self):
        index = self.PickerList.SelectedIndex
        if index < 0 or index >= len(self.picker_ids):
            return
        self.PickerPopup.IsOpen = False
        schedule_id = self.picker_ids[index]
        if self.model is not None and schedule_id == self.model.schedule_id:
            return
        if not self.confirm_discard(u"Switching schedules"):
            return
        self.load_schedule(schedule_id)

    def confirm_discard(self, action):
        if self.model is None or self.model.pending_count() == 0:
            return True
        return forms.alert(
            u"{0} discards {1}. Continue?".format(
                action, _plural(self.model.pending_count(), u"unsaved edit")),
            yes=True, no=True)

    # ----- grid editing --------------------------------------------------------

    def _cell_at(self, item, grid_column):
        return self.adapter.row_index(item), self.adapter.column_index(
            grid_column)

    def on_beginning_edit(self, sender, args):
        if self.busy or self.locked or self.model is None:
            args.Cancel = True
            return
        r, c = self._cell_at(args.Row.Item, args.Column)
        reason = self.model.lock_reason(r, c)
        if reason:
            args.Cancel = True
            self.status(u"Locked: " + reason)
            return
        self.editing = True

    def on_cell_edit_ending(self, sender, args):
        self.editing = False
        if args.EditAction != DataGridEditAction.Commit:
            return
        r, c = self._cell_at(args.Row.Item, args.Column)
        text = args.EditingElement.Text

        def apply():
            self.MainGrid.CommitEdit(DataGridEditingUnit.Row, True)
            self.after_change(self.model.set_text(r, c, text), [(r, c)])

        self.later(apply)

    def after_change(self, result, extra_keys=()):
        keys = set(result.keys)
        keys.update(extra_keys)
        self.adapter.refresh_keys(keys)
        self.update_pending()
        summary = result.summary()
        if summary:
            self.status(summary)
        if self.model.pending_parses():
            self.parse_timer.Stop()
            self.parse_timer.Start()

    def update_pending(self):
        model = self.model
        if model is None:
            self.PendingText.Text = u""
        else:
            pending = len(model.save_items())
            invalid = model.invalid_count()
            if not pending and not invalid:
                self.PendingText.Text = u"No edits"
            else:
                text = _plural(pending, u"edit") + u" pending"
                if invalid:
                    text += u" · {0} invalid".format(invalid)
                self.PendingText.Text = text
        self.update_buttons()

    def on_grid_key(self, sender, args):
        if self.editing or self.model is None:
            return
        key = args.Key
        handled = True
        if _ctrl() and key == Key.C:
            self.copy_selection()
        elif _ctrl() and key == Key.V:
            self.run_edit(self.paste_clipboard)
        elif _ctrl() and key == Key.D:
            self.run_edit(lambda sel, vr, vc: self.model.fill(sel, vr, vc,
                                                              "down"))
        elif _ctrl() and key == Key.R:
            self.run_edit(lambda sel, vr, vc: self.model.fill(sel, vr, vc,
                                                              "right"))
        elif key == Key.Delete:
            self.run_edit(self.model.clear)
        elif _ctrl() and key == Key.Z:
            self.run_edit(lambda sel, vr, vc: self.model.undo())
        elif _ctrl() and key == Key.Y:
            self.run_edit(lambda sel, vr, vc: self.model.redo())
        else:
            handled = False
        if handled:
            args.Handled = True

    def on_window_key(self, sender, args):
        if args.Key == Key.S and _ctrl():
            args.Handled = True
            self.on_save(None, None)
        elif args.Key == Key.F5:
            args.Handled = True
            self.on_refresh(None, None)

    def run_edit(self, operation):
        if self.busy or self.locked:
            self.status(u"Editing is paused right now.")
            return
        selected, vis_rows, vis_cols = self.adapter.selection()
        result = operation(selected, vis_rows, vis_cols)
        if result is not None:
            self.after_change(result)

    def copy_selection(self):
        selected, vis_rows, vis_cols = self.adapter.selection()
        if not selected:
            return
        texts, specs = self.model.copy_block(selected, vis_rows, vis_cols)
        text = clipboard.format_tsv(texts)
        try:
            Clipboard.SetText(text)
        except Exception:
            self.status(u"The clipboard is busy; try again.")
            return
        self.clip_cache = (text, specs)
        self.status(u"Copied {0}.".format(_plural(len(selected), u"cell")))

    def paste_clipboard(self, selected, vis_rows, vis_cols):
        try:
            text = Clipboard.GetText() if Clipboard.ContainsText() else u""
        except Exception:
            text = u""
        if not text or not selected:
            return None
        if self.clip_cache is not None and self.clip_cache[0] == text:
            block = self.clip_cache[1]
        else:
            block = [[("text", value) for value in row]
                     for row in clipboard.parse_tsv(text)]
        return self.model.paste(block, selected, vis_rows, vis_cols)

    def on_cell_tooltip(self, sender, args):
        try:
            r = self.adapter.row_index(sender.DataContext)
            c = self.adapter.column_index(sender.Column)
            tip = self.model.tooltip(r, c)
        except Exception:
            tip = None
        if tip:
            sender.ToolTip = tip
        else:
            args.Handled = True

    def on_grid_double_click(self, sender, args):
        node = args.OriginalSource
        while node is not None and not isinstance(node, (DataGridRowHeader,
                                                         DataGrid)):
            try:
                node = VisualTreeHelper.GetParent(node)
            except Exception:
                return
        if not isinstance(node, DataGridRowHeader) or self.model is None:
            return
        r = self.adapter.row_index(node.DataContext)
        element_id = self.model.rows[r].element_id

        def work(uiapp):
            uidoc = uiapp.ActiveUIDocument
            if uidoc is None or not uidoc.Document.Equals(self.doc):
                raise RuntimeError("Switch to the document first.")
            ids = List[ElementId]([make_eid(element_id)])
            uidoc.Selection.SetElementIds(ids)
            uidoc.ShowElements(ids)

        def done(result, error):
            if error:
                self.status(str(error))

        self.bridge.submit("show element", work, done)

    # ----- parsing typed lengths -----------------------------------------------

    def on_parse_tick(self, sender, args):
        self.parse_timer.Stop()
        if self.model is None:
            return
        requests = [((r, c), self.model.columns[c].spec, text)
                    for r, c, text in self.model.pending_parses()]
        if not requests:
            return
        model = self.model

        def work(uiapp):
            self.check_doc()
            return parse_requests(self.doc, requests)

        def done(result, error):
            if error or model is not self.model:
                return
            self.after_change(model.apply_parse(result))

        self.bridge.submit("parse values", work, done)

    # ----- filter --------------------------------------------------------------

    def on_filter_changed(self, sender, args):
        self.FilterHint.Visibility = (Visibility.Collapsed if self.FilterBox.Text
                                      else Visibility.Visible)
        self.filter_timer.Stop()
        self.filter_timer.Start()

    def on_filter_tick(self, sender, args):
        self.filter_timer.Stop()
        self.MainGrid.CommitEdit(DataGridEditingUnit.Row, True)
        self.adapter.apply_filter(self.FilterBox.Text)

    # ----- refresh -------------------------------------------------------------

    def on_refresh(self, sender, args):
        if self.busy or self.locked or self.model is None:
            return
        self.MainGrid.CommitEdit(DataGridEditingUnit.Row, True)
        old = self.model
        self.later(lambda: self.load_schedule(old.schedule_id,
                                              keep_edits_from=old),
                   DispatcherPriority.ContextIdle)

    # ----- save ----------------------------------------------------------------

    def on_save(self, sender, args):
        if self.busy or self.locked or self.model is None:
            return
        self.MainGrid.CommitEdit(DataGridEditingUnit.Cell, True)
        self.MainGrid.CommitEdit(DataGridEditingUnit.Row, True)
        # Let a just-committed cell edit reach the model first.
        self.later(self.start_save, DispatcherPriority.ContextIdle)

    def start_save(self):
        items = self.model.save_items()
        if not items:
            invalid = self.model.invalid_count()
            self.status(u"Nothing to save." + (
                u" Fix or clear {0} first.".format(
                    _plural(invalid, u"invalid cell")) if invalid else u""))
            return
        self.set_busy(True, u"Checking edits against the model...")

        def work(uiapp):
            self.check_doc()
            return preflight(self.doc, items)

        def done(result, error):
            self.set_busy(False, u"")
            if error:
                self.report_error(u"Couldn't check the edits", str(error))
                return
            self.later(lambda: self.review(items, result))

        self.bridge.submit("preflight", work, done)

    def review(self, items, report):
        dialog = ReviewDialog(self, items, report, self.model.invalid_count(),
                              self.theme_name)
        dialog.ShowDialog()
        if not dialog.confirmed:
            self.status(u"Save cancelled.")
            return
        keep_mine = dialog.keep_mine
        model = self.model
        self.set_busy(True, u"Saving...")

        def work(uiapp):
            self.check_doc()
            outcome = save(self.doc, items, keep_mine)
            outcome["present"] = schedule_element_ids(self.doc,
                                                      model.schedule_id)
            return outcome

        def done(outcome, error):
            self.set_busy(False, u"")
            if error:
                self.report_error(u"Save failed; nothing was written",
                                  str(error))
                return
            self.apply_outcome(model, outcome)

        self.bridge.submit("save", work, done)

    def apply_outcome(self, model, outcome):
        results = outcome["results"]
        conflicts = dict((key, r["conflict_text"]) for key, r in results.items()
                         if "conflict_text" in r)
        others = dict((key, r) for key, r in results.items()
                      if key not in conflicts)
        keys = set(model.apply_save_results(others, outcome["present"]).keys)
        keys.update(model.mark_conflicts(conflicts).keys)
        if model is self.model:
            self.adapter.refresh_keys(keys)
            self.update_pending()

        counts = {"saved": 0, "warning": 0, "skipped": 0, "failed": 0}
        warnings = []
        for r in results.values():
            counts[r["status"]] = counts.get(r["status"], 0) + 1
            if r["status"] == "warning" and r.get("reason"):
                warnings.append(r["reason"])
        parts = [u"Saved {0}.".format(counts["saved"] + counts["warning"])]
        if counts["skipped"]:
            parts.append(u"Skipped {0} (hover the orange cells for why)."
                         .format(counts["skipped"]))
        if counts["failed"]:
            parts.append(u"Failed {0}.".format(counts["failed"]))
        if warnings:
            parts.append(u"Revit warnings: {0}".format(u"; ".join(
                sorted(set(warnings))[:3])))
        if outcome.get("borrowed", 0) > config.SYNC_NUDGE_THRESHOLD:
            parts.append(u"{0} elements are now borrowed: Synchronize with "
                         u"Central when you can.".format(outcome["borrowed"]))
        warn = bool(counts["skipped"] or counts["failed"] or warnings)
        self.show_banner(u" ".join(parts), warn=warn)

    # ----- document watch ------------------------------------------------------

    def on_stale(self, text):
        if self.busy or self.model is None:
            return
        self.show_banner(text, action=(u"Refresh", lambda: self.on_refresh(
            None, None)))

    def on_lock(self, reason):
        if self.locked == "closed":
            return
        self.locked = reason
        self.MainGrid.CancelEdit()
        if reason == "closed":
            self.show_banner(u"The document was closed. Close this window.",
                             warn=True)
        else:
            self.show_banner(u"Another document is active. Switch back to "
                             u"{0} to keep editing.".format(self.doc.Title),
                             warn=True)
        self.update_buttons()

    def on_unlock(self):
        if self.locked == "inactive":
            self.locked = None
            self.hide_banner()
            self.update_buttons()

    # ----- closing -------------------------------------------------------------

    def on_closing(self, sender, args):
        if self.closing_confirmed or self.locked == "closed":
            return
        if self.model is not None and self.model.pending_count() > 0:
            if not forms.alert(u"Close and discard {0}?".format(
                    _plural(self.model.pending_count(), u"unsaved edit")),
                    yes=True, no=True):
                args.Cancel = True
                return
        self.closing_confirmed = True

    def on_closed(self, sender, args):
        self._save_size()
        self.parse_timer.Stop()
        self.filter_timer.Stop()
        watch, bridge = self.watch, self.bridge
        bridge.submit("clean up", lambda uiapp: watch.unsubscribe(),
                      lambda result, error: bridge.dispose())
        if self.on_gone:
            self.on_gone()
