# -*- coding: utf-8 -*-
"""Schedule Editor: edit the active schedule in an Excel-style grid."""
import os
import sys

# Keep the engine alive after this script returns so the modeless window's
# event handlers keep working (confirmed by the spike).
__persistentengine__ = True

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from schedule_editor.app import launch  # noqa: E402

launch(__revit__)  # noqa: F821 - provided by pyRevit
