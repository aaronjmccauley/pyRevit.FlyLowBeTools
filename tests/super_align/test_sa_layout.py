# -*- coding: utf-8 -*-
"""Align and distribute maths (flylow_superalign.layout)."""
import pytest

from flylow_superalign import layout as L
from flylow_superalign.layout import Box


def boxes():
    # key, left, right, bottom, top
    return [Box(1, 0, 4, 0, 2), Box(2, 3, 5, 5, 9), Box(3, -2, 1, 10, 11)]


def moved(moves):
    return dict((k, (round(du, 9), round(dv, 9))) for k, du, dv in moves)


def test_box_orders_its_edges():
    b = Box("a", 4, 0, 3, -1)
    assert (b.left, b.right, b.bottom, b.top) == (0, 4, -1, 3)
    assert (b.center, b.middle, b.width, b.height) == (2, 1, 4, 4)


def test_from_points_and_empty():
    b = L.from_points(7, [(1, 2), (-1, 5), (3, 0)])
    assert (b.key, b.left, b.right, b.bottom, b.top) == (7, -1, 3, 0, 5)
    assert L.from_points(7, []) is None


@pytest.mark.parametrize("edge,axis", [
    ("left", "x"), ("center", "x"), ("right", "x"),
    ("top", "y"), ("middle", "y"), ("bottom", "y")])
def test_axis_of(edge, axis):
    assert L.axis_of(edge) == axis


def test_align_left_to_selection():
    assert moved(L.align_moves(boxes(), "left")) == {1: (-2, 0), 2: (-5, 0)}


def test_align_right_to_selection():
    assert moved(L.align_moves(boxes(), "right")) == {1: (1, 0), 3: (4, 0)}


def test_align_top_and_bottom():
    assert moved(L.align_moves(boxes(), "top")) == {1: (0, 9), 2: (0, 2)}
    assert moved(L.align_moves(boxes(), "bottom")) == \
        {2: (0, -5), 3: (0, -10)}


def test_center_uses_the_whole_selection_box():
    # union runs -2..5, so centre 1.5
    assert moved(L.align_moves(boxes(), "center")) == \
        {1: (-0.5, 0), 2: (-2.5, 0), 3: (2, 0)}
    # union runs 0..11, so middle 5.5
    assert moved(L.align_moves(boxes(), "middle")) == \
        {1: (0, 4.5), 2: (0, -1.5), 3: (0, -5)}


def test_key_object_stays_put():
    assert moved(L.align_moves(boxes(), "left", key=2)) == \
        {1: (3, 0), 3: (5, 0)}


def test_missing_key_is_refused():
    with pytest.raises(L.LayoutError):
        L.align_moves(boxes(), "left", key=99)


def test_line_target():
    assert moved(L.align_moves(boxes(), "right", target=10)) == \
        {1: (6, 0), 2: (5, 0), 3: (9, 0)}


def test_already_aligned_moves_nothing():
    assert L.align_moves([Box(1, 0, 1, 0, 1), Box(2, 0, 3, 5, 6)],
                         "left") == []


def test_distribute_equal_gaps_horizontally():
    row = [Box("a", 0, 2, 0, 1), Box("b", 3, 4, 0, 1), Box("c", 10, 12, 0, 1)]
    # span 12, widths 5, so gaps of 3.5: b's left goes to 5.5
    assert moved(L.distribute_moves(row, "x")) == {"b": (2.5, 0)}


def test_distribute_equal_gaps_vertically_top_down():
    col = [Box("a", 0, 1, 10, 12), Box("b", 0, 1, 7, 8), Box("c", 0, 1, 0, 2)]
    # span 12, heights 5, gaps 3.5: b's top goes to 10 - 3.5 = 6.5
    assert moved(L.distribute_moves(col, "y")) == {"b": (0, -1.5)}


def test_distribute_order_is_by_centre_not_selection_order():
    row = [Box("c", 10, 12, 0, 1), Box("a", 0, 2, 0, 1), Box("b", 3, 4, 0, 1)]
    assert moved(L.distribute_moves(row, "x")) == {"b": (2.5, 0)}


def test_equal_gaps_need_three():
    with pytest.raises(L.LayoutError):
        L.distribute_moves([Box(1, 0, 1, 0, 1), Box(2, 5, 6, 0, 1)], "x")


def test_fixed_gap_from_first():
    row = [Box("a", 0, 2, 0, 1), Box("b", 3, 4, 0, 1), Box("c", 10, 12, 0, 1)]
    # a stays 0..2, b already starts at 3, c moves from 10 to 5
    got = moved(L.distribute_moves(row, "x", gap=1))
    assert got == {"c": (-5, 0)}


def test_fixed_gap_from_key_spreads_both_ways():
    row = [Box("a", 0, 2, 0, 1), Box("b", 3, 4, 0, 1), Box("c", 10, 12, 0, 1)]
    got = moved(L.distribute_moves(row, "x", gap=1, key="b"))
    # b stays at 3..4: a ends at 2 (already there), c starts at 5
    assert got == {"c": (-5, 0)}
    got = moved(L.distribute_moves(row, "x", gap=0.5, key="c"))
    # c stays 10..12: b to 8.5..9.5, a to 6..8
    assert got == {"b": (5.5, 0), "a": (6, 0)}


def test_fixed_gap_vertically_from_key():
    col = [Box("a", 0, 1, 10, 12), Box("b", 0, 1, 7, 8), Box("c", 0, 1, 0, 2)]
    got = moved(L.distribute_moves(col, "y", gap=1, key="b"))
    # b stays 7..8: a sits 1 above (9..11), c 1 below (4..6)
    assert got == {"a": (0, -1), "c": (0, 4)}


def test_fixed_gap_needs_two():
    with pytest.raises(L.LayoutError):
        L.distribute_moves([Box(1, 0, 1, 0, 1)], "x", gap=1)


def test_model_gap_scales_paper_only():
    assert L.model_gap(0.25, 96, True) == 24
    assert L.model_gap(0.25, 96, False) == 0.25
    assert L.model_gap(0.25, 0, True) == 0.25     # sheets report no scale
