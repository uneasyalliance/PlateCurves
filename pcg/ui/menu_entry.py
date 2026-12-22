#
#  menu_entry.py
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

"""One item of a menu, as plain data: what the modes and the labels answer, and `menus.add_entries` makes."""
from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple


class MenuEntry(NamedTuple):
    """One item of a menu (the Graph menu and the right-click menus)."""

    text: str
    slot: Callable | None  # None for an item that opens a submenu
    enabled: bool = True
    checked: bool | None = None  # None = not a checkable item
    items: tuple[MenuEntry | None, ...] = ()  # the submenu (MenuEntry, None for a separator)
