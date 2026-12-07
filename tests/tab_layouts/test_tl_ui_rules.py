# -*- coding: utf-8 -*-
"""House UI rules (docs/ui-standards.md) that can be checked without Revit."""
import io
import os
import re

from flylow_tablayouts import hints

ROOT = os.path.normpath(os.path.join(os.path.dirname(
    os.path.abspath(__file__)), "..", ".."))
PULLDOWN = os.path.join(ROOT, "FlyLowBeTools.tab", "Tabs.panel",
                        "Tab Layouts.pulldown")
LIB = os.path.join(ROOT, "lib", "flylow_tablayouts")
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")
WINDOWS = ("save_window.xaml", "load_window.xaml")


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def _files(folder, exts):
    for base, _, names in os.walk(folder):
        for name in names:
            if name.endswith(exts):
                yield os.path.join(base, name)


def test_no_hex_colours():
    paths = list(_files(PULLDOWN, (".py", ".xaml"))) + list(
        _files(LIB, (".py", ".xaml")))
    assert [p for p in paths if HEX.search(_read(p))] == []


def test_windows_have_tagline_and_hint():
    for name in WINDOWS:
        xaml = _read(os.path.join(LIB, name))
        assert u'Text="Fly Low, Be Cool"' in xaml
        assert u"{DynamicResource Tagline}" in xaml
        assert u'x:Name="HintText"' in xaml
        assert u'WindowStartupLocation="CenterOwner"' in xaml


def test_load_window_lists_its_shortcuts():
    xaml = _read(os.path.join(LIB, "load_window.xaml"))
    assert u'x:Name="HelpMark"' in xaml
    for key in (u"Enter", u"Del", u"Esc"):
        assert key in hints.LOAD_HINT
        assert key in hints.LOAD_KEYS


def test_every_window_input_has_a_tooltip():
    for name in WINDOWS:
        xaml = _read(os.path.join(LIB, name))
        for tag in re.findall(
                r"<(?:ComboBox|Button|TextBox|ListBox|RadioButton|CheckBox)"
                r"\b[^>]*>", xaml):
            assert u"ToolTip=" in tag, tag


def test_icons_present_and_96px():
    from PIL import Image
    folders = [PULLDOWN, os.path.join(PULLDOWN, "Save Layout.pushbutton"),
               os.path.join(PULLDOWN, "Load Layout.pushbutton")]
    for folder in folders:
        for name in ("icon.png", "icon.dark.png"):
            path = os.path.join(folder, name)
            assert os.path.isfile(path)
            assert Image.open(path).size == (96, 96)


def test_panel_listed_in_tab_layout():
    assert u"  - Tabs" in _read(os.path.join(ROOT, "FlyLowBeTools.tab",
                                             "bundle.yaml"))


def test_no_editable_combo_boxes():
    # The shared ComboBox template (flylow_ui/styles.xaml) has no text
    # part, so IsEditable="True" shows a box you can't type in.
    for name in WINDOWS:
        assert u'IsEditable="True"' not in _read(os.path.join(LIB, name))
