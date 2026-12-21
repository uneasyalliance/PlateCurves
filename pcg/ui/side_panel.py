#
#  side_panel.py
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

"""The panel to the right of the graph: a data readout (top) and instructions (bottom). The instructions section is only
as tall as it needs: for the longest hint or prompt, and while a tool's own panel (the grid tangent panel) is showing
for that panel; the readout gets the rest.

The readout shows the values worth reading off the graph in groups: a bold heading above a table (name, value, and an
info icon beside each calculated value) for each group, or nothing. The
instructions section shows the prompt of the tool that is running (what to click, what Esc does) or, while grid
tangents are marked, the grid tangent panel; with neither it shows a hint for what to do next. Informational messages
are not here: they go to the status line."""
from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
        QFrame,
        QHBoxLayout,
        QLabel,
        QScrollArea,
        QSizePolicy,
        QVBoxLayout,
        QWidget)

from ..presentation.graph_data import Group, Groups, Info
from .info_icon import ICON_SIZE, InfoIcon
from .style import WARNING_COLOR

SIDE_PANEL_WIDTH = 340
SECTION_MARGIN = 8
SECTION_BORDER = 1  # the border of a section (see SIDE_STYLE)
OUTER_MARGIN = 4  # around the two sections
INSTRUCTIONS_INNER_WIDTH = SIDE_PANEL_WIDTH - 2 * (OUTER_MARGIN + SECTION_BORDER + SECTION_MARGIN)  # (a panel's)
INSTRUCTIONS_FRAME = 2 * (SECTION_MARGIN + SECTION_BORDER)  # the margins and borders around it, top and bottom
ROW_SPACING = 2  # between the rows of a table, and between a heading and its table
HEADING_COLOR = "#1f3a6e"  # dark blue
BACKGROUND = "#fbf6e9"  # pale warm cream (both sections)
SIDE_STYLE = (
        "QScrollArea { border: 1px solid #b0b8c4; }"
        f"QScrollArea#readoutSection, QWidget#readoutBody {{ background-color: {BACKGROUND}; }}"
        f"QScrollArea#instructionsSection, QWidget#instructionsBody {{ background-color: {BACKGROUND}; }}"
        f"QLabel#heading {{ color: {HEADING_COLOR}; font-size: 13px; }}"
        "QLabel#cell { color: #222222; font-size: 13px; }"
        "QLabel#prompt { color: #222222; }")
WARNED_STYLE = f"QLabel#cell {{ color: {WARNING_COLOR.name()}; }}"  # a row outside a limit (its own style sheet)


class RowLabels(NamedTuple):
    """The two labels of a readout row."""
    name: QLabel
    value: QLabel


class TableLabels(NamedTuple):
    """The labels of a readout group: its heading and its rows."""
    heading: QLabel
    rows: list[RowLabels]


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


class _ShowHideWatcher(QObject):
    """Calls `on_change` when the widget it is installed on is shown or hidden."""

    def __init__(self, on_change: Callable[[], None], parent: QObject) -> None:
        super().__init__(parent)  # RI#23: owned by the watched panel, so Qt deletes it with the panel
        self._on_change = on_change

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
            self._on_change()

        return False


class SidePanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._idle_height = 0  # the height of the instructions section for the longest hint or prompt
        self._panel_height = 0  # ... and while a tool's own panel is showing (set by it for each session)
        self._panels: list[QWidget] = []  # the tools' panels (see add_instructions)
        self.setFixedWidth(SIDE_PANEL_WIDTH)
        self.setStyleSheet(SIDE_STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(OUTER_MARGIN, OUTER_MARGIN, OUTER_MARGIN, OUTER_MARGIN)
        outer.setSpacing(OUTER_MARGIN)

        readout_body = QWidget()
        readout_layout = QVBoxLayout(readout_body)
        readout_layout.setContentsMargins(SECTION_MARGIN, SECTION_MARGIN, SECTION_MARGIN, SECTION_MARGIN)

        self._readout_layout = readout_layout
        self._groups: Groups = []
        self._info: Info = {}
        self._icons: list[InfoIcon] = []
        self._tables: list[TableLabels] = []
        self._warned: frozenset[str] = frozenset()  # the names of the rows shown in red

        self._instructions_body = QWidget()
        self._instructions = QVBoxLayout(self._instructions_body)
        self._instructions.setContentsMargins(SECTION_MARGIN, SECTION_MARGIN, SECTION_MARGIN, SECTION_MARGIN)

        self._prompt = QLabel()
        self._prompt.setObjectName("prompt")
        self._prompt.setWordWrap(True)
        self._prompt.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._prompt.hide()
        self._instructions.addWidget(self._prompt)

        self._hint = QLabel()  # what to do next, shown while no tool prompts for anything
        self._hint.setObjectName("prompt")
        self._hint.setWordWrap(True)
        self._hint.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._hint.hide()
        self._instructions.addWidget(self._hint)
        self._instructions.addStretch(1)

        self._outer = outer
        self._sections = [
                _section(name="readout", body=readout_body),
                _section(name="instructions", body=self._instructions_body)]
        outer.addWidget(self._sections[0], 1)  # (the readout takes all the room the instructions don't need)
        outer.addWidget(self._sections[1], 0)

    def fit_instructions(self, texts: list[str]) -> None:
        """Set the height of the instructions section for when no tool's panel is showing: just enough for the longest
        of `texts` (the hints and prompts). A tool's own panel sets its height when it is shown (`set_panel_height`)."""
        measure = QLabel(self._instructions_body)  # (like the prompt and the hint)
        measure.setObjectName("prompt")
        measure.setWordWrap(True)
        tallest = 0
        for text in texts:
            measure.setText(text)
            tallest = max(tallest, int(measure.heightForWidth(INSTRUCTIONS_INNER_WIDTH)))

        measure.deleteLater()
        self._idle_height = tallest + INSTRUCTIONS_FRAME
        self._fit()

    def set_panel_height(self, height: int) -> None:
        """The height a tool's own panel needs (at `INSTRUCTIONS_INNER_WIDTH`) for the session it is about to be shown
        for: the section gets it while the panel is showing, and never less than the idle height."""
        self._panel_height = max(height + INSTRUCTIONS_FRAME, self._idle_height)
        self._fit()

    def _fit(self) -> None:
        """The instructions section's height: for the panel of a tool if one is showing, else for the longest text."""
        showing = any(not panel.isHidden() for panel in self._panels)
        self._sections[1].setFixedHeight(self._panel_height if showing else self._idle_height)

    # ------------------------------------------------- the data readout
    def set_readout(self, groups: Groups, info: Info, warned: frozenset[str] = frozenset()) -> None:
        """Show these groups (heading, rows of (name, value)) in the readout; an empty list shows nothing. A row
        whose name is in `info` gets an info icon that shows that explanation, and one whose name is in `warned`
        (outside a limit) is red. Nothing is done if the content is the same; if only the values (or the
        explanations) differ, the existing labels are changed in place (no flicker while the operating point is
        dragged); the tables are rebuilt only when the rows themselves changed."""
        if groups == self._groups and info == self._info and warned == self._warned:
            return

        same_rows = self._same_rows(groups=groups, info=info)
        self._groups = [Group(heading=group.heading, rows=list(group.rows)) for group in groups]
        self._info = dict(info)
        self._warned = warned
        if same_rows:
            self._update_in_place()
            return

        layout = self._readout_layout
        while layout.count():
            item = layout.takeAt(0)
            widget = None if item is None else item.widget()
            if widget is not None:
                widget.deleteLater()

        self._tables = []
        self._icons = []
        for heading, rows in self._groups:
            heading_label = QLabel(heading)
            heading_label.setObjectName("heading")
            bold = QFont(heading_label.font())
            bold.setBold(True)
            heading_label.setFont(bold)

            group = QWidget()  # heading and table together, so the space between them is its own
            group.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)  # (the panel's width rules)

            stack = QVBoxLayout(group)
            stack.setContentsMargins(0, 0, 0, 0)
            stack.setSpacing(ROW_SPACING)
            stack.addWidget(heading_label)

            table = QWidget()
            table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

            rows_layout = QVBoxLayout(table)
            rows_layout.setContentsMargins(0, 0, 0, 0)
            rows_layout.setSpacing(ROW_SPACING)

            cells = []
            for name, value in rows:
                # Each row is laid out by itself (name left, value right, the icon's place at the edge), so a long
                # value only takes room from its own row's name and never moves the other rows.
                row = QHBoxLayout()
                row.setContentsMargins(0, 0, 0, 0)
                row.setSpacing(12)

                name_label = QLabel(name)
                value_label = QLabel(value)
                for cell in (name_label, value_label):
                    cell.setObjectName("cell")
                    cell.setTextFormat(Qt.TextFormat.PlainText)
                name_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                name_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                row.addWidget(name_label, 1)
                value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                row.addWidget(value_label)

                if name in info:
                    icon = InfoIcon(name=name, text=info[name])
                    row.addWidget(icon)
                    self._icons.append(icon)
                else:
                    gap = QWidget()  # (the icon's place is always there, so the values line up)
                    gap.setFixedSize(ICON_SIZE, ICON_SIZE)
                    row.addWidget(gap)

                rows_layout.addLayout(row)
                labels = RowLabels(name=name_label, value=value_label)
                self._paint(labels=labels, warned=name in warned)
                cells.append(labels)
            stack.addWidget(table)
            layout.addWidget(group)
            self._tables.append(TableLabels(heading=heading_label, rows=cells))

        layout.addStretch(1)

    def _same_rows(self, groups: Groups, info: Info) -> bool:
        """True if the rows (headings, names, which have an info icon) are those on show, so only texts differ."""

        def shape(these: Groups, explained: Info) -> list[tuple[str, list[tuple[str, bool]]]]:
            return [(heading, [(name, name in explained) for name, _ in rows]) for heading, rows in these]

        return (bool(self._tables)
                and shape(these=groups, explained=info) == shape(these=self._groups, explained=self._info))

    def _update_in_place(self) -> None:
        """Put the new values and explanations into the labels and icons that are there."""
        icons = iter(self._icons)
        for (_, rows), table in zip(self._groups, self._tables):
            for (name, value), labels in zip(rows, table.rows):
                if labels.value.text() != value:
                    labels.value.setText(value)
                self._paint(labels=labels, warned=name in self._warned)
                if name in self._info:
                    next(icons).text = self._info[name]

    @staticmethod
    def _paint(labels: RowLabels, warned: bool) -> None:
        """Red for a row that is outside a limit, else the usual color."""
        for label in (labels.name, labels.value):
            label.setStyleSheet(WARNED_STYLE if warned else "")

    def warned_rows(self) -> list[str]:
        """The names of the rows that are shown in red now, read back from their labels."""
        return [labels.name.text() for table in self._tables for labels in table.rows
                if WARNED_STYLE in (labels.name.styleSheet(), labels.value.styleSheet())]

    def readout_groups(self) -> Groups:
        """What the readout shows, read back from its labels: (heading, rows of (name, value))."""
        groups: Groups = []
        for table in self._tables:
            rows = [(labels.name.text(), labels.value.text()) for labels in table.rows]
            groups.append(Group(heading=table.heading.text(), rows=rows))
        return groups

    def readout_info_icons(self) -> Info:
        """The explanation behind each info icon of the readout, by the name of its row."""
        return {icon.name: icon.text for icon in self._icons}

    def readout_headings_bold(self) -> bool:
        """True if every heading is bold and no table cell is."""
        headings = [table.heading for table in self._tables]
        cells = [cell for table in self._tables for labels in table.rows for cell in labels]
        return all(heading.font().bold() for heading in headings) and not any(cell.font().bold() for cell in cells)

    # ------------------------------------------------- the instructions
    def show_prompt(self, text: str) -> None:
        self._prompt.setText(text)
        self._prompt.setVisible(bool(text))
        self._hint.setVisible(bool(self._hint.text()) and not text)  # (a prompt replaces the hint)

    def set_hint(self, text: str) -> None:
        """The hint for what to do next ("" for none, e.g. while a tool's own panel is shown). It is only visible
        while there is no prompt."""
        self._hint.setText(text)
        self._hint.setVisible(bool(text) and not self._prompt.text())

    def hint(self) -> str:
        """The hint, whether or not it is visible now."""
        return self._hint.text()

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
        panel.installEventFilter(_ShowHideWatcher(on_change=self._fit, parent=panel))
        self._panels.append(panel)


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
