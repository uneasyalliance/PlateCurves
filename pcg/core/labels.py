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

from .display import Background, LabelAdjustment, Placement
from .free_label import FreeLabel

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
    key: str = ""  # for a limit: its ElectricalLimit.key
    free: FreeLabel | None = None  # for a free label: the label itself


def limit_label(key: str) -> LabelRef:
    return LabelRef(kind=LabelKind.LIMIT, key=key)


def free_label(label: FreeLabel) -> LabelRef:
    return LabelRef(kind=LabelKind.FREE, free=label)


LOAD_LINE_LABEL = LabelRef(kind=LabelKind.LOAD_LINE)
AC_LOAD_LABEL = LabelRef(kind=LabelKind.AC_LOAD_LINE)
X_TITLE_LABEL = LabelRef(kind=LabelKind.X_TITLE)
Y_TITLE_LABEL = LabelRef(kind=LabelKind.Y_TITLE)


def is_axis_title(ref: LabelRef) -> bool:
    return ref.kind in (LabelKind.X_TITLE, LabelKind.Y_TITLE)


def _adjustment(doc: Document, ref: LabelRef) -> LabelAdjustment | None:
    """The one of the label that is meant (None if there is no such label)."""
    if ref.free is not None:
        return ref.free.adjustment

    line = doc.load_line
    if ref.kind is LabelKind.LIMIT:
        defined = doc.limits.get(ref.key)
        if defined is not None:
            return defined.display.adjustment
    elif ref.kind is LabelKind.LOAD_LINE:
        if line is not None:
            return line.label.adjustment
    elif ref.kind is LabelKind.AC_LOAD_LINE:
        if line is not None and line.ac_load is not None:
            return line.ac_load.display.adjustment
    elif doc.axes is not None:
        return doc.axes.x_title_adjustment if ref.kind is LabelKind.X_TITLE else doc.axes.y_title_adjustment

    return None


def placement(doc: Document, ref: LabelRef) -> Placement:
    adjustment = _adjustment(doc=doc, ref=ref)
    if adjustment is None:
        return Placement()

    return adjustment.placement


def set_placement(doc: Document, ref: LabelRef, new: Placement) -> None:
    adjustment = _adjustment(doc=doc, ref=ref)
    if adjustment is not None:
        adjustment.placement = new


def background(doc: Document, ref: LabelRef) -> Background:
    return placement(doc, ref).background


def border(doc: Document, ref: LabelRef) -> bool:
    return placement(doc, ref).border


def set_border(doc: Document, ref: LabelRef, new: bool) -> None:
    set_placement(doc=doc, ref=ref, new=replace(placement(doc=doc, ref=ref), border=new))


def set_background(doc: Document, ref: LabelRef, new: Background) -> None:
    set_placement(doc=doc, ref=ref, new=replace(placement(doc=doc, ref=ref), background=new))
