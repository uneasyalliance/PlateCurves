"""The small panel in the top right corner of the view that is shown while grid tangents are marked: what
to do, how many points there are so far, and Cancel and Done buttons. It is a child of the view itself (not of its
viewport, which Qt scrolls together with its children when the picture is panned or zoomed, taking the panel
away) and not a window, so it never takes the keyboard from the view (Esc and Enter keep working); its buttons
don't take focus either. It follows the view's size changes.

Look: a frame and title band in the marker blue (the color of the tick that follows the pointer), so it stands out
from the picture. The buttons are the system's own, with Done as the default button (what Enter does)."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .style import MARKER_COLOR

if TYPE_CHECKING:
    from .graph_view import GraphView

PANEL_TITLE = "Load line grid tangent selection"
PANEL_HELP = (
        "Click where the load line crosses each grid voltage curve, from left to right. "
        "Turn the long line to lie along the curve to fit it. "
        "Done keeps the points; Cancel discards them.")
PANEL_KEYS = (
        "Slide: \u2190 \u2192.  Turn: \u2191 \u2193, Option + scroll, or two-finger rotate; or hold Option and "
        "move the pointer. Shift: 10 times as much.")
STEP_BUTTONS = [
        ("Slide", "\u25c0", "slide", -1),
        ("", "\u25b6", "slide", 1),
        ("Turn", "\u21ba", "rotate", 1),
        ("", "\u21bb", "rotate", -1)]
PANEL_MARGIN = 12  # pixels from the top and right edges of the view
PANEL_WIDTH = 300
ACCENT = MARKER_COLOR.name()  # "#0078ff"
PANEL_STYLE = (
        f"QFrame#gridPanel {{ background-color: #fbfdff; border: 2px solid {ACCENT}; }}"
        f"QLabel#title {{ background-color: {ACCENT}; color: white; font-weight: bold; padding: 5px 8px; }}"
        "QLabel#help { color: #222222; }"
        "QLabel#keys { color: #555555; font-size: 11px; }"
        "QLabel#count { color: #222222; font-weight: bold; }")


def points_text(count: int) -> str:
    return f"Points marked: {count}"


class GridPanel(QFrame):
    def __init__(
            self,
            view: GraphView,
            on_cancel: Callable[[], None],
            on_done: Callable[[], None],
            on_step: Callable[[str, int, bool], None]) -> None:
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
        steps = QHBoxLayout()
        for text, glyph, kind, direction in STEP_BUTTONS:
            if text:
                steps.addSpacing(8)
                steps.addWidget(QLabel(text))

            button = QPushButton(glyph)
            button.setFixedWidth(34)
            button.setAutoRepeat(True)  # held down, it keeps stepping
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, k=kind, d=direction: on_step(k, d, self._shift_held()))
            steps.addWidget(button)

        steps.addStretch(1)
        layout.addLayout(steps)
        keys = QLabel(PANEL_KEYS)
        keys.setObjectName("keys")
        keys.setWordWrap(True)
        layout.addWidget(keys)
        self._count = QLabel(points_text(0))
        self._count.setObjectName("count")
        layout.addWidget(self._count)
        row = QHBoxLayout()
        row.addStretch(1)
        for text, slot, name in (("Cancel", on_cancel, "cancel"), ("Done", on_done, "done")):
            button = QPushButton(text)
            button.setObjectName(name)
            button.setDefault(name == "done")  # (Enter does it: the system draws the default button highlighted)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the keyboard stays with the view
            button.clicked.connect(lambda _checked=False, s=slot: s())
            row.addWidget(button)

        layout.addLayout(row)
        outer.addWidget(body)
        self.hide()

    @staticmethod
    def _shift_held() -> bool:
        return bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)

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
