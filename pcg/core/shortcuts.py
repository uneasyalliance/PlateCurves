#
#  shortcuts.py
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

"""Keyboard shortcuts, as plain data (no Qt). Qt shows "Ctrl" as Cmd on macOS and swaps the keys itself; the menus
turn these into Qt key sequences (pcg/ui/menus.py)."""
from enum import Enum
from typing import TypeAlias


class StandardKey(Enum):
    """A key the platform has its own standard for."""

    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"


Shortcut: TypeAlias = str | StandardKey  # a key sequence as text, or one of the platform's standard keys

SC_SAVE = "Ctrl+S"
SC_SAVE_AS = "Ctrl+Shift+S"
SC_NEW_WINDOW = "Ctrl+N"
SC_CLOSE = "Ctrl+W"
SC_QUIT = "Ctrl+Q"
SC_FIT = "Ctrl+0"
SC_ZOOM_IN: list[Shortcut] = [StandardKey.ZOOM_IN, "Ctrl+="]  # the platform's zoom-in key, and the
SC_ZOOM_OUT: list[Shortcut] = [StandardKey.ZOOM_OUT, "Ctrl+-"]  # unshifted "=" / "-" keys as well
