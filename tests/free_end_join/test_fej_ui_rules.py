# -*- coding: utf-8 -*-
"""House UI rules (docs/ui-standards.md) that can be checked without Revit."""
import io
import os
import re

from PIL import Image

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(
    __file__)), "..", ".."))
BUTTON = os.path.join(ROOT, "FlyLowBeTools.tab", "Modify.panel",
                      "FreeEndJoin.pushbutton")
LIB = os.path.join(ROOT, "lib", "flylow_freeends")
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def test_no_hex_colours():
    paths = [os.path.join(BUTTON, "script.py")] + [
        os.path.join(LIB, n) for n in os.listdir(LIB) if n.endswith(".py")]
    assert [p for p in paths if HEX.search(_read(p))] == []


def test_icons_96px_transparent():
    for name in ("icon.png", "icon.dark.png"):
        img = Image.open(os.path.join(BUTTON, name))
        assert img.size == (96, 96)
        assert img.mode == "RGBA" and img.getpixel((0, 0))[3] == 0


def test_panel_in_tab_layout_and_button_in_panel():
    assert u"- Modify" in _read(os.path.join(ROOT, "FlyLowBeTools.tab",
                                             "bundle.yaml"))
    assert u"- FreeEndJoin" in _read(os.path.join(
        ROOT, "FlyLowBeTools.tab", "Modify.panel", "bundle.yaml"))


def test_version_is_0x():
    from flylow_freeends import __version__
    assert __version__.startswith("0.")
    assert u"v0.1" in _read(os.path.join(BUTTON, "bundle.yaml"))
