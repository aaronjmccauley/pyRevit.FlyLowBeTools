# -*- coding: utf-8 -*-
import io
import os

from flylow_session import updatecheck as uc

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
BUNDLE = os.path.join(ROOT, "FlyLowBeTools.tab", "FlyLow.panel",
                      "Reload.pushbutton")
BASE = u"Pulls the latest FlyLowBeTools from GitHub."


def _read(*parts):
    with io.open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def test_has_update_only_when_behind():
    assert uc.has_update(3)
    assert uc.has_update(1)
    assert not uc.has_update(0)
    assert not uc.has_update(None)
    assert not uc.has_update("nonsense")


def test_status_line_counts_updates():
    assert uc.status_line(0) is None
    assert uc.status_line(1) == (
        u"● 1 update waiting on GitHub. Click to get it.")
    assert uc.status_line(4) == (
        u"● 4 updates waiting on GitHub. Click to get them.")


def test_tooltip_puts_status_above_bundle_text():
    assert uc.tooltip(BASE, 0) == BASE
    assert uc.tooltip(BASE, 2) == uc.status_line(2) + u"\n\n" + BASE
    assert uc.tooltip(u"", 2) == uc.status_line(2)
    assert uc.tooltip(None, 0) == u""


def test_tooltip_never_stacks_status_lines():
    once = uc.tooltip(BASE, 2)
    assert uc.tooltip(once, 5) == uc.status_line(5) + u"\n\n" + BASE
    assert uc.tooltip(once, 0) == BASE
    assert uc.strip_status(once) == BASE


def test_icon_path_picks_dot_and_theme():
    assert uc.icon_path(BUNDLE, 0, "dark") == os.path.join(
        BUNDLE, "icon.dark.png")
    assert uc.icon_path(BUNDLE, 2, "dark") == os.path.join(
        BUNDLE, "update.dark.png")
    assert uc.icon_path(BUNDLE, 2, "light") == os.path.join(
        BUNDLE, "update.png")
    assert uc.icon_path(BUNDLE, None, "light") == os.path.join(
        BUNDLE, "icon.png")


def test_icon_path_falls_back_to_light_file(tmp_path):
    assert uc.icon_path(str(tmp_path), 1, "dark") == os.path.join(
        str(tmp_path), "update.png")


def test_dot_icons_exist_at_ribbon_size():
    from PIL import Image
    for name in ("update.png", "update.dark.png"):
        path = os.path.join(BUNDLE, name)
        assert os.path.exists(path), name
        image = Image.open(path)
        assert image.size == (96, 96)
        assert image.mode == "RGBA"
        assert image.getpixel((0, 0))[3] == 0      # transparent background


def test_check_timing_never_hammers_github():
    assert uc.FIRST_CHECK_SECONDS > 0
    assert uc.CHECK_EVERY_SECONDS >= 15 * 60
    assert 0 < uc.STOP_WAIT_SECONDS <= 30


def test_startup_starts_the_watcher_in_its_own_guard():
    text = _read("startup.py")
    listener = text.index(u"listener.start(")
    watcher = text.index(u"watcher.start(logger)")
    assert listener < watcher
    # Its own try block, so a failure can't stop NoMoreCopy1 or vice versa.
    assert text.count(u"try:") >= 2
    assert u"Update check didn't start" in text


def test_button_stops_the_watcher_before_pulling():
    text = _read("FlyLowBeTools.tab", "FlyLow.panel", "Reload.pushbutton",
                 "script.py")
    assert text.index(u"watcher.stop_previous()") < text.index(
        u"gitsync.sync(")


def test_watcher_looks_only_on_our_tab():
    text = _read("lib", "flylow_session", "watcher.py")
    assert u'TAB_NAME = "FlyLowBeTools"' in text
    assert u'BUTTON_NAME = "Reload"' in text
    assert u"IsBackground = True" in text
