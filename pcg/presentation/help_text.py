#
#  help_text.py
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

"""The rows of the Help > Mouse and Help > Keyboard popups."""
import re
from collections.abc import Callable, Iterable
from typing import NamedTuple

from .. import strings as STR
from ..strings import terms
from ..core.filekinds import OPEN_KINDS
from ..core.shortcuts import (
        SC_CLOSE,
        SC_FIT,
        SC_NEW_WINDOW,
        SC_QUIT,
        SC_SAVE,
        SC_SAVE_AS,
        SC_ZOOM_IN,
        SC_ZOOM_OUT,
        Shortcut)


def heading_slug(title: str) -> str:
    """The name a link `#name` in the guide gives to the heading `title`, as GitHub makes it: lower case, the spaces
    hyphens, and anything but letters, digits, hyphens and underscores left out."""
    return re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-")


def using_guide(path: str) -> str:
    """The text of the user guide (a Markdown file), with the tokens in it ({anode}, {sym_anode_V}...) replaced by the
    words and symbols the user has chosen. Raises OSError if the file cannot be read."""
    with open(path, encoding="utf-8", errors="replace") as file:
        return terms.resolve(file.read())


class HelpRow(NamedTuple):
    """One line of a help popup: what is done, and what it does."""
    action: str
    does: str


class HelpHeading(NamedTuple):
    """A bold line across both columns."""
    text: str


def mouse_help_rows(platform: str) -> list[HelpRow | HelpHeading]:
    """The rows (mouse action, what it does) of the Help > Mouse popup, with a heading, in the terms of the given
    platform (a sys.platform value)."""
    mac = platform == "darwin"
    windows = platform.startswith("win")
    rows: list[HelpRow | HelpHeading] = [
            HelpRow(action=STR.HELP_CLICK, does=STR.HELP_CLICK_DOES),
            HelpRow(action=STR.HELP_SPACE_DRAG, does=STR.HELP_SPACE_DRAG_DOES),
            HelpRow(action=STR.HELP_WHEEL, does=STR.HELP_WHEEL_DOES),
            HelpRow(action=STR.HELP_SHIFT_WHEEL, does=STR.HELP_SHIFT_WHEEL_DOES),
            HelpRow(action=STR.HELP_CMD_WHEEL if mac else STR.HELP_CTRL_WHEEL, does=STR.HELP_ZOOM_DOES),
            HelpRow(action=STR.HELP_RIGHT_CLICK, does=STR.HELP_RIGHT_CLICK_DOES),
            HelpHeading(text=STR.HELP_TRACKPAD),  # (for the rows below)
            HelpRow(action=STR.HELP_SWIPE, does=STR.HELP_SWIPE_DOES)]
    if mac:
        rows.append(HelpRow(action=STR.HELP_PINCH, does=STR.HELP_ZOOM_DOES))
    elif windows:
        rows.append(HelpRow(action=STR.HELP_PINCH, does=STR.HELP_PINCH_WINDOWS_DOES))
    else:
        rows.append(HelpRow(action=STR.HELP_PINCH, does=STR.HELP_PINCH_OTHER_DOES))

    return rows


def keyboard_help_rows(key: Callable[[Shortcut], str]) -> list[HelpRow]:
    """The rows (key, what it does) for the Help > Keyboard popup. key(shortcut) gives a shortcut
    as the platform writes it (Cmd symbols on macOS, Ctrl+ elsewhere)."""

    def keys(shortcuts: Iterable[Shortcut]) -> str:
        return STR.HELP_OR.join(dict.fromkeys(key(k) for k in shortcuts))  # without repeats

    rows = [
            HelpRow(action=STR.HELP_ARROWS, does=STR.HELP_ARROWS_DOES),
            HelpRow(action=STR.HELP_PAGE_KEYS, does=STR.HELP_PAGE_KEYS_DOES),
            HelpRow(action=STR.HELP_SPACE, does=STR.HELP_SPACE_DOES),
            HelpRow(action=STR.HELP_ESC, does=STR.HELP_ESC_DOES),
            HelpRow(action=keys(SC_ZOOM_IN), does=STR.HELP_ZOOM_IN_DOES),
            HelpRow(action=keys(SC_ZOOM_OUT), does=STR.HELP_ZOOM_OUT_DOES),
            HelpRow(action=key(SC_FIT), does=STR.HELP_FIT_DOES)]
    rows += [HelpRow(action=key(k.shortcut), does=k.open_title) for k in OPEN_KINDS]
    rows += [
            HelpRow(action=key(SC_NEW_WINDOW), does=STR.MENU_NEW_WINDOW),
            HelpRow(action=key(SC_SAVE), does=STR.MENU_SAVE),
            HelpRow(action=key(SC_SAVE_AS), does=STR.SAVE_AS),
            HelpRow(action=key(SC_CLOSE), does=STR.MENU_CLOSE),
            HelpRow(action=key(SC_QUIT), does=STR.MENU_QUIT)]
    return rows
