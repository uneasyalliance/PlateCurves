"""The rows of the Help > Mouse and Help > Keyboard popups."""
from collections.abc import Callable, Iterable

from . import text
from .filekinds import OPEN_KINDS
from .shortcuts import SC_CLOSE, SC_FIT, SC_QUIT, SC_SAVE, SC_SAVE_AS, SC_ZOOM_IN, SC_ZOOM_OUT, Shortcut


def mouse_help_rows(platform: str) -> list[tuple[str, str | None]]:
    """(mouse action, what it does) rows for the Help > Mouse popup, in the terms of the given
    platform (a sys.platform value). A row whose second item is None is a bold heading."""
    mac = platform == "darwin"
    windows = platform.startswith("win")
    rows = [(text.HELP_CLICK, text.HELP_CLICK_DOES),
            (text.HELP_SPACE_DRAG, text.HELP_SPACE_DRAG_DOES),
            (text.HELP_WHEEL, text.HELP_WHEEL_DOES),
            (text.HELP_SHIFT_WHEEL, text.HELP_SHIFT_WHEEL_DOES),
            (text.HELP_CMD_WHEEL if mac else text.HELP_CTRL_WHEEL, text.HELP_ZOOM_DOES),
            (text.HELP_RIGHT_CLICK, text.HELP_RIGHT_CLICK_DOES),
            (text.HELP_TRACKPAD, None),  # a heading for the rows below
            (text.HELP_SWIPE, text.HELP_SWIPE_DOES)]
    if mac:
        rows.append((text.HELP_PINCH, text.HELP_ZOOM_DOES))
    elif windows:
        rows.append((text.HELP_PINCH, text.HELP_PINCH_WINDOWS_DOES))
    else:
        rows.append((text.HELP_PINCH, text.HELP_PINCH_OTHER_DOES))

    return rows


def keyboard_help_rows(key: Callable[[Shortcut], str]) -> list[tuple[str, str]]:
    """(key, what it does) rows for the Help > Keyboard popup. key(shortcut) gives a shortcut
    as the platform writes it (Cmd symbols on macOS, Ctrl+ elsewhere)."""

    def keys(shortcuts: Iterable[Shortcut]) -> str:
        return text.HELP_OR.join(dict.fromkeys(key(k) for k in shortcuts))  # without repeats

    rows = [(text.HELP_ARROWS, text.HELP_ARROWS_DOES),
            (text.HELP_PAGE_KEYS, text.HELP_PAGE_KEYS_DOES),
            (text.HELP_SPACE, text.HELP_SPACE_DOES),
            (text.HELP_ESC, text.HELP_ESC_DOES),
            (keys(SC_ZOOM_IN), text.HELP_ZOOM_IN_DOES),
            (keys(SC_ZOOM_OUT), text.HELP_ZOOM_OUT_DOES),
            (key(SC_FIT), text.HELP_FIT_DOES)]
    rows += [(key(k.shortcut), k.open_title) for k in OPEN_KINDS]
    rows += [
            (key(SC_SAVE), text.MENU_SAVE),
            (key(SC_SAVE_AS), text.SAVE_AS),
            (key(SC_CLOSE), text.MENU_CLOSE),
            (key(SC_QUIT), text.MENU_QUIT)]
    return rows
