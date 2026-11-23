"""Put the pushbutton folder on sys.path so `schedule_editor` imports."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUTTON = os.path.join(HERE, "..", "..", "FlyLowBeTools.extension",
                      "FlyLowBeTools.tab", "Schedules.panel",
                      "Schedule Editor.pushbutton")
sys.path.insert(0, os.path.normpath(BUTTON))
