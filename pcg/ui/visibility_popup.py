#
#  visibility_popup.py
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

"""The visibility popup: a small window over the side panel (not modal: the graph can still be zoomed and panned,
and shows every change at once) while the visibility is edited (see visibility_tool.py). Plain checkboxes, indented by
what they belong to (a label is below its line), in a scroll area, with OK and Cancel pinned below. Closing it with the
window's close button is Cancel. A group's box is checked, empty or partly checked; a click on it sets
everything in the group (a partly checked group becomes checked). The popup may take the keyboard (Tab moves between
the boxes, Space toggles one); Esc is Cancel and Enter is OK wherever the keyboard is."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QCloseEvent, QKeyEvent
from PySide6.QtWidgets import (
        QApplication,
        QCheckBox,
        QDialog,
        QFrame,
        QHBoxLayout,
        QPushButton,
        QScrollArea,
        QVBoxLayout,
        QWidget)

from .. import strings as STR
from ..core.aliases import GlobalPoint
from ..presentation.visibility_items import Check, Group, Leaf, VisibilityModel, leaves, rows
from .qt_points import global_point_of

if TYPE_CHECKING:
    from .main_window import MainWindow

INDENT = 18  # pixels for each level of indentation
MARGIN = 8
BUTTONS_TOP_MARGIN = 4  # pixels above OK and Cancel (the only gap: the layout spacing is 0)
BUTTON_SPACING = 8  # pixels between OK and Cancel
LIST_BOTTOM_MARGIN = 2  # pixels below the last row, inside the scroll area
ROW_SPACING = 2  # pixels between the rows of boxes (the layout default is several)
SCREEN_HEIGHT_SHARE = 0.8  # the popup is at most this much of the screen's height (the boxes scroll beyond that)
CHECK_STATES = {
        Check.ON: Qt.CheckState.Checked,
        Check.OFF: Qt.CheckState.Unchecked,
        Check.PARTIAL: Qt.CheckState.PartiallyChecked}


class VisibilityPopup(QDialog):
    def __init__(
            self,
            window: MainWindow,
            model: VisibilityModel,
            on_change: Callable[[], None],
            on_ok: Callable[[], None],
            on_cancel: Callable[[], None],
            near: GlobalPoint | None = None) -> None:
        super().__init__(window)
        self.setWindowFlag(Qt.WindowType.Tool, True)  # (stays in front of its window; hides with the app)
        self.setWindowTitle(STR.VISIBILITY_TITLE)
        self._window = window
        self._closing = False
        self._near = near  # (screen position of the right-click that opened it, or None: over the side panel)
        self._model = model
        self._on_change = on_change
        self._on_ok = on_ok
        self._on_cancel = on_cancel
        self._boxes: list[tuple[QCheckBox, Leaf | Group]] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)  # (the gap above the buttons is their own top margin)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(
                MARGIN,
                MARGIN,
                MARGIN,
                LIST_BOTTOM_MARGIN)
        column.setSpacing(ROW_SPACING)
        for row in rows(model.tree):
            box = QCheckBox(row.node.text)
            if isinstance(row.node, Group):
                box.setTristate(True)
            line = QHBoxLayout()
            line.setContentsMargins(
                    INDENT * row.depth,
                    0,
                    0,
                    0)
            line.addWidget(box)
            line.addStretch(1)
            column.addLayout(line)
            box.clicked.connect(lambda checked=False, node=row.node: self._clicked(node=node, checked=checked))
            self._boxes.append((box, row.node))
        column.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        area.setWidget(body)
        screen = QApplication.screenAt(window.pos()) or QApplication.primaryScreen()
        available = screen.availableGeometry()
        height = min(body.sizeHint().height() + 2, int(available.height() * SCREEN_HEIGHT_SHARE))
        area.setMinimumHeight(height)  # (all the rows are visible unless the screen is too small)
        area.setMinimumWidth(
                body.sizeHint().width() + 2 * area.frameWidth() + area.verticalScrollBar().sizeHint().width())
        outer.addWidget(area, 1)
        buttons = QHBoxLayout()
        buttons.setContentsMargins(
                MARGIN,
                BUTTONS_TOP_MARGIN,
                MARGIN,
                MARGIN)
        buttons.setSpacing(BUTTON_SPACING)
        buttons.addStretch(1)
        self._ok_button = QPushButton(STR.BTN_OK)
        self._ok_button.setObjectName("ok")
        self._cancel_button = QPushButton(STR.BTN_CANCEL)
        self._cancel_button.setObjectName("cancel")
        for button, slot in ((self._ok_button, on_ok), (self._cancel_button, on_cancel)):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # (Esc and Enter do their work; Tab visits the boxes)
            button.clicked.connect(lambda checked=False, slot=slot: slot())
            buttons.addWidget(button)
        outer.addLayout(buttons)
        self._refresh()
        self.adjustSize()
        self._place(available)
        self.show()
        self.raise_()
        first = next((box for box, node in self._boxes if isinstance(node, Leaf) and box.isEnabled()), None)
        if first is not None:
            first.setFocus()

    def _place(self, available: QRect) -> None:
        """Over the side panel: its left edge at the side panel's left edge and its top at the side panel's top (kept
        on the screen). The graph stays uncovered. Opened from a right-click menu: its corner at the click (kept on the
        screen)."""
        corner = self._near or global_point_of(self._window.side_panel.mapToGlobal(QPoint(0, 0)))
        x = max(available.left(), min(corner.x, available.right() - self.width()))
        y = max(available.top(), min(corner.y, available.bottom() - self.height()))
        self.move(round(x), round(y))

    def _refresh(self) -> None:
        """Show the model's states in the boxes."""
        model = self._model
        for box, node in self._boxes:
            box.blockSignals(True)
            if isinstance(node, Leaf):
                box.setCheckState(Qt.CheckState.Checked if model.displayed(node.key) else Qt.CheckState.Unchecked)
                box.setEnabled(model.enabled(node.key))
            else:
                box.setCheckState(CHECK_STATES[model.check(node)])
                # RI#25: every checkbox under the group, at any depth (All and Load lines hold only groups)
                box.setEnabled(any(leaf.settable for leaf in leaves(node)))
            box.blockSignals(False)

    def _clicked(self, node: Leaf | Group, checked: bool) -> None:
        if isinstance(node, Leaf):
            self._model.set_leaf(key=node.key, shown=checked)
        else:
            self._model.set_group(group=node, shown=self._model.check(node) is not Check.ON)
        self._refresh()
        self._on_change()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._on_cancel()
            event.accept()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._on_ok()
            event.accept()
        else:
            super().keyPressEvent(event)

    def reject(self) -> None:
        self._on_cancel()

    def closeEvent(self, event: QCloseEvent) -> None:
        """The window's close button is Cancel (the tool then dismisses the popup)."""
        if self._closing:
            event.accept()
        else:
            event.ignore()
            self._on_cancel()

    def dismiss(self) -> None:
        """Take the popup away."""
        self._closing = True
        self.close()
        self.deleteLater()
