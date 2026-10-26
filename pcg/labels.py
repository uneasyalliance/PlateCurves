"""Which label is meant, and how to read and change its display data in a document. No Qt.

A `LabelRef` names one label of the graph: a limit's label (by the limit's key), the load line's label, the
graph data label, or one of the two axis titles. The tick values are not labels in this sense (they belong to the
axes and have no display data of their own)."""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from typing import TYPE_CHECKING

from . import text
from .display import Background, Placement, Visibility
from .electrical_limits import ELECTRICAL_LIMITS

if TYPE_CHECKING:
    from .document import Document


class LabelKind(Enum):
    LIMIT = "limit"
    LOAD_LINE = "load_line"
    DATA = "data"
    X_TITLE = "x_title"
    Y_TITLE = "y_title"


@dataclass(frozen=True)
class LabelRef:
    kind: LabelKind
    key: str = ""  # for a limit: its ElectricalLimit.key


def limit_label(key: str) -> LabelRef:
    return LabelRef(kind=LabelKind.LIMIT, key=key)


LOAD_LINE_LABEL = LabelRef(kind=LabelKind.LOAD_LINE)
DATA_LABEL = LabelRef(kind=LabelKind.DATA)
X_TITLE_LABEL = LabelRef(kind=LabelKind.X_TITLE)
Y_TITLE_LABEL = LabelRef(kind=LabelKind.Y_TITLE)


def name(ref: LabelRef) -> str:
    """For status messages: "Max power curve label"."""
    if ref.kind is LabelKind.LIMIT:
        limit = next(limit for limit in ELECTRICAL_LIMITS if limit.key == ref.key)
        return text.LIMIT_LABEL.format(description=limit.description)

    return {LabelKind.LOAD_LINE: text.LABEL_NAME_LOAD_LINE,
            LabelKind.DATA: text.LABEL_NAME_DATA,
            LabelKind.X_TITLE: text.LABEL_NAME_X_TITLE,
            LabelKind.Y_TITLE: text.LABEL_NAME_Y_TITLE}[ref.kind]


def can_hide(ref: LabelRef) -> bool:
    """False for the axis titles: they are shown with the axes."""
    return ref.kind not in (LabelKind.X_TITLE, LabelKind.Y_TITLE)


def is_shown(doc: Document, ref: LabelRef) -> bool:
    if ref.kind is LabelKind.LIMIT:
        defined = doc.limits.get(ref.key)
        return defined is not None and defined.display.visibility.label_shown()

    if ref.kind is LabelKind.LOAD_LINE:
        return doc.load_line is not None and doc.load_line.label.shown

    if ref.kind is LabelKind.DATA:
        return doc.data_label.shown

    return doc.axes is not None and doc.axes.visible


def set_shown(doc: Document, ref: LabelRef, shown: bool) -> None:
    """Show or hide a label (not for the axis titles; a label of a hidden limit stays hidden)."""
    if ref.kind is LabelKind.LIMIT:
        defined = doc.limits.get(ref.key)
        if defined is not None and defined.display.visibility.element_shown():
            visibility = Visibility.SHOWN if shown else Visibility.LABEL_HIDDEN
            doc.limits[ref.key] = replace(defined, display=replace(defined.display, visibility=visibility))
    elif ref.kind is LabelKind.LOAD_LINE:
        if doc.load_line is not None:
            doc.load_line.label = replace(doc.load_line.label, shown=shown)
    elif ref.kind is LabelKind.DATA:
        doc.data_label = replace(doc.data_label, shown=shown)


def placement(doc: Document, ref: LabelRef) -> Placement:
    if ref.kind is LabelKind.LIMIT:
        defined = doc.limits.get(ref.key)
        return Placement() if defined is None else defined.display.label

    if ref.kind is LabelKind.LOAD_LINE:
        return Placement() if doc.load_line is None else doc.load_line.label.placement

    if ref.kind is LabelKind.DATA:
        return doc.data_label.placement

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
    elif ref.kind is LabelKind.DATA:
        doc.data_label = replace(doc.data_label, placement=new)
    elif doc.axes is not None:
        if ref.kind is LabelKind.X_TITLE:
            doc.axes.x_title = new
        else:
            doc.axes.y_title = new


def background(doc: Document, ref: LabelRef) -> Background:
    return placement(doc, ref).background


def set_background(doc: Document, ref: LabelRef, new: Background) -> None:
    set_placement(doc=doc, ref=ref, new=replace(placement(doc=doc, ref=ref), background=new))
