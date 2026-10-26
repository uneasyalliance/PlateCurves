"""The panel to the right of the graph: a data readout (top) and instructions (bottom), two sections of equal height.

The readout shows the values worth reading off the graph (today the operating point's V and mA), or nothing. The
instructions section shows the prompt of the tool that is running (what to click, what Esc does) or, while grid
tangents are marked, the grid tangent panel. Informational messages are not here: they go to the status line."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

SIDE_PANEL_WIDTH = 340
SECTION_MARGIN = 8
READOUT_BACKGROUND = "#eef4fb"  # pale blue
INSTRUCTIONS_BACKGROUND = "#fbf6e9"  # pale warm cream
SIDE_STYLE = (
        "QScrollArea { border: 1px solid #b0b8c4; }"
        f"QScrollArea#readoutSection, QWidget#readoutBody {{ background-color: {READOUT_BACKGROUND}; }}"
        f"QScrollArea#instructionsSection, QWidget#instructionsBody {{ background-color: {INSTRUCTIONS_BACKGROUND}; }}"
        "QLabel#readout { color: #222222; font-size: 14px; }"
        "QLabel#prompt { color: #222222; }")


def _section(name: str, body: QWidget) -> QScrollArea:
    """A section: it scrolls if what it holds is taller than the room it has (the sections never ask for more room,
    so they stay the same height)."""
    area = QScrollArea()
    area.setObjectName(name + "Section")
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the keyboard stays with the graph view
    area.viewport().setFocusPolicy(Qt.FocusPolicy.NoFocus)
    body.setObjectName(name + "Body")
    area.setWidget(body)
    return area


class SidePanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedWidth(SIDE_PANEL_WIDTH)
        self.setStyleSheet(SIDE_STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(4)

        readout_body = QWidget()
        readout_layout = QVBoxLayout(readout_body)
        readout_layout.setContentsMargins(
                SECTION_MARGIN,
                SECTION_MARGIN,
                SECTION_MARGIN,
                SECTION_MARGIN)
        self._readout = QLabel()
        self._readout.setObjectName("readout")
        self._readout.setWordWrap(True)
        self._readout.setTextFormat(Qt.TextFormat.PlainText)
        self._readout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        readout_layout.addWidget(self._readout)
        readout_layout.addStretch(1)

        self._instructions_body = QWidget()
        self._instructions = QVBoxLayout(self._instructions_body)
        self._instructions.setContentsMargins(
                SECTION_MARGIN,
                SECTION_MARGIN,
                SECTION_MARGIN,
                SECTION_MARGIN)
        self._prompt = QLabel()
        self._prompt.setObjectName("prompt")
        self._prompt.setWordWrap(True)
        self._prompt.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._prompt.hide()
        self._instructions.addWidget(self._prompt)
        self._instructions.addStretch(1)

        outer.addWidget(_section("readout", readout_body), 1)  # (equal stretch: equal heights)
        outer.addWidget(_section("instructions", self._instructions_body), 1)

    # ------------------------------------------------- the data readout
    def set_readout(self, text: str | None) -> None:
        """Show these lines in the readout, or nothing (None)."""
        self._readout.setText(text or "")

    def readout(self) -> str:
        return self._readout.text()

    # ------------------------------------------------- the instructions
    def show_prompt(self, text: str) -> None:
        self._prompt.setText(text)
        self._prompt.setVisible(bool(text))

    def clear_prompt(self) -> None:
        self.show_prompt("")

    def prompt(self) -> str:
        return self._prompt.text()

    def instructions_parent(self) -> QWidget:
        """The widget a tool's panel is made with as its parent (see `add_instructions`)."""
        return self._instructions_body

    def add_instructions(self, panel: QWidget) -> None:
        """Put a tool's own panel (made with `instructions_parent()`) in the instructions section, below the prompt."""
        self._instructions.insertWidget(self._instructions.count() - 1, panel)


def with_side_panel(view: QWidget, side: SidePanel) -> QWidget:
    """The window's central widget: the graph view with the side panel to its right (the view takes any change of
    the window's width)."""
    central = QWidget()
    row = QHBoxLayout(central)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(0)
    row.addWidget(view, 1)
    row.addWidget(side)
    return central
