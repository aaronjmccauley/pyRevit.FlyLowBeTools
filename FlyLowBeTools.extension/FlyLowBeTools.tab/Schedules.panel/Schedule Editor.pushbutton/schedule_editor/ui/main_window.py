# -*- coding: utf-8 -*-
"""The modeless Schedule Editor window. IronPython only.

Every Revit call goes through self.bridge; UI handlers never touch the API.
"""
import os
import traceback
from datetime import datetime

from System import Action, TimeSpan
from System.Collections.Generic import List
from System.Windows import Clipboard, Point, Visibility
from System.Windows.Controls import (
    Canvas, DataGrid, DataGridCell, DataGridCellInfo, DataGridEditAction,
    DataGridEditingUnit, DataGridRow, ScrollChangedEventHandler, ScrollViewer,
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
        self.fill_rect = None     # visible (top, left, bottom, right)
        self.fill_drag = None     # {"source": rect, "target": rect} while dragging

        self.bridge = Bridge(self.logger)
        self.bridge.start()
        self.watch = DocWatch(uiapp, doc, self.on_stale, self.on_lock,
                              self.on_unlock, self.on_schedule_activated)
        self.watch.subscribe()
        self.adapter = GridAdapter(self.MainGrid, self.on_cell_tooltip)

        self.parse_timer = self._timer(config.PARSE_DELAY_MS, self.on_parse_tick)
        self.filter_timer = self._timer(250, self.on_filter_tick)

        self.MainGrid.SelectedCellsChanged += self.on_selection_changed
        self.MainGrid.AddHandler(ScrollViewer.ScrollChangedEvent,
                                 ScrollChangedEventHandler(self.on_grid_moved))
        self.MainGrid.SizeChanged += self.on_grid_moved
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
        self.fill_rect = None
        self.FillHandle.Visibility = Visibility.Collapsed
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
        self.PickerPanel.Visibility = Visibility.Visible
        self.PickerFilter.Focus()

    def close_picker(self):
        self.PickerPanel.Visibility = Visibility.Collapsed

    def fill_picker(self):
        needle = (self.PickerFilter.Text or u"").strip().lower()
        self.PickerList.Items.Clear()
        self.picker_ids = []
        current = self.model.schedule_id if self.model is not None else None
        for schedule_id, name in self.schedules:
            if needle and needle not in name.lower():
                continue
            self.PickerList.Items.Add(name)
            self.picker_ids.append(schedule_id)
            if schedule_id == current:
                self.PickerList.SelectedIndex = len(self.picker_ids) - 1
        if self.picker_ids and self.PickerList.SelectedIndex < 0:
            self.PickerList.SelectedIndex = 0
        if self.PickerList.SelectedItem is not None:
            self.PickerList.ScrollIntoView(self.PickerList.SelectedItem)

    def on_picker_open(self, sender, args):
        try:
            if self.PickerPanel.Visibility == Visibility.Visible:
                self.close_picker()
            elif not self.schedules:
                self.status(u"Listing schedules...")
                self.load_schedule_list()
            else:
                self.open_picker()
        except Exception:
            self.report_error(u"Couldn't open the schedule list",
                              traceback.format_exc())

    def on_picker_filter(self, sender, args):
        self.fill_picker()

    def on_picker_key(self, sender, args):
        if args.Key == Key.Enter:
            self.choose_schedule()
            args.Handled = True
        elif args.Key == Key.Escape:
            self.close_picker()
            self.MainGrid.Focus()
            args.Handled = True
        elif args.Key == Key.Down and sender is self.PickerFilter:
            self.PickerList.Focus()

    def on_picker_choose(self, sender, args):
        self.choose_schedule()

    def on_grid_mouse_down(self, sender, args):
        if self.PickerPanel.Visibility == Visibility.Visible:
            self.close_picker()

    def choose_schedule(self):
        index = self.PickerList.SelectedIndex
        if index < 0 or index >= len(self.picker_ids):
            return
        self.close_picker()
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
        self.FillHandle.Visibility = Visibility.Collapsed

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
        self.later(self.place_fill_handle, DispatcherPriority.Loaded)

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

    # ----- fill handle (drag fill) ---------------------------------------------

    def on_selection_changed(self, sender, args):
        if self.fill_drag is not None:
            return
        self.later(self.update_fill_rect, DispatcherPriority.Loaded)

    def on_grid_moved(self, sender, args):
        self.later(self.place_fill_handle, DispatcherPriority.Loaded)

    def update_fill_rect(self):
        """Remember the selection's bounding rectangle, then place the handle."""
        if self.model is None:
            return
        selected, _, _ = self.adapter.selection()
        if not selected:
            self.fill_rect = None
        else:
            self.fill_rect = (min(vr for vr, _ in selected),
                              min(vc for _, vc in selected),
                              max(vr for vr, _ in selected),
                              max(vc for _, vc in selected))
        self.place_fill_handle()

    def _display_columns(self):
        return sorted(self.MainGrid.Columns, key=lambda col: col.DisplayIndex)

    def _cell_element(self, vr, vc):
        """The DataGridCell at visible (vr, vc), or None if not on screen."""
        grid = self.MainGrid
        if vr < 0 or vr >= grid.Items.Count:
            return None
        columns = self._display_columns()
        if vc < 0 or vc >= len(columns):
            return None
        row = grid.ItemContainerGenerator.ContainerFromIndex(vr)
        if not isinstance(row, DataGridRow):
            return None
        content = columns[vc].GetCellContent(row)
        node = content
        while node is not None and not isinstance(node, DataGridCell):
            node = VisualTreeHelper.GetParent(node)
        return node

    def place_fill_handle(self):
        handle = self.FillHandle
        rect = (self.fill_drag["target"] if self.fill_drag is not None
                else self.fill_rect)
        if (rect is None or self.model is None or self.busy or self.locked
                or self.editing):
            handle.Visibility = Visibility.Collapsed
            return
        cell = self._cell_element(rect[2], rect[3])
        if cell is None or not cell.IsVisible:
            handle.Visibility = Visibility.Collapsed
            return
        corner = cell.TranslatePoint(Point(cell.ActualWidth, cell.ActualHeight),
                                     self.FillLayer)
        if (corner.X < 0 or corner.Y < 0 or corner.X > self.FillLayer.ActualWidth
                or corner.Y > self.FillLayer.ActualHeight):
            handle.Visibility = Visibility.Collapsed
            return
        Canvas.SetLeft(handle, corner.X - 5)
        Canvas.SetTop(handle, corner.Y - 5)
        handle.Visibility = Visibility.Visible

    def _cell_under_mouse(self, args):
        """Visible (vr, vc) under the mouse, or None."""
        grid = self.MainGrid
        element = grid.InputHitTest(args.GetPosition(grid))
        node = element
        cell = None
        while node is not None and not isinstance(node, DataGridRow):
            if cell is None and isinstance(node, DataGridCell):
                cell = node
            try:
                node = VisualTreeHelper.GetParent(node)
            except Exception:
                return None
        if node is None or cell is None:
            return None
        return node.GetIndex(), cell.Column.DisplayIndex

    def on_fill_down(self, sender, args):
        if self.fill_rect is None or self.busy or self.locked:
            return
        self.close_picker()
        self.fill_drag = {"source": self.fill_rect, "target": self.fill_rect}
        self.FillHandle.CaptureMouse()
        args.Handled = True

    def on_fill_move(self, sender, args):
        drag = self.fill_drag
        if drag is None:
            return
        grid = self.MainGrid
        y = args.GetPosition(grid).Y
        viewer = self.adapter_scroll_viewer()
        if viewer is not None:
            if y > grid.ActualHeight - 12:
                viewer.LineDown()
            elif y < 30:
                viewer.LineUp()
        hit = self._cell_under_mouse(args)
        if hit is None:
            return
        vr, vc = hit
        top, left, bottom, right = drag["source"]
        reach = {"down": vr - bottom, "up": top - vr,
                 "right": vc - right, "left": left - vc}
        direction = max(reach, key=lambda k: reach[k])
        if reach[direction] <= 0:
            target = drag["source"]
        elif direction == "down":
            target = (top, left, vr, right)
        elif direction == "up":
            target = (vr, left, bottom, right)
        elif direction == "right":
            target = (top, left, bottom, vc)
        else:
            target = (top, vc, bottom, right)
        if target != drag["target"]:
            drag["target"] = target
            self.select_rect(target)
            self.place_fill_handle()

    def on_fill_up(self, sender, args):
        drag = self.fill_drag
        if drag is None:
            return
        self.FillHandle.ReleaseMouseCapture()
        self.fill_drag = None
        args.Handled = True
        self.fill_rect = drag["target"]
        if drag["target"] != drag["source"]:
            vis_rows = self.adapter.visible_rows()
            vis_cols = self.adapter.visible_cols()
            self.after_change(self.model.fill_drag(drag["source"],
                                                   drag["target"], vis_rows,
                                                   vis_cols, invert=_ctrl()))
        self.place_fill_handle()

    def adapter_scroll_viewer(self):
        node = self.MainGrid
        stack = [node]
        while stack:
            node = stack.pop()
            if isinstance(node, ScrollViewer):
                return node
            for i in range(VisualTreeHelper.GetChildrenCount(node)):
                stack.append(VisualTreeHelper.GetChild(node, i))
        return None

    def select_rect(self, rect):
        """Select the visible rectangle (used to preview a drag fill)."""
        grid = self.MainGrid
        columns = self._display_columns()
        top, left, bottom, right = rect
        grid.SelectedCells.Clear()
        for vr in range(top, bottom + 1):
            item = grid.Items[vr]
            for vc in range(left, right + 1):
                grid.SelectedCells.Add(DataGridCellInfo(item, columns[vc]))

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

    def on_schedule_activated(self, schedule_id, name):
        """Revit made another editable schedule active: follow it."""
        if self.busy or self.locked:
            return
        if self.model is not None and schedule_id == self.model.schedule_id:
            return
        if not any(sid == schedule_id for sid, _ in self.schedules):
            self.schedules.append((schedule_id, name))
            self.schedules.sort(key=lambda item: item[1].lower())
        if self.model is not None and self.model.pending_count() > 0:
            self.show_banner(
                u"Revit is now showing '{0}'. Switch the editor to it? Your "
                u"{1} would be discarded.".format(
                    name, _plural(self.model.pending_count(), u"unsaved edit")),
                action=(u"Switch", lambda: self.load_schedule(schedule_id)))
            return
        self.load_schedule(schedule_id)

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
