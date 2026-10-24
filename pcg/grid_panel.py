"""The small panel in the top right corner of the view that is shown while grid voltage crossings are marked: what
to do, how many points there are so far, and Cancel and Done buttons. It is a child of the view itself (not of its
viewport, which Qt scrolls together with its children when the picture is panned or zoomed, taking the panel
away) and not a window, so it never takes the keyboard from the view (Esc and Enter keep working); its buttons
don't take focus either. It follows the view's size changes."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

if TYPE_CHECKING:
    from .graph_view import GraphView

PANEL_TITLE = "Load line grid voltage crossing selection"
PANEL_HELP = (
        "Click where the load line crosses each grid voltage curve, from left to right. "
        "Enter or Done keeps the points; Esc or Cancel discards them.")
PANEL_MARGIN = 12  # pixels from the top and right edges of the view
PANEL_WIDTH = 280


def points_text(count: int) -> str:
    return f"Points marked: {count}"


class GridPanel(QFrame):
    def __init__(self, view: GraphView, on_cancel: Callable[[], None], on_done: Callable[[], None]) -> None:
        super().__init__(view)
        self._view = view
        view.resized.connect(self.place)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setAutoFillBackground(True)
        self.setFixedWidth(PANEL_WIDTH)
        layout = QVBoxLayout(self)
        title = QLabel(PANEL_TITLE)
        title.setWordWrap(True)
        title.setStyleSheet("font-weight: bold;")
        layout.addWidget(title)
        help_text = QLabel(PANEL_HELP)
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self._count = QLabel(points_text(0))
        layout.addWidget(self._count)
        row = QHBoxLayout()
        row.addStretch(1)
        for text, slot in (("Cancel", on_cancel), ("Done", on_done)):
            button = QPushButton(text)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the keyboard stays with the view
            button.clicked.connect(lambda _checked=False, s=slot: s())
            row.addWidget(button)
        layout.addLayout(row)
        self.hide()

    def show_panel(self, count: int) -> None:
        self.set_count(count)
        self.place()
        self.show()
        self.raise_()

    def hide_panel(self) -> None:
        self.hide()

    def set_count(self, count: int) -> None:
        self._count.setText(points_text(count))

    def place(self) -> None:
        """Put the panel in the top right corner of the view's viewport (also called when the view is resized)."""
        self.adjustSize()
        area = self._view.viewport().geometry()  # (in the view's coordinates: beside any scroll bar)
        self.move(max(area.left(), area.right() + 1 - self.width() - PANEL_MARGIN), area.top() + PANEL_MARGIN)
