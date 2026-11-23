"""WPF user interface. IronPython only.

Loads the .NET assemblies the UI modules import from. IronPython only sees
namespaces from assemblies that are referenced, and this package runs before
any module inside it, so every ui module can import freely.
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
