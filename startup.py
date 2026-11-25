# -*- coding: utf-8 -*-
"""FlyLowBeTools startup: runs once each time pyRevit loads the extension.

Starts NoMoreCopy1's listener (see lib/flylow_nomorecopy/listener.py).
Any error is logged and skipped, so it can never stop Revit or the rest
of the extension from loading.
"""
import traceback

from pyrevit import HOST_APP, script

logger = script.get_logger()

try:
    from flylow_nomorecopy import listener
    listener.start(HOST_APP.uiapp, logger)
except Exception:
    logger.error(u"NoMoreCopy1 didn't start:\n" + traceback.format_exc())
