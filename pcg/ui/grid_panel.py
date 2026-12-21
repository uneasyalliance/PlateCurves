#
#  grid_panel.py
#  Copyright (C) John Fetkovich 2026
#
#  This file is part of Plate Curve Grapher.
#
#  Plate Curve Grapher is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  Plate Curve Grapher is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with Plate Curve Grapher. If not, see <http://www.gnu.org/licenses/>.
#

"""The panel that is shown in the instructions section of the side panel while grid tangents are marked: what
to do, the controls of the tangent gauge as a table, how many points there are so far, and Cancel, Done and Accept
buttons. It is not a window, and its buttons don't take focus, so it never takes the keyboard from the view (Esc
and Enter keep working).

Look: no frame or title (it sits on the instructions section's background). The buttons are the system's own,
with Accept as the default button (what Enter does); Accept is always enabled (a popup explains a problem). The
table has the columns Slide and Turn and the rows Panel (step buttons), Keys and Mouse."""
from __future__ import annotations

import sys
from collections.abc import Callable
from typing import TYPE_CHECKING, NamedTuple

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

from .. import strings as STR
from ..core.activity import GridTanSessionKind
from .side_panel import INSTRUCTIONS_INNER_WIDTH

if TYPE_CHECKING:
    from .graph_view import GraphView

COMMAND_KEY = STR.U_COMMAND_KEY if sys.platform == "darwin" else STR.KEY_CTRL  # (Cmd on a Mac)


class PanelSetup(NamedTuple):
    """What the panel shows for one kind of session."""

    kind: GridTanSessionKind  # the session this is for (its index in PANEL_SETUPS; a test checks they agree)
    help: str  # the instructions at the top
    note: str  # the keys, under the step buttons

    @property
    def marking(self) -> bool:
        """Done, the count and the hint are shown (marking several tangents, not placing one)."""
        return self.kind is GridTanSessionKind.MARKING


# One per kind of session, indexed by its GridTanSessionKind (MARKING, ADDING, ADJUSTING are 0, 1, 2)
PANEL_SETUPS = [
        PanelSetup(
                kind=GridTanSessionKind.MARKING,
                help=STR.GRID_PANEL_HELP_MARK,
                note=STR.GRID_PANEL_NOTE_MARK.format(key=COMMAND_KEY)),
        PanelSetup(
                kind=GridTanSessionKind.ADDING,
                help=STR.GRID_PANEL_HELP_ADD,
                note=STR.GRID_PANEL_NOTE),
        PanelSetup(
                kind=GridTanSessionKind.ADJUSTING,
                help=STR.GRID_PANEL_HELP_ADJUST,
                note=STR.GRID_PANEL_NOTE)
        ]

STEP_WIDTH = 34  # of a step button, and of the cell for its key under it (so the keys sit under their buttons)
STEP_SPACING = 6  # between the step buttons, and between the key cells
# The table's columns: (head, step buttons (glyph, kind, direction), the key of each button, mouse)
STEP_COLUMNS = [
        ( STR.GRID_PANEL_SLIDE,
          [ (STR.U_TRIANGLE_LEFT, "slide", -1), (STR.U_TRIANGLE_RIGHT, "slide", 1) ],
          (STR.U_ARROW_LEFT, STR.U_ARROW_RIGHT),
          STR.GRID_PANEL_SLIDE_MOUSE ),
        ( STR.GRID_PANEL_TURN,
          [ (STR.U_TURN_ANTICLOCKWISE, "rotate", 1), (STR.U_TURN_CLOCKWISE, "rotate", -1) ],
          (STR.U_ARROW_UP, STR.U_ARROW_DOWN),
          STR.GRID_PANEL_TURN_MOUSE) ]
# RI#23: fixed dark text colors (reported as a dark mode problem; the panel sits in the side panel's cream section,
# which has a fixed light background, so they read well in either mode)
PANEL_STYLE = (
        "QLabel#help { color: #222222; }"
        "QLabel#keys { color: #555555; font-size: 11px; }"
        "QLabel#rowhead { color: #555555; }"
        "QLabel#column { color: #222222; font-weight: bold; }"
        "QLabel#count { color: #222222; font-weight: bold; }")


def _nothing() -> None:
    """What a button does before a tool has bound the panel."""


def _no_step(kind: str, direction: int, fast: bool) -> None:
    """What a step button does before a tool has bound the panel."""


# Panel for instructions and controls to adjust grid tangents on a load line
class GridTangentPanel(QFrame):
    def __init__(self, parent: QWidget, view: GraphView, set_height: Callable[[int], None]) -> None:
        super().__init__(parent)
        self._view = view
        self._set_height = set_height  # tells the side panel how tall the panel is for the session it is shown for
        self._heights: list[int | None] = [None] * len(PANEL_SETUPS)  # measured at first use, by kind (PANEL_SETUPS)
        # what the buttons do: set by `bind` for the tool that uses the panel (one panel serves every GridTool)
        self._on_cancel: Callable[[], None] = _nothing
        self._on_done: Callable[[], None] = _nothing
        self._on_accept: Callable[[], None] = _nothing
        self._on_step: Callable[[str, int, bool], None] = _no_step
        self.setFocusProxy(view)  # whatever would take the keyboard here passes it to the view
        self.setStyleSheet(PANEL_STYLE)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        body = QWidget()
        self._body = body

        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)

        self._help = QLabel(PANEL_SETUPS[GridTanSessionKind.MARKING].help)
        self._help.setObjectName("help")
        self._help.setWordWrap(True)
        layout.addWidget(self._help)

        steps_and_notes = QVBoxLayout()  # (the notes sit close under the table)
        steps_and_notes.setSpacing(0)
        steps_and_notes.addLayout(self._movement_table())

        self._notes = QLabel(PANEL_SETUPS[GridTanSessionKind.MARKING].note)
        self._notes.setObjectName("keys")
        self._notes.setWordWrap(True)
        self._notes.setContentsMargins(0, 2, 0, 0)
        steps_and_notes.addWidget(self._notes)
        layout.addLayout(steps_and_notes)

        count_and_hint = QVBoxLayout()  # (the hint sits right under the count)
        count_and_hint.setSpacing(0)

        self._count = QLabel(STR.GRID_PANEL_TANGENTS.format(count=0))
        self._count.setObjectName("count")
        count_and_hint.addWidget(self._count)

        self._hint = QLabel("")  # what Done will do with the line now on the graph
        self._hint.setObjectName("keys")
        self._hint.setWordWrap(True)
        count_and_hint.addWidget(self._hint)

        layout.addLayout(count_and_hint)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        for caption, slot, name in (
                (STR.BTN_CANCEL, lambda: self._on_cancel(), "cancel"),
                (STR.BTN_DONE, lambda: self._on_done(), "done"),
                (STR.BTN_ACCEPT, lambda: self._on_accept(), "accept")):
            button = QPushButton(caption)
            button.setObjectName(name)
            button.setDefault(name == "accept")  # (Enter does it: the system draws the default button highlighted)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the keyboard stays with the view
            button.setFocusProxy(view)
            button.clicked.connect(lambda _checked=False, s=slot: self._pressed(s))
            btn_row.addWidget(button)
            if name == "cancel":
                self._cancel = button
            elif name == "done":
                self._done = button
            elif name == "accept":
                self._accept = button
        layout.addLayout(btn_row)

        outer.addWidget(body)
        self.hide()

    def _movement_table(self) -> QGridLayout:
        """The movement table (Slide and Turn columns): the heads, the buttons, then the rows Keys and Mouse."""
        table = QGridLayout()
        table.setHorizontalSpacing(10)
        table.setVerticalSpacing(0)  # (the rows sit close: the panel has to be short)
        for column, (
                head,
                buttons,
                keys,
                mouse) in enumerate(STEP_COLUMNS, start=1):

            heading = QLabel(head)
            heading.setObjectName("column")
            table.addWidget(heading, 0, column)

            steps = QHBoxLayout()
            steps.setSpacing(STEP_SPACING)
            for glyph, kind, direction in buttons:
                step = QPushButton(glyph)
                step.setFixedWidth(STEP_WIDTH)
                step.setAutoRepeat(True)  # held down, it keeps stepping
                step.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                step.setFocusProxy(self._view)
                step.clicked.connect(
                    lambda _checked=False, k=kind, d=direction: self._pressed(
                            lambda *args: self._on_step(*args),
                            k,
                            d,
                            self._shift_held()))
                steps.addWidget(step)

            steps.addStretch(1)
            table.addLayout(steps, 1, column)

            key_cells = QHBoxLayout()
            key_cells.setSpacing(STEP_SPACING)
            for key in keys:
                cell = QLabel(key)
                cell.setFixedWidth(STEP_WIDTH)
                cell.setAlignment(Qt.AlignmentFlag.AlignCenter)
                key_cells.addWidget(cell)
            key_cells.addStretch(1)

            table.addLayout(key_cells, 2, column)
            table.addWidget(QLabel(mouse), 3, column)

        for row, name in enumerate((STR.GRID_PANEL_ROW_KEYS, STR.MOUSE), start=2):  # (the buttons row has no head)
            label = QLabel(name)
            label.setObjectName("rowhead")
            table.addWidget(label, row, 0)

        return table

    def bind(
            self,
            on_cancel: Callable[[], None],
            on_done: Callable[[], None],
            on_accept: Callable[[], None],
            on_step: Callable[[str, int, bool], None]) -> None:
        """Make the buttons act for this tool (the panel is made once, by the window; each GridTool binds it)."""
        self._on_cancel = on_cancel
        self._on_done = on_done
        self._on_accept = on_accept
        self._on_step = on_step

    def _height_for(self, kind: GridTanSessionKind) -> int:
        """The height the panel needs for this kind of session at the width it gets (the setup's texts and buttons
        are already in place). Marking is measured with the longest hint under Done and the widest count, since both
        change while it runs (the texts are put back afterwards). Measured once for each kind, then remembered."""
        # Remembering the height is safe because it depends only on things that do not change while the program runs:
        # the kind's texts and buttons (fixed at start-up: the strings, the terms file and `PANEL_SETUPS`), the width
        # (`INSTRUCTIONS_INNER_WIDTH`, the side panel's fixed width), the panel's style sheet, and the longest hint and
        # widest count for marking (the only texts that change during a session, and they are measured at their
        # longest). Each window has its own panel and cache. It would go stale if the language, the terms, the
        # application font or the side panel's width could be changed while running; none can today.
        height = self._heights[kind]
        if height is not None:
            return height

        saved = (self._hint.text(), self._count.text())
        if PANEL_SETUPS[kind].marking:
            longest = max((STR.GRID_HINT_DONE_PLACES, STR.GRID_HINT_DONE_SKIPS, STR.GRID_HINT_DONE_NEEDS), key=len)
            self._hint.setText(STR.GRID_PANEL_HINT.format(hint=longest, requirement=STR.GRID_PANEL_REQUIREMENT))
            self._count.setText(STR.GRID_PANEL_TANGENTS.format(count=99))

        layout = self.layout()
        assert layout is not None
        height = int(layout.totalHeightForWidth(INSTRUCTIONS_INNER_WIDTH))
        self._hint.setText(saved[0])
        self._count.setText(saved[1])
        self._heights[kind] = height

        return height

    def _pressed(self, action: Callable[..., None], *args: object) -> None:
        """A button was pressed: do its action, and keep the keyboard with the view (the buttons never take it)."""
        action(*args)
        self._view.focus_view()

    @staticmethod
    def _shift_held() -> bool:
        return bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)

    def show_panel(self, kind: GridTanSessionKind) -> None:
        """Show the panel for this kind of session (MARKING, ADDING or ADJUSTING; `PANEL_SETUPS`): its texts and
        buttons differ (adding or moving one grid tangent has only Cancel and Accept, and no count or hint; marking has
        Done too, enabled by `set_done_button`). The count starts at 0. Cancel is always enabled."""
        setup = PANEL_SETUPS[kind]
        self._help.setText(setup.help)
        self._notes.setText(setup.note)
        self._done.setVisible(setup.marking)
        self._count.setVisible(setup.marking)
        self._hint.setVisible(setup.marking)
        self._cancel.setEnabled(True)
        self._done.setEnabled(False)
        self.set_tangent_count(0)
        self._set_height(self._height_for(kind))  # (before the show: the side panel fits its section when it shows)
        self.show()

    def hide_panel(self) -> None:
        self.hide()

    def set_tangent_count(self, tangent_count: int) -> None:
        self._count.setText(STR.GRID_PANEL_TANGENTS.format(count=tangent_count))

    def set_done_button(self, enabled: bool, hint: str) -> None:
        """Done is on or off (it needs 2 points, counting the line if it was adjusted), and `hint` says what it will do
        with the line; the rule for the calculations is written under it."""
        self._done.setEnabled(enabled)
        self._hint.setText(STR.GRID_PANEL_HINT.format(hint=hint, requirement=STR.GRID_PANEL_REQUIREMENT))
