import pytest

from schedule_editor import values as V
from schedule_editor.table_model import (
    CONFLICT, INVALID, OK, PENDING, SKIPPED, Cell, Column, Row, TableModel,
    plan_paste,
)

# Columns: 0 Mark (string), 1 Count (integer), 2 Fire rated (yes/no),
#          3 Width (double), 4 Type Comments (string, type), 5 Area (calc)


def make_model(n=4):
    columns = [
        Column(0, u"Mark", field_id=10, param_id=-1, kind=V.KIND_STRING),
        Column(1, u"Count", field_id=11, param_id=-2, kind=V.KIND_INTEGER),
        Column(2, u"Fire rated", field_id=12, param_id=-3, kind=V.KIND_YESNO),
        Column(3, u"Width", field_id=13, param_id=-4, kind=V.KIND_DOUBLE),
        Column(4, u"Type Comments", field_id=14, param_id=-5, is_type=True,
               kind=V.KIND_STRING),
        Column(5, u"Area", field_id=15, kind=V.KIND_NONE,
               lock_reason=u"Calculated field"),
    ]
    rows = []
    for i in range(n):
        rows.append(Row(
            element_id=100 + i, unique_id=u"uid-{0}".format(i),
            type_id=900 if i < 3 else 901,
            cells=[
                Cell(u"D-{0}".format(i), u"D-{0}".format(i), V.KIND_STRING),
                Cell(i, u"{0}".format(i), V.KIND_INTEGER),
                Cell(0, u"No", V.KIND_YESNO),
                Cell(3.0, u"3' - 0\"", V.KIND_DOUBLE),
                Cell(u"T", u"T", V.KIND_STRING),
                Cell(None, u"12 SF", V.KIND_NONE),
            ]))
    return TableModel(columns, rows, u"Doors")


IDENTITY_ROWS = list(range(4))
IDENTITY_COLS = list(range(6))


# ----- plan_paste ------------------------------------------------------------

def test_single_value_fills_every_selected_cell():
    targets, overflow = plan_paste(1, 1, [(0, 0), (2, 1), (3, 3)], 10, 10)
    assert sorted(targets) == [(0, 0, 0, 0), (2, 1, 0, 0), (3, 3, 0, 0)]
    assert overflow == 0


def test_block_tiles_exact_multiple_selection():
    selected = [(r, c) for r in range(4) for c in range(2)]
    targets, _ = plan_paste(2, 1, selected, 10, 10)
    assert len(targets) == 8
    assert (3, 1, 1, 0) in targets


def test_block_pastes_once_when_not_a_multiple_and_counts_overflow():
    targets, overflow = plan_paste(3, 2, [(8, 9)], 10, 10)
    assert targets == [(8, 9, 0, 0), (9, 9, 1, 0)]
    assert overflow == 4


def test_non_rectangular_selection_does_not_tile():
    targets, _ = plan_paste(2, 1, [(0, 0), (3, 0)], 10, 10)
    assert [(t[0], t[1]) for t in targets] == [(0, 0), (1, 0)]


# ----- typing and validation --------------------------------------------------

def test_typing_string_creates_edit_and_typing_back_removes_it():
    m = make_model()
    m.set_text(0, 0, u"X-1")
    assert m.cell_state(0, 0) == u"edited"
    m.set_text(0, 0, u"D-0")
    assert (0, 0) not in m.edits


def test_invalid_integer_is_marked_and_not_saved():
    m = make_model()
    m.set_text(1, 1, u"lots")
    assert m.edits[(1, 1)].state == INVALID
    assert m.save_items() == []
    assert m.pending_count() == 1


def test_yesno_normalises_text():
    m = make_model()
    m.set_text(0, 2, u"y")
    assert m.edits[(0, 2)].raw == 1
    assert m.cell_text(0, 2) == u"Yes"


def test_double_text_waits_for_revit_then_parses():
    m = make_model()
    m.set_text(0, 3, u"3' 6\"")
    assert m.edits[(0, 3)].state == PENDING
    assert m.pending_parses() == [(0, 3, u"3' 6\"")]
    m.apply_parse({(0, 3): (True, 3.5, u"3' - 6\"", u"")})
    assert m.edits[(0, 3)].state == OK
    assert m.edits[(0, 3)].raw == 3.5


def test_parse_equal_to_model_value_drops_edit():
    m = make_model()
    m.set_text(0, 3, u"36\"")
    m.apply_parse({(0, 3): (True, 3.0, u"3' - 0\"", u"")})
    assert (0, 3) not in m.edits


def test_parse_failure_marks_invalid():
    m = make_model()
    m.set_text(0, 3, u"wide")
    m.apply_parse({(0, 3): (False, None, u"wide", u"Not a length.")})
    assert m.edits[(0, 3)].state == INVALID


def test_locked_cells_are_skipped_and_counted():
    m = make_model()
    result = m.set_text(0, 5, u"99")
    assert result.counts["locked"] == 1
    assert not m.edits


# ----- type parameters --------------------------------------------------------

def test_type_edit_applies_to_every_row_of_that_type_only():
    m = make_model()
    result = m.set_text(1, 4, u"New")
    assert set(m.edits) == {(0, 4), (1, 4), (2, 4)}
    assert result.counts["type_rows"] == 2
    items = m.save_items()
    assert len(items) == 1
    assert items[0]["target_id"] == 900
    assert items[0]["rows"] == [0, 1, 2]


def test_type_tooltip_mentions_affected_rows():
    m = make_model()
    assert u"affects 3 row" in m.tooltip(0, 4)


# ----- paste, fill, clear ------------------------------------------------------

def test_paste_block_from_excel_text():
    m = make_model()
    block = [[("text", u"A")], [("text", u"B")]]
    m.paste(block, [(1, 0)], IDENTITY_ROWS, IDENTITY_COLS)
    assert m.cell_text(1, 0) == u"A"
    assert m.cell_text(2, 0) == u"B"


def test_paste_into_filtered_view_uses_visible_rows_only():
    m = make_model()
    vis_rows = [0, 3]  # rows 1 and 2 filtered out
    block = [[("text", u"A")], [("text", u"B")]]
    m.paste(block, [(0, 0)], vis_rows, IDENTITY_COLS)
    assert m.cell_text(0, 0) == u"A"
    assert m.cell_text(3, 0) == u"B"
    assert (1, 0) not in m.edits


def test_paste_counts_locked_cells():
    m = make_model()
    block = [[("text", u"1"), ("text", u"2")]]
    result = m.paste(block, [(0, 4)], IDENTITY_ROWS, IDENTITY_COLS)
    assert result.counts["locked"] == 1


def test_fill_down_copies_raw_value_not_display_text():
    m = make_model()
    m.edits.clear()
    m.rows[0].cells[3] = Cell(3.5104166667, u"3' - 6 1/8\"", V.KIND_DOUBLE)
    selected = [(0, 3), (1, 3), (2, 3)]
    m.fill(selected, IDENTITY_ROWS, IDENTITY_COLS, "down")
    assert m.edits[(2, 3)].raw == 3.5104166667
    assert m.edits[(2, 3)].state == OK


def test_fill_right_from_leftmost_cell():
    m = make_model()
    m.fill([(0, 0), (0, 1)], IDENTITY_ROWS, IDENTITY_COLS, "right")
    # Mark is a string, Count an integer: "D-0" is not a number.
    assert m.edits[(0, 1)].state == INVALID


def test_fill_drag_down_repeats_a_two_row_pattern():
    m = make_model(4)
    m.set_text(0, 0, u"A")
    m.set_text(1, 0, u"B")
    m.fill_drag((0, 0, 1, 0), (0, 0, 3, 0), IDENTITY_ROWS, IDENTITY_COLS)
    assert [m.cell_text(r, 0) for r in range(4)] == [u"A", u"B", u"A", u"B"]


def test_fill_drag_up_and_right():
    m = make_model()
    m.set_text(3, 0, u"Z")
    m.fill_drag((3, 0, 3, 0), (1, 0, 3, 0), IDENTITY_ROWS, IDENTITY_COLS)
    assert m.cell_text(1, 0) == u"Z" and m.cell_text(2, 0) == u"Z"
    assert m.cell_text(0, 0) == u"D-0"
    m.fill_drag((0, 0, 0, 0), (0, 0, 0, 1), IDENTITY_ROWS, IDENTITY_COLS)
    assert m.edits[(0, 1)].state == INVALID  # "D-0" into an integer column


def test_fill_drag_copies_raw_values_and_is_one_undo_step():
    m = make_model()
    m.rows[0].cells[3] = Cell(3.5104166667, u"3' - 6 1/8\"", V.KIND_DOUBLE)
    m.fill_drag((0, 3, 0, 3), (0, 3, 3, 3), IDENTITY_ROWS, IDENTITY_COLS)
    assert m.edits[(3, 3)].raw == 3.5104166667
    m.undo()
    assert not m.edits


def test_fill_drag_skips_locked_cells():
    m = make_model()
    result = m.fill_drag((0, 4, 0, 5), (0, 4, 1, 5), IDENTITY_ROWS,
                         IDENTITY_COLS)
    assert result.counts["locked"] == 1


def test_clear_blanks_strings_only():
    m = make_model()
    result = m.clear([(0, 0), (0, 1), (0, 3)], IDENTITY_ROWS, IDENTITY_COLS)
    assert m.cell_text(0, 0) == u""
    assert result.counts["not_cleared"] == 2


def test_copy_block_returns_texts_and_raw_specs():
    m = make_model()
    texts, specs = m.copy_block([(0, 0), (0, 3)], IDENTITY_ROWS, IDENTITY_COLS)
    assert texts == [[u"D-0", u"", u"", u"3' - 0\""]]
    assert specs[0][3] == ("raw", V.KIND_DOUBLE, 3.0, u"3' - 0\"")


# ----- undo / redo --------------------------------------------------------------

def test_paste_is_one_undo_step():
    m = make_model()
    block = [[("text", u"A")], [("text", u"B")]]
    m.paste(block, [(0, 0)], IDENTITY_ROWS, IDENTITY_COLS)
    m.undo()
    assert not m.edits
    m.redo()
    assert m.cell_text(1, 0) == u"B"


def test_new_edit_clears_redo():
    m = make_model()
    m.set_text(0, 0, u"A")
    m.undo()
    m.set_text(0, 0, u"B")
    assert not m.redo_stack


def test_undo_after_parse_restores_parsed_value_on_redo():
    m = make_model()
    m.set_text(0, 3, u"42\"")
    m.apply_parse({(0, 3): (True, 3.5, u"3' - 6\"", u"")})
    m.undo()
    m.redo()
    assert m.edits[(0, 3)].state == OK


# ----- save results, conflicts, refresh -------------------------------------------

def test_save_results_update_model_and_keep_skipped():
    m = make_model()
    m.set_text(0, 0, u"A")
    m.set_text(1, 0, u"B")
    keys = dict((i["rows"][0], i["key"]) for i in m.save_items())
    m.apply_save_results({
        keys[0]: {"status": "saved", "raw": u"A", "text": u"A"},
        keys[1]: {"status": "skipped", "reason": u"Owned by Sam"},
    }, present_ids={100, 101, 102})
    assert m.cell(0, 0).text == u"A" and (0, 0) not in m.edits
    assert m.edits[(1, 0)].state == SKIPPED
    assert m.rows[3].left
    assert not m.undo_stack


def test_conflict_mark():
    m = make_model()
    m.set_text(0, 0, u"A")
    key = m.save_items()[0]["key"]
    m.mark_conflicts({key: u"Z"})
    assert m.edits[(0, 0)].state == CONFLICT
    assert u"'Z'" in m.edits[(0, 0)].message


def test_refresh_carries_unchanged_and_flags_changed():
    old = make_model()
    old.set_text(0, 0, u"A")   # model unchanged -> kept
    old.set_text(1, 0, u"B")   # model changes -> conflict
    new = make_model()
    new.rows[1].cells[0] = Cell(u"Q", u"Q", V.KIND_STRING)
    kept, conflicts, dropped = new.carry_edits_from(old)
    assert (kept, conflicts, dropped) == (1, 1, 0)
    assert new.edits[(0, 0)].state == OK
    assert new.edits[(1, 0)].state == CONFLICT
    # Writer must still see the original base value to detect the conflict.
    assert new.edits[(1, 0)].base_raw == u"D-1"


def test_refresh_drops_edits_for_rows_that_disappeared():
    old = make_model(4)
    old.set_text(3, 0, u"A")
    new = make_model(3)
    assert new.carry_edits_from(old) == (0, 0, 1)


@pytest.mark.parametrize("state", [OK, PENDING, CONFLICT, SKIPPED])
def test_saveable_states(state):
    m = make_model()
    m.set_text(0, 0, u"A")
    m.edits[(0, 0)].state = state
    assert len(m.save_items()) == 1


# ----- fill series (Excel rules) -------------------------------------------------

def _col(m, c, rows):
    return [m.cell_text(r, c) for r in rows]


def test_series_text_number_counts_up_from_one_cell():
    m = make_model()  # Mark column holds D-0 .. D-3
    m.fill_drag((0, 0, 0, 0), (0, 0, 3, 0), IDENTITY_ROWS, IDENTITY_COLS)
    assert _col(m, 0, range(4)) == [u"D-0", u"D-1", u"D-2", u"D-3"]
    m.set_text(0, 0, u"D-101")
    m.fill_drag((0, 0, 0, 0), (0, 0, 3, 0), IDENTITY_ROWS, IDENTITY_COLS)
    assert _col(m, 0, range(4)) == [u"D-101", u"D-102", u"D-103", u"D-104"]


def test_series_keeps_leading_zeros_and_counts_down_when_filling_up():
    m = make_model()
    m.set_text(3, 0, u"A-007")
    m.fill_drag((3, 0, 3, 0), (0, 0, 3, 0), IDENTITY_ROWS, IDENTITY_COLS)
    assert _col(m, 0, range(4)) == [u"A-004", u"A-005", u"A-006", u"A-007"]


def test_series_two_integers_continue_their_step():
    m = make_model()  # Count column holds 0, 1, 2, 3
    m.set_text(0, 1, u"10")
    m.set_text(1, 1, u"15")
    m.fill_drag((0, 1, 1, 1), (0, 1, 3, 1), IDENTITY_ROWS, IDENTITY_COLS)
    assert _col(m, 1, range(4)) == [u"10", u"15", u"20", u"25"]
    assert m.edits[(3, 1)].raw == 25


def test_series_single_number_copies_unless_ctrl():
    m = make_model()
    m.set_text(0, 1, u"5")
    m.fill_drag((0, 1, 0, 1), (0, 1, 2, 1), IDENTITY_ROWS, IDENTITY_COLS)
    assert _col(m, 1, range(3)) == [u"5", u"5", u"5"]
    m.fill_drag((0, 1, 0, 1), (0, 1, 2, 1), IDENTITY_ROWS, IDENTITY_COLS,
                invert=True)
    assert _col(m, 1, range(3)) == [u"5", u"6", u"7"]


def test_series_ctrl_copies_text_numbers():
    m = make_model()
    m.fill_drag((0, 0, 0, 0), (0, 0, 2, 0), IDENTITY_ROWS, IDENTITY_COLS,
                invert=True)
    assert _col(m, 0, range(3)) == [u"D-0", u"D-0", u"D-0"]


def test_series_uneven_steps_and_plain_text_repeat():
    m = make_model()
    m.set_text(0, 1, u"1")
    m.set_text(1, 1, u"2")
    m.set_text(2, 1, u"4")
    m.fill_drag((0, 1, 2, 1), (0, 1, 3, 1), IDENTITY_ROWS, IDENTITY_COLS)
    assert m.cell_text(3, 1) == u"1"
    m.fill_drag((0, 4, 0, 4), (0, 4, 3, 4), IDENTITY_ROWS, IDENTITY_COLS)
    assert not any(k[1] == 4 for k in m.edits)  # "T" copied = unchanged


def test_series_horizontal_lines_are_independent():
    m = make_model()
    # Fill Mark right into Count: one line per row, single text cell.
    result = m.fill_drag((0, 0, 1, 0), (0, 0, 1, 1), IDENTITY_ROWS,
                         IDENTITY_COLS)
    assert m.cell_text(0, 1) == u"D-1" and m.edits[(0, 1)].state == INVALID
    assert result.counts["changed"] == 2


def test_series_lengths_copy():
    m = make_model()
    m.set_text(0, 3, u"x")  # pending double edits are copied as text
    m.edits.clear()
    m.fill_drag((0, 3, 0, 3), (0, 3, 2, 3), IDENTITY_ROWS, IDENTITY_COLS)
    assert not m.edits  # same value copied: no change
