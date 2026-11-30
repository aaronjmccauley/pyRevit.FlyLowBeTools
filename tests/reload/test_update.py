# -*- coding: utf-8 -*-
import io
import os

from flylow_session import update

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))


def test_behind_and_clean_updates():
    assert update.decide(behind=3) == (update.UPDATE, None)


def test_nothing_new_is_up_to_date():
    assert update.decide() == (update.UP_TO_DATE, None)
    # Local edits don't matter when there's nothing to pull.
    assert update.decide(dirty=True) == (update.UP_TO_DATE, None)
    assert update.decide(ahead=2) == (update.UP_TO_DATE, None)


def test_local_commits_are_never_merged():
    action, reason = update.decide(ahead=1, behind=4)
    assert action == update.SKIP
    assert u"1 change(s)" in reason


def test_edited_files_are_never_overwritten():
    action, reason = update.decide(behind=2, dirty=True)
    assert action == update.SKIP
    assert u"edited by hand" in reason


def test_not_a_git_install_or_no_tracking_branch():
    assert update.decide(is_repo=False)[0] == update.SKIP
    assert update.decide(tracking=False)[0] == update.SKIP


def test_updated_message_lists_changes():
    text = update.updated_message([u"Fix A", u"Add B"], u"a" * 40,
                                  u"b" * 40)
    assert u"aaaaaaa → bbbbbbb" in text
    assert u"• Fix A" in text and u"• Add B" in text
    assert text.endswith(u"Reloading now.")


def test_updated_message_caps_the_list():
    changes = [u"c{0}".format(i) for i in range(12)]
    text = update.updated_message(changes, u"1234567", u"7654321")
    assert u"• c7" in text and u"• c8" not in text
    assert u"and 4 more" in text


def test_updated_message_without_changes():
    assert u"What's new" not in update.updated_message([], None, u"abc")


def test_skip_and_fail_messages_say_it_still_reloads():
    assert update.skipped_message(u"x").endswith(
        u"Reloading without updating.")
    assert u"timeout" in update.failed_message(u"timeout")


def test_gitsync_only_ever_fast_forwards():
    # The hard reset must sit behind decide(): no merge or pull call.
    src = io.open(os.path.join(ROOT, "lib", "flylow_session", "gitsync.py"),
                  encoding="utf-8").read()
    assert u"git_pull" not in src
    assert src.index(u"update.decide(ahead=") < src.index(u"ResetMode.Hard")


def test_shift_click_skips_the_update():
    src = io.open(os.path.join(ROOT, "FlyLowBeTools.tab", "FlyLow.panel",
                               "Reload.pushbutton", "script.py"),
                  encoding="utf-8").read()
    assert u"EXEC_PARAMS.config_mode" in src
