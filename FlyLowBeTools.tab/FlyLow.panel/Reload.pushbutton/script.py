# -*- coding: utf-8 -*-
"""FlyLow > Update & Reload: pull the latest FlyLowBeTools from GitHub,
then reload pyRevit. Shift+click reloads without updating.

The update is a fast-forward of the extension's own Git folder, wherever
it's installed (flylow_session.gitsync). It never merges or overwrites a
file edited by hand: anything like that is reported and the reload goes
ahead without updating.

The reload is pyRevit's own (sessionmgr.reload_pyrevit, as pyRevit >
Reload does), so it reloads every extension. It first checks that no
modeless FlyLowBeTools window is open, because a reload leaves such a
window with dead handlers (see flylow_session). NoMoreCopy1's listener
restarts by itself: startup.py runs again and stops the previous
listener first.

While GitHub has updates waiting, the button shows a dot (update.png) and
its tooltip says how many: see flylow_session.watcher.
"""
import os

from pyrevit import EXEC_PARAMS, forms, script
from pyrevit.loader import sessioninfo, sessionmgr

from flylow_session import APP_NAME, blocking_message, open_windows

logger = script.get_logger()

message = blocking_message(open_windows())
if message:
    forms.alert(message, title=APP_NAME)
    script.exit()

if not EXEC_PARAMS.config_mode:     # Shift+click skips the update
    from flylow_session import gitsync, update, watcher
    # Stop the background update check so two fetches never run in the
    # same folder at once. The reload starts a fresh one, which also
    # clears the update dot.
    watcher.stop_previous()
    action, note = gitsync.sync(os.path.dirname(os.path.abspath(__file__)),
                                logger)
    logger.info(u"Update: {0}".format(action))
    if note:
        forms.alert(note, title=APP_NAME,
                    warn_icon=action not in (update.UPDATE,))

logger.info(u"Reloading pyRevit...")
sessionmgr.reload_pyrevit()
try:
    # pyRevit's own Reload records the new session for its telemetry.
    script.get_results().newsession = sessioninfo.get_session_uuid()
except Exception:
    pass
