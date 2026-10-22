"""The three states of the application."""
from enum import Enum


class State(Enum):
    """What the application is currently doing with the loaded document.

    EMPTY           No file loaded or displayed. Any of the 3 file types may be opened.
                    Opening a graphics file -> TEMPLATE_EDIT;
                    opening a template or a load line file -> LOAD_LINE_EDIT.
    TEMPLATE_EDIT   Working on a template. Both the "Template" menu (axes, max power curve)
                    and the "Load Line" menu are present; choosing "Draw DC Load Line"
                    (available once axes are defined) -> LOAD_LINE_EDIT.
    LOAD_LINE_EDIT  Working on the DC load line. Only the "Load Line" menu is present.
    """

    EMPTY = "Empty"
    TEMPLATE_EDIT = "TemplateEdit"
    LOAD_LINE_EDIT = "LoadLineEdit"
