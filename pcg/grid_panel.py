"""The small panel in the top right corner of the view that is shown while grid voltage crossings are marked: what
to do, how many points there are so far, and Cancel and Done buttons. It is a child of the view itself (not of its
viewport, which Qt scrolls together with its children when the picture is panned or zoomed, taking the panel
away) and not a window, so it never takes the keyboard from the view (Esc and Enter keep working); its buttons
don't take focus either. It follows the view's size changes.

Look: a frame and title band in the marker blue (the color of the tick that follows the pointer), so it stands out
from the picture; key caps (Esc, Enter) beside the buttons they stand for."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .style import MARKER_COLOR

if TYPE_CHECKING:
    from .graph_view import GraphView

PANEL_TITLE = "Load line grid voltage crossing selection"
PANEL_HELP = (
        "Click where the load line crosses each grid voltage curve, from left to right. "
        "Done keeps the points; Cancel discards them.")
PANEL_MARGIN = 12  # pixels from the top and right edges of the view
PANEL_WIDTH = 300
ACCENT = MARKER_COLOR.name()  # "#0078ff"
PANEL_STYLE = (
        f"QFrame#gridPanel {{ background-color: #fbfdff; border: 2px solid {ACCENT}; }}"
        f"QLabel#title {{ background-color: {ACCENT}; color: white; font-weight: bold; padding: 5px 8px; }}"
        "QLabel#help { color: #222222; }"
        "QLabel#count { color: #222222; font-weight: bold; }"
        "QLabel#key { background-color: #f0f0f0; color: #222222; border: 1px solid #8a8a8a;"
        " border-bottom: 3px solid #8a8a8a; border-radius: 4px; padding: 1px 6px; font-weight: bold; }"
        f"QPushButton#done {{ background-color: {ACCENT}; color: white; font-weight: bold; padding: 4px 12px; }}")


def points_text(count: int) -> str:
    return f"Points marked: {count}"


class GridPanel(QFrame):
    def __init__(self, view: GraphView, on_cancel: Callable[[], None], on_done: Callable[[], None]) -> None:
        super().__init__(view)
        self._view = view
        view.resized.connect(self.place)
        self.setObjectName("gridPanel")
        self.setAutoFillBackground(True)
        self.setFixedWidth(PANEL_WIDTH)
        self.setStyleSheet(PANEL_STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(2, 2, 2, 2)  # (inside the frame's border)
        outer.setSpacing(0)
        title = QLabel(PANEL_TITLE)
        title.setObjectName("title")
        title.setWordWrap(True)
        outer.addWidget(title)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        help_text = QLabel(PANEL_HELP)
        help_text.setObjectName("help")
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self._count = QLabel(points_text(0))
        self._count.setObjectName("count")
        layout.addWidget(self._count)
        row = QHBoxLayout()
        row.addStretch(1)
        keyed_buttons = [
                ("Esc", "Cancel", on_cancel, "cancel"),
                ("Enter", "Done", on_done, "done")]
        for key, text, slot, name in keyed_buttons:
            cap = QLabel(key)
            cap.setObjectName("key")
            row.addWidget(cap)
            button = QPushButton(text)
            button.setObjectName(name)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the keyboard stays with the view
            button.clicked.connect(lambda _checked=False, s=slot: s())
            row.addWidget(button)
            row.addSpacing(6)

        layout.addLayout(row)
        outer.addWidget(body)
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
        """Put the panel in the top right corner of the view's viewport (also called when the view is resized). Its
        height is what its wrapped texts need at this width (adjustSize alone cuts them off)."""
        layout = self.layout()
        assert layout is not None
        layout.activate()
        self.resize(PANEL_WIDTH, layout.totalHeightForWidth(PANEL_WIDTH))
        area = self._view.viewport().geometry()  # (in the view's coordinates: beside any scroll bar)
        self.move(max(area.left(), area.right() + 1 - self.width() - PANEL_MARGIN), area.top() + PANEL_MARGIN)
