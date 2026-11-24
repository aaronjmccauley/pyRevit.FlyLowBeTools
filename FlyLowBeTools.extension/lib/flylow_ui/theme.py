# -*- coding: utf-8 -*-
"""Apply the house theme to a WPF window. IronPython (Revit) only.

    from flylow_ui import theme
    theme.load_styles(window)          # shared control styles
    theme.apply(window, theme.revit_theme())

Colours come from palette.PALETTES (one source for every tool). Styles in
styles.xaml use DynamicResource only, so they hold no colour values.
"""
import os

import clr

for _name in ("PresentationCore", "PresentationFramework", "WindowsBase",
              "System.Xaml"):
    clr.AddReference(_name)

from System.IO import File  # noqa: E402
from System.Windows import SystemColors  # noqa: E402
from System.Windows.Controls import ToolTipService  # noqa: E402
from System.Windows.Interop import WindowInteropHelper  # noqa: E402
from System.Windows.Markup import XamlReader  # noqa: E402
from System.Windows.Media import ColorConverter, SolidColorBrush  # noqa: E402

from flylow_ui import palette  # noqa: E402

STYLES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "styles.xaml")
DWMWA_USE_IMMERSIVE_DARK_MODE = 20

# Hover help (docs/ui-standards.md): wait about a second so tooltips don't
# pop up while the mouse is just passing, then stay long enough to read.
TOOLTIP_DELAY_MS = 1000
TOOLTIP_DURATION_MS = 20000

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
    """Merge the shared control styles into a window's resources."""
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
    """Set every palette brush on the window, the title bar colour and the
    tooltip timing. DynamicResource bindings update live."""
    colors = palette.PALETTES.get(name) or palette.PALETTES["dark"]
    for key, color in colors.items():
        window.Resources[key] = _brush(color)
    window.Resources[SystemColors.ControlBrushKey] = _brush(colors["Bg"])
    window.Resources[SystemColors.WindowBrushKey] = _brush(colors["Panel"])
    window.Resources[SystemColors.ControlTextBrushKey] = _brush(colors["Fg"])
    window.Resources[SystemColors.HighlightBrushKey] = _brush(
        colors["Selection"])
    ToolTipService.SetInitialShowDelay(window, TOOLTIP_DELAY_MS)
    ToolTipService.SetShowDuration(window, TOOLTIP_DURATION_MS)
    _title_bar(window, name == "dark")
