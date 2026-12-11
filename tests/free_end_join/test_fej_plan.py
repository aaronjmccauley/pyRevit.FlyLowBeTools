# -*- coding: utf-8 -*-
from flylow_freeends import plan as P


def E(wall, end, allowed=True, joined=False):
    return P.End(wall, end, allowed, joined)


def test_any_free_end_allowing_means_disallow_those():
    ends = [E(1, 0, True, False), E(1, 1, False, False),
            E(2, 0, True, True), E(2, 1, True, False)]
    action, todo = P.plan(ends)
    assert action == P.DISALLOW
    assert [(e.wall, e.end) for e in todo] == [(1, 0), (2, 1)]


def test_all_free_ends_disallowed_means_allow_them():
    ends = [E(1, 0, False, False), E(1, 1, True, True),
            E(2, 0, False, False), E(2, 1, False, False)]
    action, todo = P.plan(ends)
    assert action == P.ALLOW
    assert [(e.wall, e.end) for e in todo] == [(1, 0), (2, 0), (2, 1)]


def test_joined_ends_are_never_touched():
    ends = [E(1, 0, True, True), E(1, 1, True, True)]
    assert P.plan(ends) == (None, [])


def test_flip_twice_returns_to_start():
    ends = [E(1, 0, True, False), E(1, 1, True, True)]
    action, todo = P.plan(ends)
    assert action == P.DISALLOW
    for e in todo:
        e.allowed = False
    action, todo = P.plan(ends)
    assert action == P.ALLOW and [(e.wall, e.end) for e in todo] == [(1, 0)]


def test_result_text_disallow():
    r = P.Result(P.DISALLOW, [E(1, 0), E(1, 1), E(2, 0)], 2)
    assert P.result_text(r) == \
        u"Disallowed join on 3 free ends of 2 walls."


def test_result_text_allow_singular_and_skips():
    r = P.Result(P.ALLOW, [E(1, 0)], 1, {P.SKIP_GROUP: 2, P.SKIP_OWNED: 1})
    assert P.result_text(r) == (
        u"Allowed join on 1 free end of 1 wall. Skipped 2 walls in groups, "
        u"1 wall someone else is editing.")


def test_result_text_nothing_free():
    r = P.Result(None, [], 3)
    assert u"No free ends" in P.result_text(r)
    assert u"Nothing changed" in P.result_text(r)


def test_result_text_all_skipped():
    r = P.Result(None, [], 0, {P.SKIP_GROUP: 1})
    assert P.result_text(r) == \
        u"No walls to change. Skipped 1 wall in a group."


def test_pick_prompt_says_how_to_finish():
    assert u"Esc" in P.pick_prompt()
    r = P.Result(P.DISALLOW, [E(1, 0)], 1)
    text = P.pick_prompt(r)
    assert text.startswith(u"Free End Join: Disallowed join on 1 free end")
    assert text.endswith(u"press Esc to finish.")


def test_undo_names_use_revit_words():
    assert P.undo_name(P.DISALLOW).endswith(u"Disallow Join")
    assert P.undo_name(P.ALLOW).endswith(u"Allow Join")
