# -*- coding: utf-8 -*-
"""Pointer, keyboard and monitor facts from Win32. IronPython (Revit) only.

Physical pixels throughout. Every call returns a safe default (None,
False or 1.0) if Win32 says no, so the dialog simply falls back to
opening centred on Revit.
"""
import ctypes

_MONITOR_DEFAULTTONEAREST = 2
_MDT_EFFECTIVE_DPI = 0
_SWP_NOSIZE, _SWP_NOZORDER, _SWP_NOACTIVATE = 0x0001, 0x0004, 0x0010
# Virtual keys checked for "a key is held right now": everything from
# Backspace up, which skips the mouse buttons (0x01-0x06).
_FIRST_KEY, _LAST_KEY = 0x08, 0xFE


class _Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _Rect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", _Rect),
                ("rcWork", _Rect), ("dwFlags", ctypes.c_ulong)]


def _user32():
    return ctypes.windll.user32


def cursor_pos():
    """(x, y) of the mouse pointer, or None."""
    try:
        point = _Point()
        if _user32().GetCursorPos(ctypes.byref(point)):
            return point.x, point.y
    except Exception:
        pass
    return None


def key_held():
    """True if any keyboard key is down right now (the command most
    likely came from a keyboard shortcut or Enter on a menu)."""
    try:
        state = _user32().GetAsyncKeyState
        for key in range(_FIRST_KEY, _LAST_KEY + 1):
            if state(key) & 0x8000:
                return True
    except Exception:
        pass
    return False


def _monitor(point):
    return _user32().MonitorFromPoint(_Point(point[0], point[1]),
                                      _MONITOR_DEFAULTTONEAREST)


def work_area(point):
    """(left, top, right, bottom) of the working area (taskbar left out)
    of the monitor nearest the point, or None."""
    try:
        info = _MonitorInfo()
        info.cbSize = ctypes.sizeof(_MonitorInfo)
        if _user32().GetMonitorInfoW(_monitor(point), ctypes.byref(info)):
            r = info.rcWork
            return r.left, r.top, r.right, r.bottom
    except Exception:
        pass
    return None


def dpi_scale(point):
    """The monitor's scale factor (1.0 = 96 dpi, 1.5 = 144 dpi)."""
    try:
        x, y = ctypes.c_uint(), ctypes.c_uint()
        result = ctypes.windll.shcore.GetDpiForMonitor(
            _monitor(point), _MDT_EFFECTIVE_DPI, ctypes.byref(x),
            ctypes.byref(y))
        if result == 0 and x.value:
            return x.value / 96.0
    except Exception:
        pass
    return 1.0


def window_rect(hwnd):
    """(left, top, right, bottom) of a window in physical pixels, or
    None."""
    try:
        rect = _Rect()
        if _user32().GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(rect)):
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    return None


def move_window(hwnd, x, y):
    """Move a window's top-left corner to (x, y). True if it moved."""
    try:
        return bool(_user32().SetWindowPos(
            ctypes.c_void_p(hwnd), None, int(x), int(y), 0, 0,
            _SWP_NOSIZE | _SWP_NOZORDER | _SWP_NOACTIVATE))
    except Exception:
        return False
