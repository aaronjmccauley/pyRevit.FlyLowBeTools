# -*- coding: utf-8 -*-
"""Rename engine shared by FlyLowBeTools (first user: Rename&Dup).

Pure Python, no Revit or .NET imports, so it runs under IronPython 2.7 in
Revit and under CPython 3 for pytest.

- rules:    turn one name into a new name (prefix, suffix, find/replace,
            full-rename pattern with tokens, counter, case).
- sheetnum: make a sheet number unique (A101a, A101.1, A102).
- plan:     work out every new name for a batch and check it (invalid
            characters, clashes), ready to preview and run.
- settings: defaults and safe loading of the user's last settings.
"""
