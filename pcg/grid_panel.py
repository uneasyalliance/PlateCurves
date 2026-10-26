"""The small panel in the top right corner of the view that is shown while grid tangents are marked: what
to do, the controls of the tangent gauge as a table, how many points there are so far, and Cancel, Done and Accept
buttons. It is a child of the view itself (not of its viewport, which Qt scrolls together with its children when the
picture is panned or zoomed, taking the panel away) and not a window, so it never takes the keyboard from the view (Esc
and Enter keep working); its buttons don't take focus either. It follows the view's size changes.

Look: a frame and title band in the marker blue, so it stands out from the picture. The buttons are the system's own,
with Accept as the default button (what Enter does); Accept is disabled while something keeps the gauge from being
accepted, and the reason is written above the buttons. The table has the columns Slide and Turn and the rows Panel
(step buttons), Keys and Mouse."""
from __future__ import annotations

import sys
from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
        QApplication,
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

COMMAND_KEY = "\u2318" if sys.platform == "darwin" else "Ctrl"  # (Cmd on a Mac)
MARK = "mark"  # the kinds of session the panel is shown for
ADD = "add"
MOVE = "move"
PANEL_TITLES = {
        MARK: "Load line grid tangent selection",
        ADD: "Add grid tangent",
        MOVE: "Move grid tangent"}
PANEL_HELPS = {
        MARK: (
                "Pin the long line on the load line and turn it to lie along each grid voltage curve, from left to "
                "right. Cancel discards the points; Done keeps them."),
        ADD: (
                "Pin the long line on the load line and turn it to lie along the grid voltage curve, then accept "
                "and enter its grid voltage."),
        MOVE: "Pin the long line at the new place and turn it to lie along the grid voltage curve, then accept."}
PANEL_NOTES = {
        MARK: (
                "Shift: 10 times as much.\n"
                f"Accept: Enter or Accept. Done: {COMMAND_KEY} + Enter."),
        ADD: "Shift: 10 times as much.\nAccept: Enter or Accept.",
        MOVE: "Shift: 10 times as much.\nAccept: Enter or Accept."}
# The table's columns: (head, step buttons (glyph, kind, direction), keys, mouse)
STEP_COLUMNS = [
        ("Slide", [("\u25c0", "slide", -1), ("\u25b6", "slide", 1)], "\u2190 \u2192", "click or drag"),
        ("Turn", [("\u21ba", "rotate", 1), ("\u21bb", "rotate", -1)], "\u2191 \u2193", "hold Space, scroll")]
PANEL_MARGIN = 12  # pixels from the top and right edges of the view
PANEL_WIDTH = 320
ACCENT = MARKER_COLOR.name()  # "#0078ff"
PANEL_STYLE = (
        f"QFrame#gridPanel {{ background-color: #fbfdff; border: 2px solid {ACCENT}; }}"
        f"QLabel#title {{ background-color: {ACCENT}; color: white; font-weight: bold; padding: 5px 8px; }}"
        "QLabel#help { color: #222222; }"
        "QLabel#keys { color: #555555; font-size: 11px; }"
        "QLabel#rowhead { color: #555555; }"
        "QLabel#column { color: #222222; font-weight: bold; }"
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
            on_step: Callable[[str, int, bool], None]) -> None:
        super().__init__(view)
        self._view = view
        self.setFocusProxy(view)  # whatever would take the keyboard here passes it to the view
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
        self._body = body
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 8, 8, 8)
        self._help = QLabel(PANEL_HELPS[MARK])
        self._help.setObjectName("help")
        self._help.setWordWrap(True)
        layout.addWidget(self._help)
        layout.addLayout(self._table(on_step=on_step))
        self._problem = QLabel()
        self._problem.setWordWrap(True)
        self._problem.hide()
        layout.addWidget(self._problem)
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
            button.setFocusProxy(view)
            button.clicked.connect(lambda _checked=False, s=slot: self._pressed(s))
            row.addWidget(button)
            if name == "done":
                self._done = button
            elif name == "accept":
                self._accept = button

        layout.addLayout(row)
        outer.addWidget(body)
        self.hide()

    def _table(self, on_step: Callable[[str, int, bool], None]) -> QGridLayout:
        """The Slide / Turn table: the heads, then the rows Panel, Keys and Mouse."""
        table = QGridLayout()
        table.setHorizontalSpacing(10)
        for column, (
                head,
                buttons,
                keys,
                mouse) in enumerate(STEP_COLUMNS, start=1):
            heading = QLabel(head)
            heading.setObjectName("column")
            table.addWidget(heading, 0, column)
            steps = QHBoxLayout()
            for glyph, kind, direction in buttons:
                step = QPushButton(glyph)
                step.setFixedWidth(34)
                step.setAutoRepeat(True)  # held down, it keeps stepping
                step.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                step.setFocusProxy(self._view)
                step.clicked.connect(
                    lambda _checked=False, k=kind, d=direction: self._pressed(on_step, k, d, self._shift_held()))
                steps.addWidget(step)

            steps.addStretch(1)
            table.addLayout(steps, 1, column)
            table.addWidget(QLabel(keys), 2, column)
            table.addWidget(QLabel(mouse), 3, column)

        for row, name in enumerate(("Panel", "Keys", "Mouse"), start=1):
            label = QLabel(name)
            label.setObjectName("rowhead")
            table.addWidget(label, row, 0)

        return table

    def set_problem(self, text: str | None, hint: bool) -> None:
        """Write what keeps the gauge from being accepted above the buttons (orange for a hint, red for a real problem)
        and disable Accept; with None the text goes and Accept works."""
        self._accept.setEnabled(text is None)
        self._problem.setVisible(text is not None)
        if text is not None:
            color = "#b35c00" if hint else "#c00000"
            self._problem.setStyleSheet(f"color: {color}; font-weight: bold;")
            self._problem.setText(text)

        if self.isVisible():
            self.place()

    def _pressed(self, action: Callable[..., None], *args: object) -> None:
        """A button was pressed: do its action, and keep the keyboard with the view (the buttons never take it)."""
        action(*args)
        self._view.focus_view()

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
        inner = self._body.layout()
        assert inner is not None
        inner.invalidate()  # (a text shown or hidden changes the sizes the layouts remembered)
        inner.activate()
        layout.invalidate()
        layout.activate()
        self.resize(PANEL_WIDTH, layout.totalHeightForWidth(PANEL_WIDTH))
        area = self._view.viewport().geometry()  # (in the view's coordinates: beside any scroll bar)
        self.move(max(area.left(), area.right() + 1 - self.width() - PANEL_MARGIN), area.top() + PANEL_MARGIN)
