# -*- coding: utf-8 -*-
"""House UI rules (docs/ui-standards.md) that can be checked without Revit."""
import io
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
EXT = os.path.normpath(ROOT)  # the repo root is the extension
BUTTON = os.path.join(EXT, "FlyLowBeTools.tab", "Views.panel",
                      "RenameDup.pushbutton")
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def _files(folder, exts):
    for base, _, names in os.walk(folder):
        for name in names:
            if name.endswith(exts):
                yield os.path.join(base, name)


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def test_no_hex_colours_in_tool_or_shared_styles():
    paths = list(_files(BUTTON, (".py", ".xaml")))
    paths.append(os.path.join(EXT, "lib", "flylow_ui", "styles.xaml"))
    offenders = [p for p in paths if HEX.search(_read(p))]
    assert offenders == []


def test_main_window_has_tagline():
    xaml = _read(os.path.join(BUTTON, "rename_dup", "ui", "main_window.xaml"))
    assert u'Text="Fly Low, Be Cool"' in xaml
    assert u'{DynamicResource Tagline}' in xaml


def test_icons_present():
    for name in ("icon.png", "icon.dark.png"):
        assert os.path.isfile(os.path.join(BUTTON, name))
