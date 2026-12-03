# -*- coding: utf-8 -*-
"""TableModel <-> WPF DataGrid. IronPython only.

The grid binds to a .NET DataTable: column "_r" holds the model's display
row index (one element, or a group when not itemized), "_n" the group size
shown in the row header, "c{i}" the display text of model column i and
"s{i}" its cell state, which per-column cell styles turn into tints (and a
strikethrough for rows marked for deletion). A DataTable is used (rather than
the spike's faster list rows) because it raises change notifications and
supports in-place editing, sorting and filtering without extra plumbing.
This is the only module a future web grid would replace.
"""
import clr
from System import Int32, Object, String, Array
from System.Data import DataTable
from System.Windows import FrameworkElement, Setter, Style, Thickness, Trigger
from System.Windows import (
    DataTrigger, DynamicResourceExtension, EventSetter, FontStyles,
    TextDecorations, Visibility,
)
from System.Windows.Controls import (
    Control, DataGridCell, DataGridLength, DataGridTextColumn, TextBlock,
    ToolTipEventHandler,
)
from System.Windows.Data import Binding, BindingMode, UpdateSourceTrigger

from schedule_master import config


def _col_name(c):
    return "c{0}".format(c)


def _state_name(c):
    return "s{0}".format(c)


def _escape_like(text):
    """Escape text for a DataView LIKE pattern."""
    text = text.replace(u"'", u"''")
    return u"".join(u"[" + ch + u"]" if ch in u"[]*%" else ch for ch in text)


class GridAdapter(object):
    """Owns the DataTable behind the grid and keeps it in step with a model."""

    def __init__(self, grid, tooltip_handler):
        self.grid = grid
        self.tooltip_handler = tooltip_handler
        self.model = None
        self.table = None
        self.datarows = []

    # ----- build -------------------------------------------------------------

    def _cell_style(self, c, locked_column):
        base = self.grid.FindResource("BaseCell")
        style = Style(clr.GetClrType(DataGridCell), base)
        for state, brush_key in config.STATE_BRUSHES.items():
            trigger = DataTrigger()
            trigger.Binding = Binding(_state_name(c))
            trigger.Value = state
            trigger.Setters.Add(Setter(Control.BackgroundProperty,
                                       DynamicResourceExtension(brush_key)))
            # "left" (not in the schedule) stays editable, so it keeps the
            # normal text colour; only the tint marks it.
            if state in ("locked", "deleted"):
                trigger.Setters.Add(Setter(Control.ForegroundProperty,
                                           DynamicResourceExtension("FgLocked")))
            if state == "invalid":
                trigger.Setters.Add(Setter(
                    Control.BorderBrushProperty,
                    DynamicResourceExtension("InvalidBorder")))
            style.Triggers.Add(trigger)
        if locked_column:
            style.Setters.Add(Setter(Control.ForegroundProperty,
                                     DynamicResourceExtension("FgLocked")))
        # Selection wins over state tints so the user can see what's selected.
        selected = Trigger()
        selected.Property = DataGridCell.IsSelectedProperty
        selected.Value = True
        selected.Setters.Add(Setter(Control.BackgroundProperty,
                                    DynamicResourceExtension("Selection")))
        style.Triggers.Add(selected)
        # Tooltips are computed on demand from the model.
        style.Setters.Add(Setter(FrameworkElement.ToolTipProperty, u" "))
        style.Setters.Add(EventSetter(FrameworkElement.ToolTipOpeningEvent,
                                      ToolTipEventHandler(self.tooltip_handler)))
        return style

    def _text_style(self, c):
        """Strike through the text of rows marked for deletion."""
        style = Style(clr.GetClrType(TextBlock))
        trigger = DataTrigger()
        trigger.Binding = Binding(_state_name(c))
        trigger.Value = u"deleted"
        trigger.Setters.Add(Setter(TextBlock.TextDecorationsProperty,
                                   TextDecorations.Strikethrough))
        style.Triggers.Add(trigger)
        return style

    def build(self, model):
        """Create the DataTable and grid columns for a model."""
        self.model = model
        table = DataTable()
        table.Columns.Add("_r", clr.GetClrType(Int32))
        table.Columns.Add("_n", clr.GetClrType(String))
        for c in range(len(model.columns)):
            table.Columns.Add(_col_name(c), clr.GetClrType(String))
        for c in range(len(model.columns)):
            table.Columns.Add(_state_name(c), clr.GetClrType(String))

        n = len(model.columns)
        self.datarows = []
        table.BeginLoadData()
        grouped = False
        for g in range(model.display_count()):
            size = len(model.members(g))
            grouped = grouped or size > 1
            values = [g, u"{0}".format(size) if size > 1 else u""]
            values.extend(model.cell_text(g, c) for c in range(n))
            values.extend(model.cell_state(g, c) for c in range(n))
            row = table.NewRow()
            row.ItemArray = Array[Object](values)
            table.Rows.Add(row)
            self.datarows.append(row)
        table.EndLoadData()
        table.AcceptChanges()

        grid = self.grid
        grid.ItemsSource = None
        grid.Columns.Clear()
        for c, column in enumerate(model.columns):
            grid_column = DataGridTextColumn()
            grid_column.Header = self._header(column)
            grid_column.Visibility = (Visibility.Visible if column.shown
                                      else Visibility.Collapsed)
            binding = Binding(_col_name(c))
            binding.Mode = BindingMode.TwoWay
            binding.UpdateSourceTrigger = UpdateSourceTrigger.LostFocus
            grid_column.Binding = binding
            grid_column.SortMemberPath = _col_name(c)
            longest = max([len(column.heading)] + [
                len(model.cell(r, c).text) for r in range(min(200, len(model.rows)))])
            width = longest * config.COLUMN_CHAR_WIDTH + 18
            grid_column.Width = DataGridLength(max(config.COLUMN_MIN_WIDTH,
                                                   min(config.COLUMN_MAX_WIDTH,
                                                       width)))
            grid_column.IsReadOnly = bool(column.lock_reason)
            grid_column.CellStyle = self._cell_style(c, bool(column.lock_reason))
            grid_column.ElementStyle = self._text_style(c)
            grid.Columns.Add(grid_column)
        # The row header shows how many elements a grouped row holds.
        grid.RowHeaderWidth = 34 if grouped else 18
        self.table = table
        grid.ItemsSource = table.DefaultView

    @staticmethod
    def _header(column):
        """Column header. Columns that aren't in the Revit schedule are in
        italics, with a tooltip saying so."""
        block = TextBlock()
        block.Text = column.heading
        tip = None
        if column.virtual:
            tip = column.lock_reason
            block.FontStyle = FontStyles.Italic
        elif column.extra:
            tip = (u"Added in Schedule Master only. It is never added to "
                   u"the Revit schedule.")
            block.FontStyle = FontStyles.Italic
        elif column.hidden_field:
            tip = u"A hidden field of the Revit schedule."
            block.FontStyle = FontStyles.Italic
        if tip:
            block.ToolTip = tip
        return block

    def set_column_shown(self, c, shown):
        """Show or hide model column c (parameter pane tick)."""
        self.model.columns[c].shown = bool(shown)
        for grid_column in self.grid.Columns:
            if self.column_index(grid_column) == c:
                grid_column.Visibility = (Visibility.Visible if shown
                                          else Visibility.Collapsed)

    # ----- sync --------------------------------------------------------------

    def refresh_keys(self, keys):
        """Write model text and state for element keys (r, c) into the
        table, through the display rows that show them."""
        self._refresh_display(self.model.display_keys(keys))

    def _refresh_display(self, keys):
        model = self.model
        for g, c in keys:
            row = self.datarows[g]
            text = model.cell_text(g, c)
            state = model.cell_state(g, c)
            if row[_col_name(c)] != text:
                row[_col_name(c)] = text
            if row[_state_name(c)] != state:
                row[_state_name(c)] = state

    def refresh_all(self):
        n = len(self.model.columns)
        self._refresh_display([(g, c) for g in range(self.model.display_count())
                               for c in range(n)])

    # ----- coordinates -------------------------------------------------------

    @staticmethod
    def column_index(grid_column):
        """Model column index of a grid column."""
        return int(grid_column.SortMemberPath[1:])

    @staticmethod
    def row_index(item):
        """Display row index of a grid item (DataRowView)."""
        return int(item["_r"])

    def visible_rows(self):
        return [int(item["_r"]) for item in self.grid.Items]

    def visible_cols(self):
        columns = sorted(self.grid.Columns, key=lambda col: col.DisplayIndex)
        return [self.column_index(col) for col in columns
                if col.Visibility.ToString() == "Visible"]

    def selection(self):
        """(selected visible cells, vis_rows, vis_cols)."""
        vis_rows = self.visible_rows()
        vis_cols = self.visible_cols()
        row_pos = dict((r, vr) for vr, r in enumerate(vis_rows))
        col_pos = dict((c, vc) for vc, c in enumerate(vis_cols))
        selected = []
        for info in self.grid.SelectedCells:
            if info.Column is None or info.Item is None:
                continue
            try:
                r = self.row_index(info.Item)
            except Exception:
                continue
            c = self.column_index(info.Column)
            if r in row_pos and c in col_pos:
                selected.append((row_pos[r], col_pos[c]))
        if not selected:
            current = self.grid.CurrentCell
            if current.Column is not None and current.Item is not None:
                try:
                    r = self.row_index(current.Item)
                    c = self.column_index(current.Column)
                    if r in row_pos and c in col_pos:
                        selected.append((row_pos[r], col_pos[c]))
                except Exception:
                    pass
        return selected, vis_rows, vis_cols

    # ----- filter ------------------------------------------------------------

    def apply_filter(self, text):
        """Show only rows where any column contains `text`."""
        if self.table is None:
            return
        text = (text or u"").strip()
        if not text:
            self.table.DefaultView.RowFilter = u""
            return
        pattern = _escape_like(text)
        clauses = [u"[{0}] LIKE '%{1}%'".format(_col_name(c), pattern)
                   for c in range(len(self.model.columns))]
        self.table.DefaultView.RowFilter = u" OR ".join(clauses)
