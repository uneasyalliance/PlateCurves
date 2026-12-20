#
#  visibility_items.py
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

"""The visibility popup's tree of overlay items, with their states: groups of checkboxes (a group's box is checked,
empty or partly checked), read from the document and written back to it. No Qt.

A label is drawn only with the item it belongs to (a leaf's `needs`): while that item is unchecked the label's row is
grayed out and unchecked, and the label's own setting is kept for when the item is checked again. Only the axis
numbers and titles are on their own."""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import NamedTuple

from .. import strings as STR
from ..core.document import Document
from ..core.electrical_limits import ELECTRICAL_LIMITS, ElectricalLimit
from ..core.display import Visibility
from ..core.graph_type import GraphType


class Part(Enum):
    """The kinds of checkbox."""

    AXIS_LINES = auto()
    AXIS_NUMBERS = auto()
    AXIS_LABELS = auto()
    LIMIT_LINE = auto()
    LIMIT_LABEL = auto()
    LOAD_LINE = auto()
    LOAD_LABEL = auto()
    LOAD_OPERATING = auto()
    AC_LINE = auto()
    AC_LABEL = auto()
    GRID_TANGENTS = auto()
    GRID_INTERPOLATED = auto()
    GRID_LABELS = auto()
    AC_GRID_TANGENTS = auto()
    AC_GRID_LABELS = auto()


class Key(NamedTuple):
    """Which checkbox: its kind, and for a limit which one (the limit's key)."""

    part: Part
    limit: str | None = None


KEY_AXIS_LINES = Key(Part.AXIS_LINES)
KEY_AXIS_NUMBERS = Key(Part.AXIS_NUMBERS)
KEY_AXIS_LABELS = Key(Part.AXIS_LABELS)
KEY_LOAD_LINE = Key(Part.LOAD_LINE)
KEY_LOAD_LABEL = Key(Part.LOAD_LABEL)
KEY_LOAD_OPERATING = Key(Part.LOAD_OPERATING)
KEY_AC_LINE = Key(Part.AC_LINE)
KEY_AC_LABEL = Key(Part.AC_LABEL)
KEY_GRID_TANGENTS = Key(Part.GRID_TANGENTS)
KEY_GRID_INTERPOLATED = Key(Part.GRID_INTERPOLATED)
KEY_GRID_LABELS = Key(Part.GRID_LABELS)
KEY_AC_GRID_TANGENTS = Key(Part.AC_GRID_TANGENTS)
KEY_AC_GRID_LABELS = Key(Part.AC_GRID_LABELS)


class Section(Enum):
    """The part of the tree a reduced popup shows (the value is the group's place in the full tree)."""

    AXES = 0
    LIMITS = 1
    DC = 2
    AC = 3
    LOAD_LINES = 4  # the DC and the AC load line together (not a place in the tree: its two groups)


class Check(Enum):
    OFF = auto()
    PARTIAL = auto()
    ON = auto()


@dataclass(frozen=True)
class Leaf:
    """One checkbox: its key, text, whether it can be changed at all (`settable`; not for an item that is not there,
    such as a limit that is not defined), the keys of the items it needs (it is drawn only if one of them is), and
    `indent`: how far in it is shown (1 for a label, which is shown below the item it depends on)."""

    key: Key
    text: str
    settable: bool = True
    needs: tuple[Key, ...] = ()
    indent: int = 0


@dataclass(frozen=True)
class Group:
    text: str
    children: tuple[Leaf | Group, ...]


def _limit_leaves(limit: ElectricalLimit, doc: Document) -> tuple[Leaf, Leaf]:
    """A limit is one item (its line or curve), with its label below it."""
    defined = limit.defined(doc) is not None
    line = Key(part=Part.LIMIT_LINE, limit=limit.key)
    return (Leaf(key=line, text=limit.description, settable=defined),
            Leaf(
                    key=Key(part=Part.LIMIT_LABEL, limit=limit.key),
                    text=STR.LABEL_NAME_FREE,
                    settable=defined,
                    needs=(line,),
                    indent=1))


def build_tree(doc: Document) -> Group:
    """The tree for this document (what is there to show or hide). An item's label is below it, indented."""
    line = doc.load_line
    there = line is not None
    tangents = line is not None and bool(line.grid_tangents)
    operating = line is not None and line.operating_V() is not None  # (the operating point is defined)
    # (the interpolated tangent gives rp, which a pentode graph does not have: no item for it)
    pentode = doc.graph_type is GraphType.PENTODE
    interpolated: list[Leaf] = []
    if not pentode:
        interpolated = [Leaf(key=KEY_GRID_INTERPOLATED, text=STR.VIS_INTERPOLATED, settable=tangents and operating)]

    labels_need = (KEY_GRID_TANGENTS,) if pentode else (KEY_GRID_TANGENTS, KEY_GRID_INTERPOLATED)
    ac = operating and line is not None and line.ac_load is not None  # (and the AC load line goes through it)
    ac_tangents = ac and line is not None and line.ac_load is not None and bool(line.ac_load.grid_tangents)
    limit_items = tuple(leaf for limit in ELECTRICAL_LIMITS for leaf in _limit_leaves(limit=limit, doc=doc))
    return Group(text=STR.VIS_ALL, children=(
            Group(text=STR.AXES_MENU, children=(
                    Leaf(key=KEY_AXIS_LINES, text=STR.AXES_LINES),
                    Leaf(key=KEY_AXIS_NUMBERS, text=STR.AXES_NUMBERS),
                    Leaf(key=KEY_AXIS_LABELS, text=STR.AXES_LABELS))),
            Group(text=STR.VIS_LIMITS, children=limit_items),
            Group(text=STR.LINE_DC, children=(
                    Leaf(key=KEY_LOAD_LINE, text=STR.VIS_LINE, settable=there),
                    Leaf(
                            key=KEY_LOAD_LABEL,
                            text=STR.LABEL_NAME_FREE,
                            settable=there,
                            needs=(KEY_LOAD_LINE,),
                            indent=1),
                    Leaf(key=KEY_LOAD_OPERATING, text=STR.VIS_OPERATING, settable=operating),
                    Group(text=STR.VIS_GRID, children=(
                            Leaf(key=KEY_GRID_TANGENTS, text=STR.VIS_TANGENTS, settable=tangents),
                            *interpolated,
                            Leaf(
                                    key=KEY_GRID_LABELS,
                                    text=STR.VIS_GRID_LABELS,
                                    settable=tangents,
                                    needs=labels_need))))),
            Group(text=STR.LINE_AC, children=(
                    Leaf(key=KEY_AC_LINE, text=STR.VIS_LINE, settable=ac),
                    Leaf(
                            key=KEY_AC_LABEL,
                            text=STR.LABEL_NAME_FREE,
                            settable=ac,
                            needs=(KEY_AC_LINE,),
                            indent=1),
                    Group(text=STR.VIS_GRID, children=(
                            Leaf(key=KEY_AC_GRID_TANGENTS, text=STR.VIS_TANGENTS, settable=ac_tangents),
                            Leaf(
                                    key=KEY_AC_GRID_LABELS,
                                    text=STR.VIS_GRID_LABELS,
                                    settable=ac_tangents,
                                    needs=(KEY_AC_GRID_TANGENTS,))))))))


class Row(NamedTuple):
    """One line of the popup: a group or a checkbox, and how far in it is (the top group 0, the groups in it 1, a
    group inside one of those 2, and the checkboxes one level deeper than the group they are in, a label one more)."""

    node: Leaf | Group
    depth: int


def rows(tree: Group) -> list[Row]:
    """The lines of the popup, top to bottom."""
    result = [Row(node=tree, depth=0)]
    _add_rows(group=tree, depth=0, result=result)
    return result


def _add_rows(group: Group, depth: int, result: list[Row]) -> None:
    """The rows of what is in `group` (which is at `depth`), the groups in it with their own."""
    for child in group.children:
        if isinstance(child, Group):
            result.append(Row(node=child, depth=depth + 1))
            _add_rows(group=child, depth=depth + 1, result=result)
        else:
            result.append(Row(node=child, depth=depth + 1 + child.indent))


def leaves(node: Leaf | Group) -> list[Leaf]:
    """Every checkbox under `node` (itself if it is one), in order."""
    if isinstance(node, Leaf):
        return [node]

    return [leaf for child in node.children for leaf in leaves(child)]


def _read(doc: Document) -> dict[Key, bool]:
    """The settings now in the document (true for what is not there)."""
    states = {leaf.key: True for leaf in leaves(build_tree(doc))}
    axes = doc.axes
    if axes is not None:
        states.update({KEY_AXIS_LINES: axes.lines_visible,
                       KEY_AXIS_NUMBERS: axes.numbers_visible,
                       KEY_AXIS_LABELS: axes.titles_visible})
    for limit in ELECTRICAL_LIMITS:
        defined = limit.defined(doc)
        if defined is not None:  # (a hidden limit forgets its label's setting: the label comes back with it)
            states[Key(part=Part.LIMIT_LINE, limit=limit.key)] = defined.display.visibility.element_shown()
            label_shown = defined.display.visibility is not Visibility.LABEL_HIDDEN
            states[Key(part=Part.LIMIT_LABEL, limit=limit.key)] = label_shown
    line = doc.load_line
    if line is not None:
        states.update({KEY_LOAD_LINE: line.line_visible,
                       KEY_LOAD_LABEL: line.label.visible,
                       KEY_LOAD_OPERATING: line.operating_point_visible,
                       KEY_GRID_TANGENTS: line.grid_tangents_visible,
                       KEY_GRID_INTERPOLATED: line.interpolated_tangent_visible,
                       KEY_GRID_LABELS: line.grid_labels_visible})
        if line.ac_load is not None:
            visibility = line.ac_load.display.visibility
            states[KEY_AC_LINE] = visibility.element_shown()
            states[KEY_AC_LABEL] = visibility is not Visibility.LABEL_HIDDEN
            states[KEY_AC_GRID_TANGENTS] = line.ac_load.grid_tangents_visible
            states[KEY_AC_GRID_LABELS] = line.ac_load.grid_labels_visible
    return states


class VisibilityModel:
    """The tree and the states of its checkboxes while the panel is open; `apply` writes them to the document."""

    def __init__(self, doc: Document, section: Section | None = None) -> None:
        """The whole tree, or (for the popup opened from a right-click menu) only `section` of it; the states are
        always all of them, so that apply writes everything back."""
        self.tree = build_tree(doc)
        if section is Section.LOAD_LINES:
            dc, ac = self.tree.children[Section.DC.value], self.tree.children[Section.AC.value]
            self.tree = Group(text=STR.VIS_LOAD_LINES, children=(dc, ac))
        elif section is not None:
            part = self.tree.children[section.value]
            assert isinstance(part, Group)
            self.tree = part
        self.states = _read(doc)
        self._leaves = {leaf.key: leaf for leaf in leaves(self.tree)}

    def leaf(self, key: Key) -> Leaf:
        return self._leaves[key]

    def enabled(self, key: Key) -> bool:
        """True if the checkbox can be changed: the item is there, and so is what it belongs to."""
        leaf = self._leaves[key]
        return leaf.settable and (not leaf.needs or any(
                self._leaves[need].settable and self.states[need] for need in leaf.needs))

    def displayed(self, key: Key) -> bool:
        """The box as shown: checked, unless the item is off or what it belongs to is (its own setting is kept)."""
        leaf = self._leaves[key]
        if not leaf.settable:
            return True

        return self.states[key] and self.enabled(key)

    def set_leaf(self, key: Key, shown: bool) -> None:
        if self._leaves[key].settable:
            self.states[key] = shown

    def set_group(self, group: Group, shown: bool) -> None:
        """Check or uncheck everything in a group (also the items grayed out for now)."""
        for leaf in leaves(group):
            self.set_leaf(key=leaf.key, shown=shown)

    def check(self, group: Group) -> Check:
        """The box of a group: checked if all its items are, empty if none is, else partly checked."""
        shown = [self.displayed(leaf.key) for leaf in leaves(group) if leaf.settable]
        if all(shown):
            return Check.ON

        return Check.OFF if not any(shown) else Check.PARTIAL

    def apply(self, doc: Document) -> None:
        """Write the settings to the document."""
        s = self.states
        axes = doc.axes
        if axes is not None:
            axes.lines_visible = s[KEY_AXIS_LINES]
            axes.numbers_visible = s[KEY_AXIS_NUMBERS]
            axes.titles_visible = s[KEY_AXIS_LABELS]
        for limit in ELECTRICAL_LIMITS:
            defined = limit.defined(doc)
            if defined is None:
                continue

            if not s[Key(part=Part.LIMIT_LINE, limit=limit.key)]:
                visibility = Visibility.HIDDEN
            elif s[Key(part=Part.LIMIT_LABEL, limit=limit.key)]:
                visibility = Visibility.SHOWN
            else:
                visibility = Visibility.LABEL_HIDDEN
            doc.limits[limit.key] = replace(defined, display=replace(defined.display, visibility=visibility))
        line = doc.load_line
        if line is not None:
            line.line_visible = s[KEY_LOAD_LINE]
            line.operating_point_visible = s[KEY_LOAD_OPERATING]
            line.label = replace(line.label, visible=s[KEY_LOAD_LABEL])
            if line.ac_load is not None:
                if not s[KEY_AC_LINE]:
                    visibility = Visibility.HIDDEN
                elif s[KEY_AC_LABEL]:
                    visibility = Visibility.SHOWN
                else:
                    visibility = Visibility.LABEL_HIDDEN
                line.ac_load = replace(line.ac_load, display=replace(line.ac_load.display, visibility=visibility))
                if line.ac_load.grid_tangents:
                    line.ac_load.grid_tangents_visible = s[KEY_AC_GRID_TANGENTS]
                    line.ac_load.grid_labels_visible = s[KEY_AC_GRID_LABELS]
            if line.grid_tangents:
                line.grid_tangents_visible = s[KEY_GRID_TANGENTS]
                line.interpolated_tangent_visible = s[KEY_GRID_INTERPOLATED]
                line.grid_labels_visible = s[KEY_GRID_LABELS]
