"""Itemize off (grouped rows) and row deletion in the table model."""
from schedule_master import values as V
from schedule_master.table_model import (
    INVALID, VARIES, Cell, Column, Row, TableModel, full_rows,
)

# Columns: 0 Mark (string), 1 Level text (string, the sort field),
#          2 Count (Revit count field), 3 Width (integer), 4 Type Comments
#          (string, type parameter)


def make_model(in_group=()):
    columns = [
        Column(0, u"Mark", field_id=10, param_id=-1, kind=V.KIND_STRING),
        Column(1, u"Level", field_id=11, param_id=-2, kind=V.KIND_STRING),
        Column(2, u"Count", field_id=12, kind=V.KIND_NONE,
               lock_reason=u"Calculated field", is_count=True),
        Column(3, u"Width", field_id=13, param_id=-4, kind=V.KIND_INTEGER),
        Column(4, u"Type Comments", field_id=14, param_id=-5, is_type=True,
               kind=V.KIND_STRING),
    ]
    levels = [u"L1", u"L1", u"L2", u"L1", u"L2"]
    widths = [30, 30, 36, 32, 36]
    rows = []
    for i in range(5):
        rows.append(Row(
            element_id=100 + i, unique_id=u"uid-{0}".format(i),
            type_id=900, in_group=i in in_group, group_key=(levels[i],),
            cells=[
                Cell(u"D-{0}".format(i), u"D-{0}".format(i), V.KIND_STRING),
                Cell(levels[i], levels[i], V.KIND_STRING),
                Cell(None, u"(calculated)", V.KIND_NONE),
                Cell(widths[i], u"{0}".format(widths[i]), V.KIND_INTEGER),
                Cell(u"T", u"T", V.KIND_STRING),
            ]))
    return TableModel(columns, rows, u"Doors")


def grouped():
    model = make_model()
    model.set_itemized(False)
    return model


# ----- grouping --------------------------------------------------------------

def test_itemized_by_default_one_row_per_element():
    model = make_model()
    assert model.display_count() == 5
    assert model.members(3) == [3]
    assert model.cell_text(2, 2) == u"1"   # Count column


def test_grouping_follows_the_sort_key_in_first_seen_order():
    model = grouped()
    assert model.display_count() == 2
    assert model.members(0) == [0, 1, 3]
    assert model.members(1) == [2, 4]
    assert model.group_of(3) == 0


def test_no_sort_fields_means_one_row():
    model = make_model()
    for row in model.rows:
        row.group_key = ()
    model.set_itemized(False)
    assert model.display_count() == 1


def test_count_column_shows_group_size():
    model = grouped()
    assert model.cell_text(0, 2) == u"3"
    assert model.cell_text(1, 2) == u"2"


def test_shared_value_shows_and_differing_value_varies():
    model = grouped()
    assert model.cell_text(1, 3) == u"36"
    assert model.cell_text(0, 3) == VARIES
    assert model.cell_text(0, 0) == VARIES
    assert u"differ" in model.tooltip(0, 3)


def test_typing_into_a_group_edits_every_element():
    model = grouped()
    model.set_text(0, 3, u"40")
    assert sorted(k for k in model.edits) == [(0, 3), (1, 3), (3, 3)]
    assert model.cell_text(0, 3) == u"40"
    assert model.cell_state(0, 3) == u"edited"
    assert len(model.save_items()) == 3


def test_committing_the_varies_placeholder_changes_nothing():
    model = grouped()
    result = model.set_text(0, 3, VARIES)
    assert not model.edits and not result.keys


def test_edits_survive_toggling_itemize():
    model = grouped()
    model.set_text(0, 3, u"40")
    model.set_itemized(True)
    assert model.cell_text(3, 3) == u"40"
    assert model.cell_text(2, 3) == u"36"


def test_partly_edited_group_shows_edited_and_varies():
    model = make_model()
    model.set_text(1, 3, u"99")
    model.set_itemized(False)
    assert model.cell_state(0, 3) == u"edited"
    assert model.cell_text(0, 3) == VARIES


def test_copying_a_varying_cell_pastes_nothing():
    model = grouped()
    texts, specs = model.copy_block([(0, 3)], [0, 1], list(range(5)))
    assert texts == [[u""]] and specs == [[None]]
    result = model.paste(specs, [(1, 3)], [0, 1], list(range(5)))
    assert not model.edits
    assert result.counts["varies"] == 1


def test_fill_down_from_a_varying_cell_is_skipped():
    model = grouped()
    result = model.fill([(0, 3), (1, 3)], [0, 1], list(range(5)), "down")
    assert not model.edits
    assert result.counts["varies"] == 1


def test_fill_drag_from_a_varying_cell_is_skipped():
    model = grouped()
    result = model.fill_drag((0, 3, 0, 3), (0, 3, 1, 3), [0, 1],
                             list(range(5)))
    assert not model.edits
    assert result.counts["varies"] == 1


def test_fill_down_from_a_shared_value_writes_the_group_below():
    model = make_model()
    for r in (0, 1, 3):
        model.rows[r].cells[3] = Cell(36, u"36", V.KIND_INTEGER)
    model.rows[2].cells[3] = Cell(50, u"50", V.KIND_INTEGER)
    model.set_itemized(False)
    model.fill([(0, 3), (1, 3)], [0, 1], list(range(5)), "down")
    assert model.cell_text(1, 3) == u"36"
    assert sorted(model.edits) == [(2, 3)]   # element 4 already holds 36


def test_invalid_value_in_a_group_counts_once_per_element():
    model = grouped()
    model.set_text(1, 3, u"abc")
    assert all(model.edits[(r, 3)].state == INVALID for r in (2, 4))
    assert model.cell_state(1, 3) == u"invalid"
    assert model.invalid_count() == 2


def test_group_with_some_locked_elements_edits_the_rest():
    model = make_model()
    model.rows[1].cells[3].lock = u"Read-only parameter."
    model.set_itemized(False)
    assert model.lock_reason(0, 3) is None
    result = model.set_text(0, 3, u"40")
    assert sorted(model.edits) == [(0, 3), (3, 3)]
    assert result.counts["locked"] == 1
    assert u"1 of 3 locked" in model.tooltip(0, 3)


def test_group_with_every_element_locked_is_locked():
    model = make_model()
    for r in (2, 4):
        model.rows[r].cells[3].lock = u"Read-only parameter."
    model.set_itemized(False)
    assert model.lock_reason(1, 3) == u"Read-only parameter."
    assert model.cell_state(1, 3) == u"locked"


def test_display_keys_map_element_keys_to_groups():
    model = grouped()
    assert model.display_keys([(3, 1), (4, 0)]) == {(0, 1), (1, 0)}


# ----- full_rows -------------------------------------------------------------

def test_full_rows_needs_every_column_of_each_row():
    assert full_rows([(0, 0), (0, 1), (2, 0), (2, 1)], 2) == [0, 2]
    assert full_rows([(0, 0), (0, 1), (2, 0)], 2) == []
    assert full_rows([], 2) == []


# ----- deletion --------------------------------------------------------------

def test_delete_marks_rows_and_counts_as_pending():
    model = make_model()
    result = model.toggle_delete([1, 3])
    assert model.deleted == {1, 3}
    assert result.counts["deleted"] == 2
    assert model.cell_state(1, 0) == u"deleted"
    assert model.pending_count() == 2
    assert [d["element_id"] for d in model.delete_items()] == [101, 103]
    assert model.delete_items()[0]["label"] == u"D-1"


def test_deleted_rows_are_locked_and_skip_saving():
    model = make_model()
    model.set_text(1, 0, u"X")
    model.toggle_delete([1])
    assert model.lock_reason(1, 0)
    assert model.save_items() == []
    result = model.set_text(1, 0, u"Y")
    assert result.counts["locked"] == 1


def test_delete_again_restores():
    model = make_model()
    model.toggle_delete([1, 3])
    result = model.toggle_delete([1, 3])
    assert not model.deleted
    assert result.counts["restored"] == 2


def test_mixed_selection_marks_the_unmarked_rows():
    model = make_model()
    model.toggle_delete([1])
    model.toggle_delete([1, 2])
    assert model.deleted == {1, 2}


def test_undo_and_redo_deletion():
    model = make_model()
    model.set_text(0, 0, u"X")
    model.toggle_delete([2])
    model.undo()
    assert not model.deleted
    assert (0, 0) in model.edits
    model.redo()
    assert model.deleted == {2}


def test_model_group_members_cant_be_marked():
    model = make_model(in_group=(2,))
    result = model.toggle_delete([1, 2])
    assert model.deleted == {1}
    assert result.counts["in_group"] == 1
    assert u"model groups" in result.summary()


def test_deleting_a_grouped_row_marks_every_element():
    model = grouped()
    model.toggle_delete([0])
    assert model.deleted == {0, 1, 3}
    assert model.cell_state(0, 0) == u"deleted"


def test_partly_deleted_group_is_not_shown_struck_through():
    model = make_model()
    model.toggle_delete([1])
    model.set_itemized(False)
    assert model.cell_state(0, 0) != u"deleted"
    assert u"1 of 3 marked for deletion" in model.tooltip(0, 0)


def test_type_edit_skips_rows_marked_for_deletion():
    model = make_model()
    model.toggle_delete([4])
    model.set_text(0, 4, u"New")
    assert (4, 4) not in model.edits
    assert len(model.save_items()) == 1


def test_save_results_mark_deleted_rows_gone_and_keep_skipped_marks():
    model = make_model()
    model.toggle_delete([1, 2])
    model.set_text(0, 0, u"X")
    results = {
        u"100:0": {"status": "saved", "raw": u"X", "text": u"X"},
        u"del:101": {"status": "deleted", "reason": u""},
        u"del:102": {"status": "skipped", "reason": u"Owned by Sam."},
    }
    model.apply_save_results(results, present_ids={100, 102, 103, 104})
    assert model.rows[1].gone and model.rows[1].left
    assert model.deleted == {2}
    assert u"Owned by Sam." in model.tooltip(2, 0)
    assert model.lock_reason(1, 0)
    assert model.pending_count() == 1


def test_refresh_carries_marks_and_edits_on_marked_rows():
    old = make_model()
    old.set_text(1, 0, u"X")
    old.toggle_delete([1])
    fresh = make_model()
    kept, conflicts, dropped = fresh.carry_edits_from(old)
    assert fresh.deleted == {1}
    assert (1, 0) in fresh.edits
    assert (kept, conflicts, dropped) == (2, 0, 0)
    fresh.toggle_delete([1])
    assert len(fresh.save_items()) == 1
