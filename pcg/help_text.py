"""The rows of the Help > Mouse and Help > Keyboard popups."""
from collections.abc import Callable, Iterable

from . import STR
from .filekinds import OPEN_KINDS
from .shortcuts import SC_CLOSE, SC_FIT, SC_QUIT, SC_SAVE, SC_SAVE_AS, SC_ZOOM_IN, SC_ZOOM_OUT, Shortcut


def mouse_help_rows(platform: str) -> list[tuple[str, str | None]]:
    """(mouse action, what it does) rows for the Help > Mouse popup, in the terms of the given
    platform (a sys.platform value). A row whose second item is None is a bold heading."""
    mac = platform == "darwin"
    windows = platform.startswith("win")
    rows = [(STR.HELP_CLICK, STR.HELP_CLICK_DOES),
            (STR.HELP_SPACE_DRAG, STR.HELP_SPACE_DRAG_DOES),
            (STR.HELP_WHEEL, STR.HELP_WHEEL_DOES),
            (STR.HELP_SHIFT_WHEEL, STR.HELP_SHIFT_WHEEL_DOES),
            (STR.HELP_CMD_WHEEL if mac else STR.HELP_CTRL_WHEEL, STR.HELP_ZOOM_DOES),
            (STR.HELP_RIGHT_CLICK, STR.HELP_RIGHT_CLICK_DOES),
            (STR.HELP_TRACKPAD, None),  # a heading for the rows below
            (STR.HELP_SWIPE, STR.HELP_SWIPE_DOES)]
    if mac:
        rows.append((STR.HELP_PINCH, STR.HELP_ZOOM_DOES))
    elif windows:
        rows.append((STR.HELP_PINCH, STR.HELP_PINCH_WINDOWS_DOES))
    else:
        rows.append((STR.HELP_PINCH, STR.HELP_PINCH_OTHER_DOES))

    return rows


def keyboard_help_rows(key: Callable[[Shortcut], str]) -> list[tuple[str, str]]:
    """(key, what it does) rows for the Help > Keyboard popup. key(shortcut) gives a shortcut
    as the platform writes it (Cmd symbols on macOS, Ctrl+ elsewhere)."""

    def keys(shortcuts: Iterable[Shortcut]) -> str:
        return STR.HELP_OR.join(dict.fromkeys(key(k) for k in shortcuts))  # without repeats

    rows = [(STR.HELP_ARROWS, STR.HELP_ARROWS_DOES),
            (STR.HELP_PAGE_KEYS, STR.HELP_PAGE_KEYS_DOES),
            (STR.HELP_SPACE, STR.HELP_SPACE_DOES),
            (STR.HELP_ESC, STR.HELP_ESC_DOES),
            (keys(SC_ZOOM_IN), STR.HELP_ZOOM_IN_DOES),
            (keys(SC_ZOOM_OUT), STR.HELP_ZOOM_OUT_DOES),
            (key(SC_FIT), STR.HELP_FIT_DOES)]
    rows += [(key(k.shortcut), k.open_title) for k in OPEN_KINDS]
    rows += [
            (key(SC_SAVE), STR.MENU_SAVE),
            (key(SC_SAVE_AS), STR.SAVE_AS),
            (key(SC_CLOSE), STR.MENU_CLOSE),
            (key(SC_QUIT), STR.MENU_QUIT)]
    return rows
