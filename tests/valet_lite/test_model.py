# -*- coding: utf-8 -*-
"""This-model mode: "/" prefix, type labels, Esc, keyboard hints."""
from valet_model import (
    SHORTCUTS, esc_action, family_summary, hint, is_model_path, model_path,
    placed_text, shortcut_list, take_mode_prefix, type_label, unique_id_of,
)


def test_slash_first_switches_and_is_removed():
    assert take_mode_prefix(u"/door") == (True, u"door")
    assert take_mode_prefix(u"/") == (True, u"")
    assert take_mode_prefix(u"  /base 24") == (True, u"base 24")


def test_slash_elsewhere_is_plain_search_text():
    assert take_mode_prefix(u"door/frame") == (False, u"door/frame")
    assert take_mode_prefix(u"") == (False, u"")
    assert take_mode_prefix(None) == (False, u"")


def test_model_paths_round_trip():
    p = model_path(u"abc-123")
    assert is_model_path(p) and unique_id_of(p) == u"abc-123"
    assert not is_model_path(u"O:\\Families\\Door.rfa")
    assert unique_id_of(u"O:\\Families\\Door.rfa") is None


def test_type_labels():
    assert type_label(u'24" Base') == u'24" Base'
    assert type_label(u"36x84", 0) == u"36x84   (not placed)"
    assert type_label(u"36x84", 1) == u"36x84   (1 placed)"
    assert type_label(u"36x84", 1200) == u"36x84   (1,200 placed)"


def test_family_summary():
    assert family_summary({u"A": 2, u"B": 0}) == u"2 types, 2 placed"
    assert family_summary({u"A": 0}) == u"1 type, not placed"
    assert placed_text(None) == u"not placed"


def test_esc_clears_then_leaves():
    assert esc_action(True, True) == "clear"
    assert esc_action(False, True) == "leave"
    assert esc_action(False, False) is None


def test_hints_and_shortcut_list():
    for context in ("library", "model", "model_search", None):
        assert hint(context)
    assert "/" in hint("library")
    text = shortcut_list()
    assert len(text.splitlines()) == len(SHORTCUTS)
    for key, _ in SHORTCUTS:
        assert key in text
