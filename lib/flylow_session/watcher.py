# -*- coding: utf-8 -*-
"""Background update check for the Update & Reload button. IronPython only.

Started once per pyRevit load by the extension's startup.py. A background
thread fetches from GitHub (fetch only: no file in the install folder
changes) shortly after loading and then every 30 minutes, and counts how
far the install folder is behind (flylow_session.gitsync.behind_by).

The ribbon can only be changed on Revit's main thread, so the thread
hands its result to a Revit ExternalEvent, which swaps the button to the
dot icon and adds a line to its tooltip (flylow_session.updatecheck).
Nothing here ever waits on the network on the main thread.

Every reload builds the ribbon again with the plain icon and runs
startup.py again, which stops the previous watcher first (AppDomain slot,
the same pattern as NoMoreCopy1's listener) and starts a new one. Update &
Reload also stops the watcher before it pulls, so two fetches never run
in the same folder at once.

Every failure is caught and logged at debug level: offline, GitHub down
or a missing button just means no dot.
"""
import os
import traceback

from System import Action, AppDomain, TimeSpan
from System.Threading import ManualResetEvent, Thread, ThreadStart

from Autodesk.Revit.UI import ExternalEvent, IExternalEventHandler

from flylow_session import APP_NAME, gitsync, updatecheck

STOP_SLOT = "FlyLowBeTools.UpdateReload.stop_watcher"

TAB_NAME = "FlyLowBeTools"
PANEL_NAME = "FlyLow"
BUTTON_NAME = "Reload"      # the bundle folder name, Reload.pushbutton

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
BUNDLE_DIR = os.path.join(ROOT, "FlyLowBeTools.tab", "FlyLow.panel",
                          "Reload.pushbutton")


class _Handler(IExternalEventHandler):
    def __init__(self, watcher):
        self.watcher = watcher

    def Execute(self, uiapp):
        self.watcher.apply()

    def GetName(self):
        return APP_NAME + u" update check"


class Watcher(object):
    """One per pyRevit load: a check thread plus the ExternalEvent that
    puts its result on the ribbon."""

    def __init__(self, logger, start_dir=BUNDLE_DIR):
        self.logger = logger
        self.start_dir = start_dir
        self.behind = None          # last good count; None = never checked
        self.shown = None           # count the ribbon shows now
        self.base_tooltip = None    # bundle.yaml tooltip, read once
        self.stopped = False
        self._wake = ManualResetEvent(False)
        # ExternalEvent.Create needs an API context; startup.py is one.
        self.event = ExternalEvent.Create(_Handler(self))
        self.thread = Thread(ThreadStart(self._run))
        self.thread.IsBackground = True     # never keeps Revit open
        self.thread.Name = "FlyLowBeTools update check"

    def start(self):
        self.thread.Start()

    def stop(self):
        """Stop the thread and wait (briefly) for a fetch in progress."""
        self.stopped = True
        self._wake.Set()
        try:
            if self.thread.IsAlive:
                self.thread.Join(TimeSpan.FromSeconds(
                    updatecheck.STOP_WAIT_SECONDS))
        except Exception:
            pass
        try:
            self.event.Dispose()
        except Exception:
            pass

    # ----- background thread -------------------------------------------

    def _sleep(self, seconds):
        """Wait, or return True at once when stopped."""
        return self._wake.WaitOne(TimeSpan.FromSeconds(seconds))

    def _run(self):
        try:
            if self._sleep(updatecheck.FIRST_CHECK_SECONDS):
                return
            while not self.stopped:
                behind = gitsync.behind_by(self.start_dir, self.logger)
                if self.stopped:
                    return
                if behind is not None and behind != self.shown:
                    self.behind = behind
                    self.event.Raise()      # apply() on the main thread
                if self._sleep(updatecheck.CHECK_EVERY_SECONDS):
                    return
        except Exception:
            # A thread exception would take Revit down: log and end.
            try:
                self.logger.debug(u"Update check stopped:\n"
                                  + traceback.format_exc())
            except Exception:
                pass

    # ----- main thread (ExternalEvent) ---------------------------------

    def apply(self):
        if self.stopped or self.behind is None:
            return
        try:
            button = _find_button()
            if button is None:
                self.logger.debug(u"Update check: button not found")
                return
            behind = self.behind
            from flylow_ui import theme
            from pyrevit.coreutils.ribbon import ICON_LARGE
            button.set_icon(updatecheck.icon_path(BUNDLE_DIR, behind,
                                                  theme.revit_theme()),
                            icon_size=ICON_LARGE)
            api_button = button.get_rvtapi_object()
            if self.base_tooltip is None:
                self.base_tooltip = updatecheck.strip_status(
                    api_button.ToolTip)
            api_button.ToolTip = updatecheck.tooltip(self.base_tooltip,
                                                     behind)
            self.shown = behind
            self.logger.debug(u"Update check: showing behind={0}"
                              .format(behind))
        except Exception:
            self.logger.debug(u"Update check couldn't change the button:\n"
                              + traceback.format_exc())


def _find_button():
    """The Update & Reload button on the FlyLowBeTools tab, or None.
    Looked up fresh each time, because a reload rebuilds the ribbon.
    Searched within our tab only: pyRevit's own tab has a Reload too."""
    from pyrevit.coreutils import ribbon
    for tab in ribbon.get_current_ui().get_pyrevit_tabs():
        if tab.name != TAB_NAME:
            continue
        panel = tab.find_child(PANEL_NAME)
        button = (panel or tab).find_child(BUTTON_NAME)
        if button is not None:
            return button
    return None


def stop_previous():
    """Stop the watcher left by an earlier pyRevit load, if any.
    Update & Reload calls this before it pulls; startup.py before it
    starts a new watcher."""
    domain = AppDomain.CurrentDomain
    stop = domain.GetData(STOP_SLOT)
    domain.SetData(STOP_SLOT, None)
    if stop is not None:
        try:
            stop.Invoke()
        except Exception:
            pass


def start(logger):
    """Start this load's watcher, replacing any from an earlier load."""
    stop_previous()
    watcher = Watcher(logger)
    AppDomain.CurrentDomain.SetData(STOP_SLOT, Action(watcher.stop))
    watcher.start()
    return watcher
