# -*- coding: utf-8 -*-
"""FlyLow > Reload: reload pyRevit without leaving the FlyLowBeTools tab.

Runs pyRevit's own reload (sessionmgr.reload_pyrevit, as pyRevit > Reload
does), so it reloads every extension. It first checks that no modeless
FlyLowBeTools window is open, because a reload leaves such a window with
dead handlers (see flylow_session). NoMoreCopy1's listener restarts by
itself: startup.py runs again and stops the previous listener first.
"""
from pyrevit import forms, script
from pyrevit.loader import sessioninfo, sessionmgr

from flylow_session import APP_NAME, blocking_message, open_windows

logger = script.get_logger()

message = blocking_message(open_windows())
if message:
    forms.alert(message, title=APP_NAME)
    script.exit()

logger.info(u"Reloading pyRevit...")
sessionmgr.reload_pyrevit()
try:
    # pyRevit's own Reload records the new session for its telemetry.
    script.get_results().newsession = sessioninfo.get_session_uuid()
except Exception:
    pass
