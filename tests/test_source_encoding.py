# -*- coding: utf-8 -*-
"""Every .py file with non-ASCII bytes must declare its encoding (PEP 263).

IronPython 2.7 refuses to import such a file otherwise, so the tool fails
in Revit even though CPython 3 (and pytest) load it happily.
"""
import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# What pyRevit loads: the repo root is the extension.
LOADED = ("FlyLowBeTools.tab", "lib")
CODING = re.compile(br"^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)")


def _py_files():
    yield os.path.join(ROOT, "startup.py")
    for folder in LOADED:
        for dirpath, _, names in os.walk(os.path.join(ROOT, folder)):
            for name in names:
                if name.endswith(".py"):
                    yield os.path.join(dirpath, name)


def test_non_ascii_sources_declare_encoding():
    missing = []
    for path in _py_files():
        with io.open(path, "rb") as fh:
            data = fh.read()
        try:
            data.decode("ascii")
            continue
        except UnicodeDecodeError:
            pass
        head = data.splitlines()[:2]
        if not any(CODING.match(line) for line in head):
            missing.append(os.path.relpath(path, ROOT))
    assert not missing, "Add '# -*- coding: utf-8 -*-' to: %s" % missing
