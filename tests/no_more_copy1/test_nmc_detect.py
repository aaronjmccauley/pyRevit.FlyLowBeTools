# -*- coding: utf-8 -*-
from flylow_nomorecopy import detect

C = detect.COMMITTED


def test_only_normal_commits_count():
    for operation in ("TransactionUndone", "TransactionRedone",
                      "TransactionRolledBack", "TransactionGroupRolledBack",
                      "OtherOperation"):
        assert not detect.is_duplicate_change(operation, [u"Duplicate View"],
                                              True)


def test_armed_commit_counts_in_any_language():
    assert detect.is_duplicate_change(C, [u"Dupliquer la vue"], True)
    assert detect.is_duplicate_change(C, [], True)


def test_fallback_matches_duplicate_in_the_name():
    assert detect.is_duplicate_change(C, [u"Duplicate View"], False)
    assert detect.is_duplicate_change(C, [u"Duplicate Sheet"], False)
    assert detect.is_duplicate_change(C, [u"duplicate with detailing"], False)
    assert not detect.is_duplicate_change(C, [u"Move"], False)
    assert not detect.is_duplicate_change(C, [], False)


def test_our_own_tools_never_count():
    # Rename&Dup names transactions after the new name.
    assert not detect.is_duplicate_change(
        C, [u"Rename&Dup: Duplicate test"], True)
    assert not detect.is_duplicate_change(C, [u"NoMoreCopy1: rename"], True)


def test_one_view():
    target = detect.pick_target([{"id": 5, "kind": "view"},
                                 {"id": 6, "kind": None}])
    assert target == {"kind": "view", "id": 5}


def test_legend_and_schedule_are_targets():
    assert detect.pick_target([{"id": 1, "kind": "legend"}])["kind"] \
        == "legend"
    assert detect.pick_target([{"id": 1, "kind": "schedule"}])["kind"] \
        == "schedule"


def test_several_views_is_rename_dups_job():
    assert detect.pick_target([{"id": 1, "kind": "view"},
                               {"id": 2, "kind": "view"}]) is None


def test_nothing_renameable():
    assert detect.pick_target([{"id": 1, "kind": None}]) is None
    assert detect.pick_target([]) is None
    assert detect.pick_target(None) is None


def test_sheet_brings_its_views():
    target = detect.pick_target([
        {"id": 10, "kind": "view"}, {"id": 11, "kind": None},
        {"id": 20, "kind": "sheet"}, {"id": 12, "kind": "view"}])
    assert target == {"kind": "sheet", "id": 20, "views": [10, 12]}


def test_two_sheets_is_skipped():
    assert detect.pick_target([{"id": 1, "kind": "sheet"},
                               {"id": 2, "kind": "sheet"}]) is None


def test_repeated_ids_count_once():
    # Changes collected across several commits of one command.
    target = detect.pick_target([{"id": 5, "kind": "view"},
                                 {"id": 5, "kind": "view"}])
    assert target == {"kind": "view", "id": 5}
