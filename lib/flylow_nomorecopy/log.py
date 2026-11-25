# -*- coding: utf-8 -*-
"""NoMoreCopy1's own log file. Pure Python.

The listener runs inside Revit event handlers started by startup.py, so
its messages don't reach a pyRevit output window, debug mode or not. It
writes them to a small file instead, which anyone can open:

    %APPDATA%\\pyRevit\\NoMoreCopy1.log

The file holds the version at each startup, which commands were bound,
and every step from a duplicate to where the rename box was placed. When
it passes MAX_BYTES it's renamed NoMoreCopy1.old.log and a new one
starts, so it never grows past about twice that.
"""
import io
import os
import time

MAX_BYTES = 256 * 1024
FILE_NAME = "NoMoreCopy1.log"


def default_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "pyRevit", FILE_NAME)


class FileLog(object):
    """Appends timestamped lines to a file; never raises."""

    def __init__(self, path=None, max_bytes=MAX_BYTES):
        self.path = path or default_path()
        self.max_bytes = max_bytes

    def _roll(self):
        try:
            if os.path.getsize(self.path) > self.max_bytes:
                old = self.path[:-len(".log")] + ".old.log" \
                    if self.path.endswith(".log") else self.path + ".old"
                if os.path.exists(old):
                    os.remove(old)
                os.rename(self.path, old)
        except OSError:
            pass

    def write(self, level, text):
        try:
            folder = os.path.dirname(self.path)
            if folder and not os.path.isdir(folder):
                os.makedirs(folder)
            self._roll()
            stamp = time.strftime("%Y-%m-%d %H:%M:%S")
            with io.open(self.path, "a", encoding="utf-8") as handle:
                handle.write(u"{0} {1} {2}\n".format(stamp, level,
                                                     u"{0}".format(text)))
        except Exception:
            pass


class Tee(object):
    """A logger that writes every message to the file and passes it on to
    pyRevit's logger (shown only where pyRevit can show it)."""

    def __init__(self, logger, file_log=None):
        self.logger = logger
        self.file = file_log or FileLog()

    def _send(self, level, text):
        self.file.write(level, text)
        target = getattr(self.logger, level.lower(), None) \
            if self.logger is not None else None
        if target is not None:
            try:
                target(text)
            except Exception:
                pass

    def debug(self, text):
        self._send("DEBUG", text)

    def info(self, text):
        self._send("INFO", text)

    def warning(self, text):
        self._send("WARNING", text)

    def error(self, text):
        self._send("ERROR", text)
