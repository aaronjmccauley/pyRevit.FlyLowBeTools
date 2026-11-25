# -*- coding: utf-8 -*-
"""House UI rules (docs/ui-standards.md) that can be checked without Revit."""
import io
import os
import re

import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
EXT = os.path.normpath(ROOT)  # the repo root is the extension
BUTTON = os.path.join(EXT, "FlyLowBeTools.tab", "Views.panel",
                      "NoMoreCopy1.smartbutton")
LIB = os.path.join(EXT, "lib", "flylow_nomorecopy")
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")
ICONS = ("icon.png", "icon.dark.png", "on.png", "on.dark.png", "off.png",
         "off.dark.png")


def _files(folder, exts):
    for base, _, names in os.walk(folder):
        for name in names:
            if name.endswith(exts):
                yield os.path.join(base, name)


def _read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def test_no_hex_colours():
    paths = list(_files(BUTTON, (".py", ".xaml")))
    paths += list(_files(LIB, (".py", ".xaml")))
    paths.append(os.path.join(EXT, "startup.py"))
    assert [p for p in paths if HEX.search(_read(p))] == []


def test_dialog_has_no_tagline():
    # Dialogs don't carry the tagline (ui-standards section 4).
    assert u"Fly Low, Be Cool" not in _read(
        os.path.join(LIB, "rename_dialog.xaml"))


def test_icons_present_and_96px():
    pil = pytest.importorskip("PIL.Image")
    for name in ICONS:
        path = os.path.join(BUTTON, name)
        assert os.path.isfile(path), name
        image = pil.open(path)
        assert image.size == (96, 96)
        assert image.mode == "RGBA"


def test_icons_are_one_magenta():
    """Drawn in the theme's magenta: it's the most common solid colour
    (resampling nudges a few edge pixels, as in every house icon)."""
    pil = pytest.importorskip("PIL.Image")
    import sys
    sys.path.insert(0, os.path.join(EXT, "lib"))
    from flylow_ui import palette
    for name in ICONS:
        theme = "dark" if ".dark." in name else "light"
        hex_value = palette.MAGENTA[theme].lstrip("#")
        want = tuple(int(hex_value[i:i + 2], 16) for i in (0, 2, 4))
        data = bytearray(pil.open(os.path.join(BUTTON, name)).tobytes())
        solid = [tuple(data[i:i + 3]) for i in range(0, len(data), 4)
                 if data[i + 3] == 255]
        assert solid, name
        assert max(set(solid), key=solid.count) == want, name
