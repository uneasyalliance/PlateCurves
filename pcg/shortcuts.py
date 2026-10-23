"""Keyboard shortcuts. Qt shows "Ctrl" as Cmd on macOS and swaps the keys itself."""
from typing import TypeAlias

from PySide6.QtGui import QKeySequence

Shortcut: TypeAlias = str | QKeySequence.StandardKey  # a key sequence as text, or one of the platform's standard keys

SC_SAVE = "Ctrl+S"
SC_SAVE_AS = "Ctrl+Shift+S"
SC_CLOSE = "Ctrl+W"
SC_QUIT = "Ctrl+Q"
SC_FIT = "Ctrl+0"
SC_ZOOM_IN: list[Shortcut] = [QKeySequence.StandardKey.ZoomIn, "Ctrl+="]  # the platform's zoom-in key, and the
SC_ZOOM_OUT: list[Shortcut] = [QKeySequence.StandardKey.ZoomOut, "Ctrl+-"]  # unshifted "=" / "-" keys as well
