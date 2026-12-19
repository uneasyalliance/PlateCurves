#
#  labels.py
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

"""Which label is meant, and how to read and change its display data in a document. No Qt.

A `LabelRef` names one label of the graph: a limit's label (by the limit's key), the load line's label, or one of
the two axis titles. The tick values are not labels in this sense (they belong to the
axes and have no display data of their own)."""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import TYPE_CHECKING

from .. import strings as STR
from .ac_load import AcLoad
from .display import Background, ElementDisplay, Placement, Visibility
from .electrical_limits import ELECTRICAL_LIMITS

if TYPE_CHECKING:
    from .document import Document


class LabelKind(Enum):
    LIMIT = auto()
    LOAD_LINE = auto()
    AC_LOAD_LINE = auto()
    X_TITLE = auto()
    Y_TITLE = auto()
    FREE = auto()


@dataclass(frozen=True)
class LabelRef:
    kind: LabelKind
    key: str = ""  # for a limit: its ElectricalLimit.key; for a free label: its index in Document.free_labels


def limit_label(key: str) -> LabelRef:
    return LabelRef(kind=LabelKind.LIMIT, key=key)


def free_label(index: int) -> LabelRef:
    return LabelRef(kind=LabelKind.FREE, key=str(index))


LOAD_LINE_LABEL = LabelRef(kind=LabelKind.LOAD_LINE)
AC_LOAD_LABEL = LabelRef(kind=LabelKind.AC_LOAD_LINE)
X_TITLE_LABEL = LabelRef(kind=LabelKind.X_TITLE)
Y_TITLE_LABEL = LabelRef(kind=LabelKind.Y_TITLE)


def name(ref: LabelRef) -> str:
    """For status messages: "Max power curve label"."""
    if ref.kind is LabelKind.LIMIT:
        limit = next(limit for limit in ELECTRICAL_LIMITS if limit.key == ref.key)
        return STR.LIMIT_LABEL.format(description=limit.description)

    return {LabelKind.LOAD_LINE: STR.LABEL_NAME_LINE.format(line=STR.LINE_DC),
            LabelKind.AC_LOAD_LINE: STR.LABEL_NAME_LINE.format(line=STR.LINE_AC),
            LabelKind.X_TITLE: STR.LABEL_NAME_X_TITLE,
            LabelKind.Y_TITLE: STR.LABEL_NAME_Y_TITLE,
            LabelKind.FREE: STR.LABEL_NAME_FREE}[ref.kind]


def is_axis_title(ref: LabelRef) -> bool:
    return ref.kind in (LabelKind.X_TITLE, LabelKind.Y_TITLE)


def can_hide(ref: LabelRef) -> bool:
    """False for the axis titles (hidden together by the axes setting) and the free labels (removed instead)."""
    return ref.kind not in (LabelKind.X_TITLE, LabelKind.Y_TITLE, LabelKind.FREE)


def is_free(ref: LabelRef) -> bool:
    return ref.kind is LabelKind.FREE


def free_index(doc: Document, ref: LabelRef) -> int | None:
    """The index in `doc.free_labels` of a free label (None if there is no such label)."""
    if ref.kind is not LabelKind.FREE:
        return None

    index = int(ref.key)
    return index if 0 <= index < len(doc.free_labels) else None


def is_shown(doc: Document, ref: LabelRef) -> bool:
    if ref.kind is LabelKind.LIMIT:
        defined = doc.limits.get(ref.key)
        return defined is not None and defined.display.visibility.label_shown()

    if ref.kind is LabelKind.LOAD_LINE:
        return doc.load_line is not None and doc.load_line.label.visible

    if ref.kind is LabelKind.AC_LOAD_LINE:
        ac = _ac_load(doc)
        return ac is not None and ac.display.visibility.label_shown()

    if ref.kind is LabelKind.FREE:
        return free_index(doc, ref) is not None

    return doc.axes is not None and doc.axes.titles_visible


def set_shown(doc: Document, ref: LabelRef, shown: bool) -> None:
    """Show or hide a label (not for the axis titles; a label of a hidden limit stays hidden)."""
    if ref.kind is LabelKind.LIMIT:
        defined = doc.limits.get(ref.key)
        if defined is not None and defined.display.visibility.element_shown():
            visibility = Visibility.SHOWN if shown else Visibility.LABEL_HIDDEN
            doc.limits[ref.key] = replace(defined, display=replace(defined.display, visibility=visibility))
    elif ref.kind is LabelKind.LOAD_LINE:
        if doc.load_line is not None:
            doc.load_line.label = replace(doc.load_line.label, visible=shown)
    elif ref.kind is LabelKind.AC_LOAD_LINE:
        ac = _ac_load(doc)
        if ac is not None and ac.display.visibility.element_shown():
            visibility = Visibility.SHOWN if shown else Visibility.LABEL_HIDDEN
            _set_ac_display(doc, replace(ac.display, visibility=visibility))


def _ac_load(doc: Document) -> AcLoad | None:
    if doc.load_line is None:
        return None

    return doc.load_line.ac_load


def _set_ac_display(doc: Document, display: ElementDisplay) -> None:
    ac = _ac_load(doc)
    if ac is not None and doc.load_line is not None:
        doc.load_line.ac_load = replace(ac, display=display)


def placement(doc: Document, ref: LabelRef) -> Placement:
    if ref.kind is LabelKind.LIMIT:
        defined = doc.limits.get(ref.key)
        if defined is None:
            return Placement()

        return defined.display.label

    if ref.kind is LabelKind.LOAD_LINE:
        if doc.load_line is None:
            return Placement()

        return doc.load_line.label.placement

    if ref.kind is LabelKind.AC_LOAD_LINE:
        ac = _ac_load(doc)
        if ac is None:
            return Placement()

        return ac.display.label

    if ref.kind is LabelKind.FREE:
        index = free_index(doc, ref)
        if index is None:
            return Placement()

        return doc.free_labels[index].placement

    axes = doc.axes
    if axes is None:
        return Placement()

    return axes.x_title if ref.kind is LabelKind.X_TITLE else axes.y_title


def set_placement(doc: Document, ref: LabelRef, new: Placement) -> None:
    if ref.kind is LabelKind.LIMIT:
        defined = doc.limits.get(ref.key)
        if defined is not None:
            doc.limits[ref.key] = replace(defined, display=replace(defined.display, label=new))
    elif ref.kind is LabelKind.LOAD_LINE:
        if doc.load_line is not None:
            doc.load_line.label = replace(doc.load_line.label, placement=new)
    elif ref.kind is LabelKind.AC_LOAD_LINE:
        ac = _ac_load(doc)
        if ac is not None:
            _set_ac_display(doc, replace(ac.display, label=new))
    elif ref.kind is LabelKind.FREE:
        index = free_index(doc, ref)
        if index is not None:
            doc.free_labels[index] = replace(doc.free_labels[index], placement=new)
    elif doc.axes is not None:
        if ref.kind is LabelKind.X_TITLE:
            doc.axes.x_title = new
        else:
            doc.axes.y_title = new


def background(doc: Document, ref: LabelRef) -> Background:
    return placement(doc, ref).background


def border(doc: Document, ref: LabelRef) -> bool:
    return placement(doc, ref).border


def set_border(doc: Document, ref: LabelRef, new: bool) -> None:
    set_placement(doc=doc, ref=ref, new=replace(placement(doc=doc, ref=ref), border=new))


def set_background(doc: Document, ref: LabelRef, new: Background) -> None:
    set_placement(doc=doc, ref=ref, new=replace(placement(doc=doc, ref=ref), background=new))
