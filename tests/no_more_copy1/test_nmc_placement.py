# -*- coding: utf-8 -*-
from flylow_nomorecopy import placement

WORK = (0, 0, 1920, 1040)          # 1080p monitor, taskbar at the bottom
SIZE = (440, 180)
PB = u"Project Browser"


def test_title_matches():
    assert placement.title_matches(u"Project Browser", PB)
    assert placement.title_matches(u"Project Browser - Tower.rvt", PB)
    assert placement.title_matches(u"  project   browser ", PB)
    assert not placement.title_matches(u"Project Browser Organization", PB)
    assert not placement.title_matches(u"Properties", PB)
    assert not placement.title_matches(u"", PB)
    assert not placement.title_matches(u"Project Browser", u"")
    assert not placement.title_matches(None, PB)


def test_title_from_revit_with_model_name():
    # If Revit's own title already carries the model name, it must match
    # exactly.
    title = u"Project Browser - Tower.rvt"
    assert placement.title_matches(u"Project Browser - Tower.rvt", title)
    assert not placement.title_matches(u"Project Browser", title)


def test_pick_pane_largest_visible_match():
    windows = [
        (u"Properties", (0, 0, 400, 900), True),
        (u"Project Browser", (2000, 100, 2300, 1000), True),  # outer frame
        (u"Project Browser", (2005, 130, 2295, 995), True),   # inner
        (u"Project Browser - A.rvt", (0, 0, 3000, 3000), False),  # hidden
    ]
    assert placement.pick_pane(windows, PB) == (2000, 100, 2300, 1000)


def test_pick_pane_ignores_slivers_and_missing_rects():
    windows = [(PB, (0, 0, 300, 10), True), (PB, None, True)]
    assert placement.pick_pane(windows, PB) is None


def test_pick_pane_none_found():
    assert placement.pick_pane([], PB) is None
    assert placement.pick_pane([(u"Revit", (0, 0, 10, 10), True)], PB) \
        is None


def test_centre_on_owner():
    assert placement.centre_on((0, 0, 1920, 1080), SIZE) == (740, 450)
    assert placement.centre_on((-1920, 0, 0, 1080), SIZE) == (-1180, 450)


def test_centre_point():
    assert placement.centre_point((2000, 100, 2300, 1000)) == (2150, 550)


def test_place_centres_on_the_pane():
    pane = (1920, 0, 2520, 1040)      # docked on the right-hand monitor
    work = (1920, 0, 3840, 1040)
    assert placement.place(pane, SIZE, work) == (2000, 430)


def test_narrow_pane_at_screen_edge_stays_on_screen():
    # Pane 300 px wide against the left edge: the 440 px box would hang
    # off the left, so it's pushed back on.
    pane = (1920, 0, 2220, 1040)
    work = (1920, 0, 3840, 1040)
    assert placement.place(pane, SIZE, work) == (1920, 430)


def test_monitor_left_of_primary():
    pane = (-2560, 0, -2160, 1400)
    work = (-2560, 0, 0, 1400)
    assert placement.place(pane, SIZE, work) == (-2560, 610)


def test_place_without_work_area_just_centres():
    assert placement.place((0, 0, 1000, 1000), SIZE, None) == (280, 410)


def test_box_bigger_than_the_screen_keeps_top_left_visible():
    assert placement.fit((-500, -500), (3000, 2000), WORK) == (0, 0)
