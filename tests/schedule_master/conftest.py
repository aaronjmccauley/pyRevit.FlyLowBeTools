"""Put the pushbutton folder and the extension lib/ on sys.path so
`schedule_master` (and the flylow_ui palette it uses) import."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUTTON = os.path.join(HERE, "..", "..", "FlyLowBeTools.extension",
                      "FlyLowBeTools.tab", "Schedules.panel",
                      "Schedule Master.pushbutton")
sys.path.insert(0, os.path.normpath(BUTTON))
# The extension lib/ (flylow_ui), which pyRevit puts on every bundle's path.
sys.path.insert(0, os.path.normpath(os.path.join(
    HERE, "..", "..", "FlyLowBeTools.extension", "lib")))
