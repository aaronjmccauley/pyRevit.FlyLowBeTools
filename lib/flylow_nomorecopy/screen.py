# -*- coding: utf-8 -*-
"""Window and monitor facts from Win32. IronPython (Revit) only.

Physical pixels throughout. Every call returns a safe default (None or
an empty list) if Windows says no, so the dialog simply falls back to
opening centred on Revit.

Revit's panels (Project Browser, Properties) are real windows with
their own handles, docked inside the main window or floating as
top-level windows of the Revit process. revit_windows() walks both with
FindWindowEx, which needs no callback (ctypes callbacks are fragile in
IronPython). The monitor's working area comes from .NET
(System.Windows.Forms Screen), with raw Win32 as the fallback. Handles (HMONITOR) are
pointers, so their ctypes return type is set to c_void_p: the default
int would cut a 64-bit handle in half and every later call would fail.
"""
import ctypes

import clr

try:
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
except Exception:
    pass

_MONITOR_DEFAULTTONEAREST = 2
_SWP_NOSIZE, _SWP_NOZORDER, _SWP_NOACTIVATE = 0x0001, 0x0004, 0x0010
# Safety cap on how many windows one search visits; Revit has a few
# hundred to a few thousand.
MAX_WINDOWS = 20000


class _Rect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", _Rect),
                ("rcWork", _Rect), ("dwFlags", ctypes.c_ulong)]


def _user32():
    return ctypes.windll.user32


def _monitor(point):
    """HMONITOR nearest the point. POINT is passed by value, which on
    64-bit Windows means one 64-bit integer (y in the high half)."""
    user32 = _user32()
    user32.MonitorFromPoint.restype = ctypes.c_void_p
    packed = ((int(point[1]) & 0xFFFFFFFF) << 32) | (int(point[0])
                                                     & 0xFFFFFFFF)
    return user32.MonitorFromPoint(ctypes.c_ulonglong(packed),
                                   _MONITOR_DEFAULTTONEAREST)


def work_area(point):
    """(left, top, right, bottom) of the working area (taskbar left out)
    of the monitor nearest the point, or None."""
    try:
        from System.Drawing import Point
        from System.Windows.Forms import Screen
        area = Screen.FromPoint(Point(int(point[0]), int(point[1]))) \
            .WorkingArea
        return area.Left, area.Top, area.Right, area.Bottom
    except Exception:
        pass
    try:
        info = _MonitorInfo()
        info.cbSize = ctypes.sizeof(_MonitorInfo)
        if _user32().GetMonitorInfoW(ctypes.c_void_p(_monitor(point)),
                                     ctypes.byref(info)):
            r = info.rcWork
            return r.left, r.top, r.right, r.bottom
    except Exception:
        pass
    return None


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


def _setup(user32):
    user32.FindWindowExW.restype = ctypes.c_void_p
    user32.FindWindowExW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                     ctypes.c_wchar_p, ctypes.c_wchar_p]


def _children(user32, parent):
    """Direct child window handles of `parent` (None = the desktop, so
    top-level windows)."""
    child = None
    while True:
        child = user32.FindWindowExW(parent, child, None, None)
        if not child:
            return
        yield child


def _text(user32, hwnd):
    try:
        length = user32.GetWindowTextLengthW(ctypes.c_void_p(hwnd))
        if length <= 0:
            return u""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(ctypes.c_void_p(hwnd), buf, length + 1)
        return buf.value
    except Exception:
        return u""


def _pid(user32, hwnd):
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
    return pid.value


def revit_windows(main_hwnd):
    """Every window of this Revit, as (text, rect, visible) entries: the
    main window and all its descendants (docked panels), plus Revit's
    other top-level windows and their descendants (floating panels).
    Empty list if Windows says no."""
    found = []
    try:
        user32 = _user32()
        _setup(user32)
        own_pid = ctypes.windll.kernel32.GetCurrentProcessId()
        roots = [ctypes.c_void_p(main_hwnd).value] if main_hwnd else []
        for top in _children(user32, None):
            if top not in roots and _pid(user32, top) == own_pid:
                roots.append(top)
        stack = list(reversed(roots))
        visited = 0
        while stack and visited < MAX_WINDOWS:
            hwnd = stack.pop()
            visited += 1
            text = _text(user32, hwnd)
            if text:
                found.append((text, window_rect(hwnd),
                              bool(user32.IsWindowVisible(
                                  ctypes.c_void_p(hwnd)))))
            stack.extend(_children(user32, hwnd))
    except Exception:
        pass
    return found
