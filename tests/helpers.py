"""Shortcuts for building test documents. No Qt."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg.display import ElementDisplay, Visibility  # noqa: E402
from pcg.electrical_limits import DefinedLimit  # noqa: E402


def limits(power=None, voltage=None, current=None, hidden=()):
    """The `Document.limits` dict with these values (in W, V, mA; None = not defined); the keys in `hidden`
    ("power", "voltage", "current") are defined but hidden."""
    result = {}
    for key, value in (("power", power), ("voltage", voltage), ("current", current)):
        if value is not None:
            shown = Visibility.HIDDEN if key in hidden else Visibility.SHOWN
            result[key] = DefinedLimit(value=value, display=ElementDisplay(visibility=shown))
    return result
