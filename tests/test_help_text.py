#
#  test_help_text.py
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

"""The rows of the Help popups: headings are their own kind of row, and each platform gets its own pinch row. No Qt
needed beyond the fake PySide6."""
from qt_stubs import PF  # noqa: F401  (installs the fake PySide6)

from helpers import Checks

from pcg import strings as STR
from pcg.presentation.help_text import HelpHeading, HelpRow, keyboard_help_rows, mouse_help_rows

check = Checks()


####################################################################################################
##  APPLICATION SHELL  >  Help and About
####################################################################################################
def test_help_and_about():
    mac, windows, other = mouse_help_rows("darwin"), mouse_help_rows("win32"), mouse_help_rows("linux")
    for rows in (mac, windows, other):
        headings = [row for row in rows if isinstance(row, HelpHeading)]
        check(headings == [HelpHeading(text=STR.HELP_TRACKPAD)], "one heading, for the trackpad rows")
        check(all(isinstance(row, (HelpRow, HelpHeading)) for row in rows), "every row is a row or a heading")
        check(rows.index(headings[0]) < len(rows) - 1, "rows follow the heading")

    pinch = {name: [row for row in rows if isinstance(row, HelpRow) and row.action == STR.HELP_PINCH][0].does
             for name, rows in (("mac", mac), ("windows", windows), ("other", other))}
    check(pinch == {"mac": STR.HELP_ZOOM_DOES, "windows": STR.HELP_PINCH_WINDOWS_DOES, "other": STR.HELP_PINCH_OTHER_DOES},
          f"the pinch row per platform {pinch}")
    keyboard = keyboard_help_rows(key=lambda shortcut: "K")
    check(all(isinstance(row, HelpRow) and row.action and row.does for row in keyboard), "keyboard rows are all filled in")
    check(keyboard[0].action == STR.HELP_ARROWS, "the arrow keys come first")


test_help_and_about()
check.finish()
