# -*- coding: utf-8 -*-
import pytest

from flylow_rename.sheetnum import next_free


def taken(*numbers):
    return set(n.lower() for n in numbers)


def test_free_number_is_kept():
    assert next_free(u"A101", taken(u"A102")) == u"A101"


@pytest.mark.parametrize("mode,first,second", [
    ("letter", u"A101a", u"A101b"),
    ("point", u"A101.1", u"A101.2"),
    ("next", u"A102", u"A103"),
])
def test_modes(mode, first, second):
    used = taken(u"A101")
    assert next_free(u"A101", used, mode) == first
    used.add(first.lower())
    assert next_free(u"A101", used, mode) == second


def test_letter_continues_from_existing_letter():
    assert next_free(u"A101a", taken(u"A101a"), "letter") == u"A101b"


def test_letter_runs_past_z():
    used = taken(u"A1", *[u"A1" + c for c in u"abcdefghijklmnopqrstuvwxyz"])
    assert next_free(u"A1", used, "letter") == u"A1aa"


def test_point_continues_from_existing_point():
    assert next_free(u"A101.3", taken(u"A101.3"), "point") == u"A101.4"


def test_next_keeps_zero_padding():
    assert next_free(u"A099", taken(u"A099"), "next") == u"A100"
    assert next_free(u"A-001", taken(u"A-001"), "next") == u"A-002"


def test_next_increments_last_digits_and_keeps_tail():
    assert next_free(u"A101-X", taken(u"A101-X"), "next") == u"A102-X"


def test_next_without_digits_appends_one():
    assert next_free(u"COVER", taken(u"COVER"), "next") == u"COVER1"


def test_case_insensitive():
    assert next_free(u"a101", taken(u"A101"), "letter") == u"a101a"


def test_unknown_mode_falls_back_to_letter():
    assert next_free(u"A1", taken(u"A1"), "bogus") == u"A1a"
