# -*- coding: utf-8 -*-
"""FlyLowBeTools startup: runs once each time pyRevit loads the extension.

Starts NoMoreCopy1's listener (see lib/flylow_nomorecopy/listener.py) and
Update & Reload's background update check (lib/flylow_session/watcher.py).
Each is started on its own and any error is logged and skipped, so neither
can stop Revit, the other, or the rest of the extension from loading.
"""
import traceback

from pyrevit import HOST_APP, script

logger = script.get_logger()

try:
    from flylow_nomorecopy import listener
    listener.start(HOST_APP.uiapp, logger)
except Exception:
    logger.error(u"NoMoreCopy1 didn't start:\n" + traceback.format_exc())

try:
    from flylow_session import watcher
    watcher.start(logger)
except Exception:
    logger.error(u"Update check didn't start:\n" + traceback.format_exc())
