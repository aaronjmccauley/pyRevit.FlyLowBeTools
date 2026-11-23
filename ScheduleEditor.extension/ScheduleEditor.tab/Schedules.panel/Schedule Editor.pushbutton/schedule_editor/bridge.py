# -*- coding: utf-8 -*-
"""ExternalEvent bridge: the only path from the window into the Revit API.

One handler instance with a FIFO queue. Each request is func(uiapp) plus a
callback(result, error) that runs right after, still on Revit's main thread.
Callbacks must not open modal dialogs directly; they should defer UI work
with Dispatcher.BeginInvoke so Revit's API context is released first.
"""
import traceback

from Autodesk.Revit.UI import ExternalEvent, IExternalEventHandler


class Bridge(IExternalEventHandler):
    """Queue of Revit API requests from the modeless window."""

    def __init__(self, logger=None):
        self.queue = []
        self.logger = logger
        self.event = None

    def start(self):
        """Create the ExternalEvent. Call from a valid API context."""
        self.event = ExternalEvent.Create(self)

    def submit(self, name, func, callback=None):
        self.queue.append((name, func, callback))
        status = self.event.Raise()
        if str(status) not in ("Accepted", "Pending") and self.logger:
            self.logger.warning("Raise() for {0} returned {1}".format(
                name, status))

    def Execute(self, uiapp):
        while self.queue:
            name, func, callback = self.queue.pop(0)
            result, error = None, None
            try:
                result = func(uiapp)
            except Exception as exc:
                error = exc
                if self.logger:
                    self.logger.error("{0} failed:\n{1}".format(
                        name, traceback.format_exc()))
            if callback is not None:
                try:
                    callback(result, error)
                except Exception:
                    if self.logger:
                        self.logger.error("Callback for {0} failed:\n{1}"
                                          .format(name, traceback.format_exc()))

    def GetName(self):
        return "Schedule Editor"

    def dispose(self):
        if self.event is not None:
            self.event.Dispose()
            self.event = None
