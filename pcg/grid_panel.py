"""The small panel in the top right corner of the view that is shown while grid tangents are marked: what
to do, the controls of the tangent gauge as a table, how many points there are so far, and Cancel, Done and Accept
buttons. It is a child of the view itself (not of its viewport, which Qt scrolls together with its children when the
picture is panned or zoomed, taking the panel away) and not a window, so it never takes the keyboard from the view (Esc
and Enter keep working); its buttons don't take focus either. It follows the view's size changes.

Look: a frame and title band in the marker blue, so it stands out from the picture. The buttons are the system's own,
with Accept as the default button (what Enter does). The table has the columns Slide and Turn (the heads are the
buttons that choose which one the mouse drives) and the rows Panel (step buttons), Keys and Mouse."""
from __future__ import annotations

import sys
from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
        QApplication,
        QButtonGroup,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QVBoxLayout,
        QWidget)

from .style import MARKER_COLOR

if TYPE_CHECKING:
    from .graph_view import GraphView

ENGAGE_KEY = "\u2318" if sys.platform == "darwin" else "Ctrl"  # held to let the mouse drive the gauge (Cmd on a Mac)
MARK = "mark"  # the kinds of session the panel is shown for
ADD = "add"
MOVE = "move"
PANEL_TITLES = {
        MARK: "Load line grid tangent selection",
        ADD: "Add grid tangent",
        MOVE: "Move grid tangent"}
PANEL_HELPS = {
        MARK: (
                "Slide and turn the long line to lie along each grid voltage curve, from left to right. "
                "Cancel discards the points; Done keeps them."),
        ADD: (
                "Slide and turn the long line to lie along the grid voltage curve, then accept and enter its "
                "grid voltage."),
        MOVE: "Slide and turn the long line to lie along the grid voltage curve at the new place, then accept."}
PANEL_NOTES = {
        MARK: (
                "Tab or right-click: Slide / Turn. Shift: 10 times as much.\n"
                f"Accept: click, Enter or Accept. Done: {ENGAGE_KEY} + Enter."),
        ADD: "Tab or right-click: Slide / Turn. Shift: 10 times as much.\nAccept: click, Enter or Accept.",
        MOVE: "Tab or right-click: Slide / Turn. Shift: 10 times as much.\nAccept: click, Enter or Accept."}
# The table's columns: (head, control it chooses, step buttons (glyph, kind, direction), keys)
STEP_COLUMNS = [
        ("Slide", "slide", [("\u25c0", "slide", -1), ("\u25b6", "slide", 1)], "\u2190 \u2192"),
        ("Turn", "rotate", [("\u21ba", "rotate", 1), ("\u21bb", "rotate", -1)], "\u2191 \u2193")]
MOUSE_TEXT = f"hold {ENGAGE_KEY}, move the pointer"
PANEL_MARGIN = 12  # pixels from the top and right edges of the view
PANEL_WIDTH = 320
ACCENT = MARKER_COLOR.name()  # "#0078ff"
PANEL_STYLE = (
        f"QFrame#gridPanel {{ background-color: #fbfdff; border: 2px solid {ACCENT}; }}"
        f"QLabel#title {{ background-color: {ACCENT}; color: white; font-weight: bold; padding: 5px 8px; }}"
        "QLabel#help { color: #222222; }"
        "QLabel#keys { color: #555555; font-size: 11px; }"
        "QLabel#rowhead { color: #555555; }"
        f"QPushButton#head {{ border: 1px solid {ACCENT}; padding: 3px 6px; background: white; color: #222222; }}"
        f"QPushButton#head:checked {{ background-color: {ACCENT}; color: white; font-weight: bold; }}"
        "QLabel#count { color: #222222; font-weight: bold; }")


def points_text(count: int) -> str:
    return f"Points marked: {count}"


class GridPanel(QFrame):
    def __init__(
            self,
            view: GraphView,
            on_cancel: Callable[[], None],
            on_done: Callable[[], None],
            on_accept: Callable[[], None],
            on_step: Callable[[str, int, bool], None],
            on_control: Callable[[str], None]) -> None:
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
        self._title = QLabel(PANEL_TITLES[MARK])
        self._title.setObjectName("title")
        self._title.setWordWrap(True)
        outer.addWidget(self._title)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        self._help = QLabel(PANEL_HELPS[MARK])
        self._help.setObjectName("help")
        self._help.setWordWrap(True)
        layout.addWidget(self._help)
        layout.addLayout(self._table(on_step=on_step, on_control=on_control))
        self._notes = QLabel(PANEL_NOTES[MARK])
        self._notes.setObjectName("keys")
        self._notes.setWordWrap(True)
        layout.addWidget(self._notes)
        self._count = QLabel(points_text(0))
        self._count.setObjectName("count")
        layout.addWidget(self._count)
        row = QHBoxLayout()
        row.addStretch(1)
        for text, slot, name in (
                ("Cancel", on_cancel, "cancel"),
                ("Done", on_done, "done"),
                ("Accept", on_accept, "accept")):
            button = QPushButton(text)
            button.setObjectName(name)
            button.setDefault(name == "accept")  # (Enter does it: the system draws the default button highlighted)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the keyboard stays with the view
            button.clicked.connect(lambda _checked=False, s=slot: s())
            row.addWidget(button)
            if name == "done":
                self._done = button

        layout.addLayout(row)
        outer.addWidget(body)
        self.hide()

    def _table(
            self,
            on_step: Callable[[str, int, bool], None],
            on_control: Callable[[str], None]) -> QGridLayout:
        """The Slide / Turn table: the heads (which control the mouse drives), then the rows Panel, Keys, Mouse."""
        table = QGridLayout()
        table.setHorizontalSpacing(10)
        self._heads: dict[str, QPushButton] = {}
        group = QButtonGroup(self)
        for column, (head, control, buttons, keys) in enumerate(STEP_COLUMNS, start=1):
            button = QPushButton(head)
            button.setObjectName("head")
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _checked=False, c=control: on_control(c))
            group.addButton(button)
            self._heads[control] = button
            table.addWidget(button, 0, column)
            steps = QHBoxLayout()
            for glyph, kind, direction in buttons:
                step = QPushButton(glyph)
                step.setFixedWidth(34)
                step.setAutoRepeat(True)  # held down, it keeps stepping
                step.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                step.clicked.connect(lambda _checked=False, k=kind, d=direction: on_step(k, d, self._shift_held()))
                steps.addWidget(step)

            steps.addStretch(1)
            table.addLayout(steps, 1, column)
            table.addWidget(QLabel(keys), 2, column)

        for row, name in enumerate(("Panel", "Keys", "Mouse"), start=1):
            label = QLabel(name)
            label.setObjectName("rowhead")
            table.addWidget(label, row, 0)

        mouse = QLabel(MOUSE_TEXT)
        mouse.setWordWrap(True)
        table.addWidget(mouse, 3, 1, 1, 2)
        return table

    def set_control(self, control: str) -> None:
        """Show which control the mouse drives (the head of its column is pressed)."""
        self._heads[control].setChecked(True)

    @staticmethod
    def _shift_held() -> bool:
        return bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)

    def show_panel(self, count: int, kind: str) -> None:
        """Show the panel for a session of this kind (MARK, ADD or MOVE): its texts and buttons differ (adding or
        moving one grid tangent has only Cancel and Accept, and no count)."""
        self._title.setText(PANEL_TITLES[kind])
        self._help.setText(PANEL_HELPS[kind])
        self._notes.setText(PANEL_NOTES[kind])
        self._done.setVisible(kind == MARK)
        self._count.setVisible(kind == MARK)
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
