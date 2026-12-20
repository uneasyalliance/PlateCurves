#
#  level_dialog.py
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

"""The popup for the distortion test level: four boxes (the input's peak and RMS at the left, the output's at the
right). The user types a level in any one of them and the others show what it comes to."""
from collections.abc import Callable
from typing import NamedTuple

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QGridLayout, QLabel, QWidget

from .. import strings as STR
from ..core.signal_level import SignalLevel
from ..presentation.distortion_data import LevelBoxes, level_in_box
from .dialogs import add_footer, new_popup, number_edit, number_in
from .style import warning_style

BOX_WIDTH = 100  # pixels: the least width of a box
WARNING_LINES = 3  # the lines of room the warning under the boxes has (so the popup doesn't jump)


class _LostFocus(QObject):
    """Calls `on_lost_focus(index)` when the box `index` loses the keyboard focus."""

    def __init__(self, on_lost_focus: Callable[[int], None], parent: QObject) -> None:
        super().__init__(parent)  # RI#38: owned by the popup, so it goes with it
        self._on_lost_focus = on_lost_focus
        self.index_of: dict[QObject, int] = {}

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.FocusOut and watched in self.index_of:
            self._on_lost_focus(self.index_of[watched])

        return False


class LevelAnswer(NamedTuple):
    """What ask_signal_level returns."""
    level: SignalLevel | None  # None: "Remove level" was chosen


def ask_signal_level(
        parent: QWidget,
        title: str,
        note: str,
        start: SignalLevel | None,
        describe: Callable[[SignalLevel], LevelBoxes]) -> LevelAnswer | None:
    """Modal popup with four boxes: input peak and RMS (left column), output peak and RMS (right column). The box
    edited last is THE box: the others show what its number comes to (`describe(level)` gives their texts and a
    warning, shown in red, for a level beyond the swing limits: it can be set anyway); all stay enabled, so any of them
    can be edited next. They come back to their starting texts when the box is cleared or changed back. The boxes
    start with the texts of the level `start` in use (None: empty). OK is refused while no box holds a number above
    zero (unchanged, it returns `start`). If there is a `start`, a second button "Remove level" accepts with no level.
    Returns None if the user cancels."""

    def current_entry() -> SignalLevel | None:
        """The level now chosen: the one entered, or `start` while nothing is changed (None: none)."""
        index = state["changed"]
        if index is None:
            return start

        value = number_in(edits[index])
        if value is None or value <= 0:
            return None

        return level_in_box(index=index, value=value)

    def show_texts(texts: tuple[str, str, str, str]) -> None:
        state["updating"] = True
        for index, edit in enumerate(edits):
            if index not in (state["changed"], state["last"]) and edit.text() != texts[index]:
                edit.setText(texts[index])
        state["updating"] = False

    def refresh() -> None:
        entered = current_entry()
        if entered is None:
            show_texts(start_boxes.texts)
            shown.setText("")
        else:
            boxes = start_boxes if state["changed"] is None else describe(entered)
            show_texts(boxes.texts)
            shown.setText(boxes.warning)
        ok_button.setEnabled(entered is not None)

    def edited(index: int, text: str) -> None:
        if state["updating"]:
            return

        state["last"] = index  # (the box being edited keeps what is entered, whatever the others show)
        if not text.strip() or text.strip() == start_boxes.texts[index]:
            state["changed"] = None  # (cleared, or changed back to the level in use: the others come back)
        else:
            state["changed"] = index  # (the box edited last is the one the others are calculated from)
        refresh()

    def focus_lost(index: int) -> None:
        """A box lost the focus: if it was the one being edited, it shows what the level gives like the others (a
        box that was cleared is filled in again)."""
        if state["last"] == index:
            state["last"] = None
            refresh()

    def on_accept() -> None:
        entered = current_entry()
        if ok_button.isEnabled() and entered is not None:  # (the Enter key gets here too)
            answers.append(LevelAnswer(level=entered))
            dlg.accept()

    def on_remove() -> None:
        answers.append(LevelAnswer(level=None))
        dlg.accept()

    if start is not None:
        start_boxes = describe(start)
    else:
        start_boxes = LevelBoxes(texts=("", "", "", ""), warning="")

    state: dict[str, int | bool | None] = {
            "changed": None,  # the box the others are calculated from (None: none edited, or back to the level in use)
            "last": None,  # the box being edited now: it keeps what is entered until focus leaves it
            "updating": False}  # True while the other boxes are being filled in (their edits are not user input)
    dlg, form = new_popup(parent=parent, title=title, note=note)
    grid = QGridLayout()
    for column, heading in enumerate((STR.DIST_SIDE_INPUT, STR.DIST_SIDE_OUTPUT), 1):
        grid.addWidget(QLabel(heading), 0, column, Qt.AlignmentFlag.AlignHCenter)
    for row, kind in enumerate((STR.DIST_KIND_PEAK, STR.DIST_KIND_RMS), 1):
        grid.addWidget(QLabel(STR.DIST_ROW_LABEL.format(kind=kind, unit=STR.UNIT_VOLT)), row, 0)
    edits = []
    for index in range(4):  # input peak, input RMS, output peak, output RMS
        edit = number_edit(start_boxes.texts[index])
        edit.setMinimumWidth(BOX_WIDTH)
        grid.addWidget(edit, 1 + index % 2, 1 + index // 2)
        edits.append(edit)
    form.addRow(grid)
    shown = QLabel("")
    shown.setWordWrap(True)
    shown.setStyleSheet(warning_style(shown))  # RI#38
    shown.setMinimumHeight(WARNING_LINES * shown.fontMetrics().height())
    form.addRow(shown)
    buttons, _warning = add_footer(dlg=dlg, form=form, with_warning=False)
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
    if start is not None:
        remove_button = buttons.addButton(STR.DIST_REMOVE_BUTTON, QDialogButtonBox.ButtonRole.ActionRole)
        remove_button.clicked.connect(on_remove)

    answers: list[LevelAnswer] = []
    watcher = _LostFocus(on_lost_focus=focus_lost, parent=dlg)
    for number, edit in enumerate(edits):
        edit.textChanged.connect(lambda text, n=number: edited(index=n, text=text))
        watcher.index_of[edit] = number
        edit.installEventFilter(watcher)
    buttons.accepted.connect(on_accept)
    refresh()
    edits[0].setFocus()
    edits[0].selectAll()
    if dlg.exec() == QDialog.DialogCode.Accepted and answers:
        return answers[0]

    return None
