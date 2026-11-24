"""WPF user interface. IronPython only.

Loads the .NET assemblies the UI imports from, before any module inside
this package runs.
"""
import clr

for _name in ("PresentationCore", "PresentationFramework", "WindowsBase",
              "System.Xaml"):
    clr.AddReference(_name)

# DataTable lives in System.Data on .NET Framework and in System.Data.Common
# on .NET 8 (Revit 2025+); System.Data is a forwarding facade there.
try:
    clr.AddReference("System.Data")
except Exception:
    clr.AddReference("System.Data.Common")
