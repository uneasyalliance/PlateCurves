"""The names of the three modes of the application (see modes.py)."""
from enum import Enum


class ModeId(Enum):
    """Which mode the application is in: what it is currently doing with the loaded document.

    EMPTY       No file loaded or displayed. Any of the 3 file types may be opened.
                Opening a graphics file -> TEMPLATE;
                opening a template or a load line file -> LOAD_LINE.
    TEMPLATE    Working on a template. Both the "Template" menu (axes, max power curve)
                and the "Load Line" menu are present; choosing "Draw DC Load Line"
                (available once axes are defined) -> LOAD_LINE.
    LOAD_LINE   Working on the DC load line. Only the "Load Line" menu is present.
    """

    EMPTY = "Empty"
    TEMPLATE = "Template"
    LOAD_LINE = "LoadLine"
