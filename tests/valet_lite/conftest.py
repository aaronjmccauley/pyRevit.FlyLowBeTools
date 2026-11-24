"""Put the Valet Lite pushbutton folder on sys.path so `valet_folders`
imports (script.py itself needs Revit and isn't imported)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUTTON = os.path.join(HERE, "..", "..", "FlyLowBeTools.extension",
                      "FlyLowBeTools.tab", "Library.panel",
                      "ValetLite.pushbutton")
sys.path.insert(0, os.path.normpath(BUTTON))
