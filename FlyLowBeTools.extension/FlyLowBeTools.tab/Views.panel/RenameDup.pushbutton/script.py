# -*- coding: utf-8 -*-
"""Rename&Dup: duplicate and rename views and sheets in one go."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from rename_dup.app import launch  # noqa: E402

launch(__revit__)  # noqa: F821 - provided by pyRevit
