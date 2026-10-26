"""Shortcuts for building test documents. No Qt."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg import text  # noqa: E402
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


class Checks:
    """For test scripts that keep going after a failed check: `check(condition, message)` records the failure (with
    the line of the call) and carries on; after MAX_FAILURES it stops reporting. `finish()` ends the script: it prints
    "ALL OK" if nothing failed, else every failure and the count, and exits with a non-zero status."""

    MAX_FAILURES = 20

    def __init__(self) -> None:
        self.failures: list[str] = []
        self.count = 0

    def __call__(self, condition: object, message: str = "") -> bool:
        if condition:
            return True

        self.count += 1
        if len(self.failures) < self.MAX_FAILURES:
            frame = sys._getframe(1)
            self.failures.append(f"line {frame.f_lineno}: {message or 'check failed'}")
        return False

    def finish(self) -> None:
        if not self.count:
            print("ALL OK")
            return

        for failure in self.failures:
            print("FAILED " + failure)
        more = self.count - len(self.failures)
        print(f"{self.count} check(s) failed" + (f" ({more} more not shown)" if more else ""))
        sys.exit(1)


def limit_text(command, key):
    """The wording of a limit menu command ("define", "remove", "show", "hide", "show_label") for the limit
    `key` ("power", "voltage", "current"), built from the `text` templates."""
    name = {"power": text.LIMIT_POWER_NAME, "voltage": text.LIMIT_VOLTAGE_NAME, "current": text.LIMIT_CURRENT_NAME}[key]
    noun = text.LIMIT_NOUN_CURVE if key == "power" else text.LIMIT_NOUN_LINE
    template = {"define": text.LIMIT_DEFINE, "remove": text.LIMIT_REMOVE, "show": text.LIMIT_SHOW,
                "hide": text.LIMIT_HIDE, "show_label": text.LIMIT_SHOW_LABEL}[command]
    return template.format(name=name, noun=noun)
