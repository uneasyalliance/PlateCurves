#
#  helpers.py
#  Copyright (C) John Fetkovich 2026
#
#  This file is part of Plate Curve Grapher.
#
#  Plate Curve Grapher is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  Plate Curve Grapher is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with Plate Curve Grapher. If not, see <http://www.gnu.org/licenses/>.
#

"""Shortcuts for building test documents and faking parts of the program. Importing it loads no Qt."""
import contextlib
import os
import sys

os.environ.setdefault("PCG_TERMS_FILE", "")  # (a terms file of the user must not change what the tests expect)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg import strings as STR  # noqa: E402
from pcg.core.display import LabeledElementVisibility  # noqa: E402
from pcg.core.electrical_limits import DefinedLimit  # noqa: E402


def limits(power=None, voltage=None, current=None, hidden=()):
    """The `Document.electrical_limits` dict with these values (in W, V, mA; None = not defined); the keys in `hidden`
    ("power", "voltage", "current") are defined but hidden."""
    result = {}
    for key, value in (("power", power), ("voltage", voltage), ("current", current)):
        if value is not None:
            shown = LabeledElementVisibility.HIDDEN if key in hidden else LabeledElementVisibility.SHOWN
            result[key] = DefinedLimit(value=value, visibility=shown)
    return result


@contextlib.contextmanager
def patched(target, **replacements):
    """Replace attributes of a module or class for the `with` block. Every one of them is put back at the end, also
    one that was assigned again inside the block."""
    missing = object()
    saved = {name: vars(target).get(name, missing) for name in replacements}
    for name, value in replacements.items():
        setattr(target, name, value)
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is missing:
                delattr(target, name)
            else:
                setattr(target, name, value)


class GridPopups:
    """The popups of the grid tangent tool, faked: what they were asked, and what they answer."""

    def __init__(self) -> None:
        self.probes = []  # what the popup's check said for a few values, when the popup was open
        self.asked = []  # (default text, check, extra_button, near, clearance, title, parent) of every popup
        self.answers = []  # what the popup answers, in order: (value, used_extra) or None
        self.notices = []  # the texts of the popups that only say what is wrong (OK button)
        self.warnings = []  # the texts of the "accept anyway?" popups
        self.anyway_answers = []  # what those answer, in order (True: Accept anyway); True when the list is empty

    def ask(self, parent, title, fields, near, clearance, check, extra_button=None, **kw):
        from pcg.ui.dialogs import NumbersAnswer
        self.asked.append((fields[0].text, check, extra_button, near, clearance, title, parent))
        self.probes.append({value: check([value]) for value in (1.0, -1.0, -1.5, -3.0, -5.0)})  # (the popup is open)
        answer = self.answers.pop(0)
        return None if answer is None else NumbersAnswer(numbers=[answer[0]], used_extra=answer[1])

    def notice(self, parent, title, message):
        self.notices.append((title, message))

    def anyway(self, parent, title, message, anyway, keep):
        self.warnings.append((title, message, anyway, keep))
        return self.anyway_answers.pop(0) if self.anyway_answers else True


@contextlib.contextmanager
def grid_popups():
    """The grid tangent tool's popups replaced by a `GridPopups`, which the `with` gives."""
    import pcg.ui.tools.grid_tool as gt
    popups = GridPopups()
    with patched(gt, ask_numbers_or_extra=popups.ask, show_notice=popups.notice, ask_anyway=popups.anyway):
        yield popups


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
    """The wording of a limit menu command ("remove") for the limit
    `key` ("power", "voltage", "current"), built from the `STR` templates."""
    name = {"power": STR.LIMIT_POWER_NAME, "voltage": STR.LIMIT_VOLTAGE_NAME, "current": STR.LIMIT_CURRENT_NAME}[key]
    noun = STR.LIMIT_NOUN_CURVE if key == "power" else STR.LIMIT_NOUN_LINE
    template = {"remove": STR.LIMIT_REMOVE}[command]
    return template.format(name=name, noun=noun)


# The texts that exist for each of the two load lines
REMOVE_DC_LINE = STR.MENU_REMOVE_LINE.format(line=STR.LINE_DC)
REMOVE_AC_LINE = STR.MENU_REMOVE_LINE.format(line=STR.LINE_AC)
LINE_REMOVED_DC = STR.LINE_MSG_REMOVED.format(line=STR.LINE_DC)
LINE_REMOVED_AC = STR.LINE_MSG_REMOVED.format(line=STR.LINE_AC)
DC_GRID_MARK = STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_DC)
DC_GRID_ADD = STR.MENU_GRID_ADD.format(kind=STR.LINE_KIND_DC)
AC_GRID_MARK = STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_AC)
AC_GRID_ADD = STR.MENU_GRID_ADD.format(kind=STR.LINE_KIND_AC)


def menu_item(mode, text):
    """The item with this text in the mode's Load Line menu, or None."""
    return next((e for e in mode.load_line_menu_entries() if e is not None and e.text == text), None)


def offered(mode, text):
    """True if the mode's Load Line menu has this item and it is not grayed out."""
    item = menu_item(mode, text)
    return item is not None and item.enabled


def label_of(settings, group=None, free=None):
    """A label with these settings, as GraphLabels.label_at gives it (for the tests with a stand-in for it)."""
    from pcg.ui.graph_labels import LabelSpec
    return LabelSpec(text="", color=None, place=None, group=group, settings=settings, free=free)
