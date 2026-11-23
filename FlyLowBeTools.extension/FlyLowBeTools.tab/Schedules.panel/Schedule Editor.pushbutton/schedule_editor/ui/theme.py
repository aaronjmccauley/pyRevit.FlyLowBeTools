# -*- coding: utf-8 -*-
"""Light and dark themes for the windows. IronPython only."""
import os

from System.IO import File
from System.Windows import SystemColors
from System.Windows.Interop import WindowInteropHelper
from System.Windows.Markup import XamlReader
from System.Windows.Media import ColorConverter, SolidColorBrush

from schedule_editor import config

STYLES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "styles.xaml")
DWMWA_USE_IMMERSIVE_DARK_MODE = 20

_styles = None


def revit_theme():
    """'dark' or 'light' from Revit's UI theme (2024+); dark if unknown."""
    try:
        from Autodesk.Revit.UI import UITheme, UIThemeManager
        if UIThemeManager.CurrentTheme == UITheme.Light:
            return "light"
    except Exception:
        pass
    return "dark"


def _brush(hex_color):
    brush = SolidColorBrush(ColorConverter.ConvertFromString(hex_color))
    brush.Freeze()
    return brush


def load_styles(window):
    """Merge the shared styles into a window's resources."""
    global _styles
    if _styles is None:
        _styles = File.ReadAllText(STYLES_PATH)
    window.Resources.MergedDictionaries.Add(XamlReader.Parse(_styles))


def _title_bar(window, dark):
    try:
        import ctypes
        hwnd = WindowInteropHelper(window).EnsureHandle()
        value = ctypes.c_int(1 if dark else 0)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd.ToInt64()), DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


def apply(window, name):
    """Apply a palette to a window; DynamicResource bindings update live."""
    palette = config.PALETTES[name]
    for key, color in palette.items():
        window.Resources[key] = _brush(color)
    window.Resources[SystemColors.ControlBrushKey] = _brush(palette["Bg"])
    _title_bar(window, name == "dark")
