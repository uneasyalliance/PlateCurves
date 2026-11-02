"""The visibility panel: it takes the place of the side panel's readout and instructions while the visibility is
edited (see visibility_tool.py). Plain checkboxes, indented by what they belong to (a label is below its line), in a
scroll area, with OK and Cancel pinned below. A group's box is checked, empty or partly checked; a click on it sets
everything in the group (a partly checked group becomes checked). The panel may take the keyboard (Tab moves between
the boxes, Space toggles one); Esc is Cancel and Enter is OK wherever the keyboard is."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QKeyEvent
from PySide6.QtWidgets import (
        QCheckBox,
        QFrame,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QScrollArea,
        QVBoxLayout,
        QWidget)

from .. import strings as STR
from ..presentation.visibility_items import Check, Group, Leaf, VisibilityModel, rows

if TYPE_CHECKING:
    from .graph_view import GraphView
    from .side_panel import SidePanel

INDENT = 18  # pixels for each level of indentation
MARGIN = 8
CHECK_STATES = {
        Check.ON: Qt.CheckState.Checked,
        Check.OFF: Qt.CheckState.Unchecked,
        Check.PARTIAL: Qt.CheckState.PartiallyChecked}


class VisibilityPanel(QFrame):
    def __init__(
            self,
            side: SidePanel,
            view: GraphView,
            model: VisibilityModel,
            on_change: Callable[[], None],
            on_ok: Callable[[], None],
            on_cancel: Callable[[], None]) -> None:
        super().__init__(side)
        self._side = side
        self._view = view
        self.model = model
        self._on_change = on_change
        self._on_ok = on_ok
        self._on_cancel = on_cancel
        self.boxes: list[tuple[QCheckBox, Leaf | Group]] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        title = QLabel(STR.VISIBILITY_TITLE)
        bold = QFont(title.font())
        bold.setBold(True)
        title.setFont(bold)
        outer.addWidget(title)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(
                MARGIN,
                MARGIN,
                MARGIN,
                MARGIN)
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
            self.boxes.append((box, row.node))
        column.addStretch(1)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        area.setWidget(body)
        outer.addWidget(area, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.ok_button = QPushButton(STR.BTN_OK)
        self.ok_button.setObjectName("ok")
        self.cancel_button = QPushButton(STR.BTN_CANCEL)
        self.cancel_button.setObjectName("cancel")
        for button, slot in ((self.ok_button, on_ok), (self.cancel_button, on_cancel)):
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # (Esc and Enter do their work; Tab visits the boxes)
            button.clicked.connect(lambda checked=False, slot=slot: slot())
            buttons.addWidget(button)
        outer.addLayout(buttons)
        self._refresh()
        side.set_page(self)
        first = next((box for box, node in self.boxes if isinstance(node, Leaf) and box.isEnabled()), None)
        if first is not None:
            first.setFocus()

    def _refresh(self) -> None:
        """Show the model's states in the boxes."""
        model = self.model
        for box, node in self.boxes:
            box.blockSignals(True)
            if isinstance(node, Leaf):
                box.setCheckState(Qt.CheckState.Checked if model.displayed(node.key) else Qt.CheckState.Unchecked)
                box.setEnabled(model.enabled(node.key))
            else:
                box.setCheckState(CHECK_STATES[model.check(node)])
                box.setEnabled(any(leaf.settable for leaf in _leaves(node)))
            box.blockSignals(False)

    def _clicked(self, node: Leaf | Group, checked: bool) -> None:
        if isinstance(node, Leaf):
            self.model.set_leaf(key=node.key, shown=checked)
        else:
            self.model.set_group(group=node, shown=self.model.check(node) is not Check.ON)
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

    def dismiss(self) -> None:
        """Take the panel away: the readout and the instructions come back."""
        self._side.set_page(None)
        self.deleteLater()


def _leaves(group: Group) -> list[Leaf]:
    return [child for child in group.children if isinstance(child, Leaf)]
