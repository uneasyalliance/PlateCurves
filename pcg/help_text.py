"""The rows of the Help > Mouse and Help > Keyboard popups."""
from collections.abc import Callable, Iterable

from .filekinds import OPEN_KINDS
from .shortcuts import SC_CLOSE, SC_FIT, SC_QUIT, SC_SAVE, SC_SAVE_AS, SC_ZOOM_IN, SC_ZOOM_OUT, Shortcut


def mouse_help_rows(platform: str) -> list[tuple[str, str | None]]:
    """(mouse action, what it does) rows for the Help > Mouse popup, in the terms of the given
    platform (a sys.platform value). A row whose second item is None is a bold heading."""
    mac = platform == "darwin"
    windows = platform.startswith("win")
    rows = [
            ("Click", "Pick a point (when requested)"),
            ("Space + drag", "Pan the image"),
            ("Wheel", "Vertical scroll"),
            ("Shift + wheel", "Horizontal scroll"),
            ("Cmd + wheel" if mac else "Ctrl + wheel", "Zoom"),
            ("Right click", "Context Menu"),
            ("Trackpad:", None),  # a heading for the rows below
            ("Two-finger swipe", "Scroll in any direction")]
    if mac:
        rows.append(("Pinch", "Zoom"))
    elif windows:
        rows.append(("Pinch", "Zoom (precision touchpads)"))
    else:
        rows.append(("Pinch", "Zoom (if your desktop passes pinch gestures on)"))
    return rows


def keyboard_help_rows(key: Callable[[Shortcut], str]) -> list[tuple[str, str]]:
    """(key, what it does) rows for the Help > Keyboard popup. key(shortcut) gives a shortcut
    as the platform writes it (Cmd symbols on macOS, Ctrl+ elsewhere)."""

    def keys(shortcuts: Iterable[Shortcut]) -> str:
        return " or ".join(dict.fromkeys(key(k) for k in shortcuts))  # without repeats

    rows = [
            ("Arrow keys", "Scroll"),
            ("Page Up / Down", "Scroll a page"),
            ("Space", "Hold and drag to pan"),
            ("Esc", "Cancel multi-step operation"),
            (keys(SC_ZOOM_IN), "Zoom in"),
            (keys(SC_ZOOM_OUT), "Zoom out"),
            (key(SC_FIT), "Fit the image to window")]
    rows += [(key(k.shortcut), k.open_title) for k in OPEN_KINDS]
    rows += [
            (key(SC_SAVE), "Save"),
            (key(SC_SAVE_AS), "Save As"),
            (key(SC_CLOSE), "Close"),
            (key(SC_QUIT), "Quit")]
    return rows
