# -*- coding: utf-8 -*-
from flylow_nomorecopy import placement

WORK = (0, 0, 1920, 1040)          # 1080p monitor, taskbar at the bottom
SIZE = (440, 180)


def test_below_right_of_the_pointer():
    assert placement.place((500, 300), SIZE, WORK, 12) == (512, 312)


def test_flips_left_near_the_right_edge():
    x, y = placement.place((1800, 300), SIZE, WORK, 12)
    assert (x, y) == (1800 - 12 - 440, 312)


def test_flips_up_near_the_taskbar():
    x, y = placement.place((500, 1000), SIZE, WORK, 12)
    assert (x, y) == (512, 1000 - 12 - 180)


def test_corner_flips_both_ways():
    assert placement.place((1910, 1030), SIZE, WORK, 12) == (1458, 838)


def test_second_monitor_left_of_primary():
    # Monitors left of or above the primary have negative coordinates.
    work = (-2560, 0, 0, 1400)
    assert placement.place((-100, 50), SIZE, work, 18) == (-558, 68)


def test_clamped_into_the_work_area():
    # Pointer right at the top-left corner: no room above or left.
    assert placement.place((0, 0), SIZE, WORK, 12) == (12, 12)
    # Box taller than the room either side of the pointer.
    x, y = placement.place((500, 520), (440, 900), WORK, 12)
    assert 0 <= y and y + 900 <= 1040


def test_box_bigger_than_the_screen_keeps_top_left_visible():
    assert placement.place((100, 100), (3000, 2000), WORK, 12) == (0, 0)


def test_scaled_offset():
    assert placement.scaled_offset(1.0) == 12
    assert placement.scaled_offset(1.5) == 18
    assert placement.scaled_offset(2.0) == 24
    assert placement.scaled_offset(None) == 12
    assert placement.scaled_offset(0) == 12


def test_centre_on_owner():
    assert placement.centre_on((0, 0, 1920, 1080), (440, 180)) == (740, 450)
    assert placement.centre_on((-1920, 0, 0, 1080), (440, 180)) \
        == (-1180, 450)
