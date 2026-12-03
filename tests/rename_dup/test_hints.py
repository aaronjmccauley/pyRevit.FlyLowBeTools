# -*- coding: utf-8 -*-
from flylow_rename import hints


def test_every_context_has_a_hint():
    for context in ("items", "preview", "editing", "copies", None):
        assert hints.hint(context)


def test_list_names_every_shortcut():
    text = hints.shortcut_list()
    for key, _ in hints.SHORTCUTS:
        assert key in text
    assert len(text.splitlines()) == len(hints.SHORTCUTS)


def test_copies_box_has_a_hint():
    assert u"Up/Down" in hints.hint("copies")
