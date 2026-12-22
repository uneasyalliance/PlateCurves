#
#  graph_labels.py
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

"""The labels on the graph, and what can be done with them: the axis titles, the tags of the load lines and limits,
and the user's own labels (not the tick values or the grid voltage labels, which the user can't change).

The overlay describes each label it wants as a `LabelSpec` and gives it to `GraphLabels.draw`; `GraphLabels` makes its
items, finds the label under the pointer, and has the label commands and their menu entries. Moving a label with the
mouse is in `tools/label_drag.py`."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, NamedTuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem

from .. import strings as STR
from ..core.aliases import ImagePoint
from ..core.display import Background, LabelAdjustment, Placement
from ..core.free_label import FreeLabel
from ..presentation.visibility_items import Section
from .dialogs import ask_text
from .menu_entry import MenuEntry
from .qt_points import image_size_of, qpointf
from .style import (
        LABEL_BACKGROUND_COLORS,
        LABEL_BACKGROUND_PAD,
        LABEL_BORDER_COLOR,
        LABEL_BORDER_FRACTION,
        LABEL_BORDER_LEAST,
        LABEL_SIZE_FRACTION,
        LABEL_SIZE_LEAST,
        LABEL_SIZE_SCALE,
        Z_TEXT)

if TYPE_CHECKING:
    from .main_window import MainWindow


@dataclass(frozen=True)
class LabelSpec:
    """A description of a label to draw, made anew for each drawing. Only its `adjustment` lasts from one drawing to
    the next."""
    text: str
    color: QColor
    place: Callable[[QRectF], ImagePoint]  # where it goes by default, given the rectangle of its text
    group: Section | None  # for "Visibility..." (None: a label of the user's own)
    adjustment: LabelAdjustment  # what the user has changed about it, held by whatever has the label
    free: FreeLabel | None = None  # the user's own label that this is, if it is one


class DrawnLabel(NamedTuple):
    """A label as it was last drawn: what was asked for (`spec`) and the Qt item made from it. `GraphLabels` keeps one
    for each label in the scene, to find the label under the pointer and to move it during a drag. All are replaced at
    the next redraw."""
    spec: LabelSpec
    item: QGraphicsSimpleTextItem  # the text in the scene; its background, if any, is its child
    default: ImagePoint  # top-left corner of the text before the user's offset is added; what moves are measured from


def default_label_font(pixel_size: float) -> QFont:
    """The one font of every label: the system default, not bold, `pixel_size` pixels high."""
    font = QFont()
    font.setPixelSize(int(pixel_size))
    return font


def label_height(image: QImage | None) -> int:
    """The text height of every label (image pixels): LABEL_SIZE_FRACTION of the image's smaller side times
    LABEL_SIZE_SCALE (the size setting for all labels), but at least LABEL_SIZE_LEAST."""
    if image is None:
        return 12

    side = min(image.width(), image.height())
    return max(LABEL_SIZE_LEAST, int(side * LABEL_SIZE_FRACTION * LABEL_SIZE_SCALE))


def text_item(
        scene: QGraphicsScene,
        text: str,
        color: QColor,
        pixel_size: int) -> QGraphicsSimpleTextItem:
    """A text in the label font, added to the scene."""
    item = QGraphicsSimpleTextItem(text)
    item.setFont(default_label_font(pixel_size))
    item.setBrush(QBrush(color))
    item.setZValue(Z_TEXT)
    scene.addItem(item)
    return item


class GraphLabels:
    """The labels the user can change, one object per window. It is not a Qt object: it makes a text item in the
    window's `QGraphicsScene` for each `LabelSpec`, remembers them as `DrawnLabel`s, and has the commands that act on a
    label."""

    def __init__(self, scene: QGraphicsScene, host: MainWindow) -> None:
        self.scene = scene
        self.host = host  # for the commands: the document, commit, and the parent of the text popup
        self._image: QImage | None = None  # the image being drawn on (set by clear)
        self._drawn: list[DrawnLabel] = []  # in the order drawn: the last is on top

    # ---- drawing
    def clear(self, image: QImage | None) -> None:
        """Take the labels out of the scene. `image` is the one that will be drawn on next, if any."""
        for drawn in self._drawn:
            if drawn.item.scene() is not None:
                self.scene.removeItem(drawn.item)
        self._drawn.clear()
        self._image = image

    def draw(
            self,
            label: LabelSpec,
            angle: float | None = None) -> None:  # given: an axis title, turned about its middle
        """Add a label's text at its default place moved by its offset, with its background. Labels are not clipped
        to the axes rectangle. One that is not turned is kept on the image."""
        item = text_item(
                scene=self.scene,
                text=label.text,
                color=label.color,
                pixel_size=label_height(self._image))
        br = item.boundingRect()
        default = label.place(br)
        placement = label.adjustment.placement
        x, y = default.moved(vector=placement.offset)
        if angle is None:
            image = self._image
            assert image is not None
            size = image_size_of(image)
            x, y = max(0.0, min(x, size.width - br.width())), max(0.0, min(y, size.height - br.height()))
        else:
            item.setTransformOriginPoint(br.center())
            item.setRotation(angle)

        item.setPos(x, y)
        self._add_background(item=item, placement=placement)
        self._drawn.append(DrawnLabel(spec=label, item=item, default=default))

    def _add_background(self, item: QGraphicsSimpleTextItem, placement: Placement) -> None:
        """Put the background (none for a transparent one) and the border, if the label has one, behind a label's
        text: a rectangle a little larger than the text, a child of the text so that it moves and turns with it. The
        border is as wide as the text is tall times LABEL_BORDER_FRACTION (image pixels, so it zooms like the text)."""
        color = LABEL_BACKGROUND_COLORS.get(placement.background)
        if color is None and not placement.border:
            return

        font_px = label_height(self._image)
        pad = self.pad()
        rect = QGraphicsRectItem(item.boundingRect().adjusted(-pad, -pad, pad, pad), item)
        if placement.border:
            rect.setPen(QPen(LABEL_BORDER_COLOR, max(LABEL_BORDER_LEAST, font_px * LABEL_BORDER_FRACTION)))
        else:
            rect.setPen(QPen(Qt.PenStyle.NoPen))
        rect.setBrush(QBrush(color) if color is not None else QBrush(Qt.BrushStyle.NoBrush))
        rect.setFlag(QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent, True)

    # ---- finding
    def pad(self) -> float:
        """How far the background of a label reaches beyond its text (image pixels)."""
        return label_height(self._image) * LABEL_BACKGROUND_PAD

    def label_at(self, scene_point: ImagePoint) -> LabelSpec | None:
        """The label drawn at this scene position (x, y), if any (the one on top if they overlap); a little
        margin around the text counts, as far as the background reaches."""
        pad = self.pad()  # RI#22
        point = qpointf(scene_point)
        for drawn in reversed(self._drawn):
            if drawn.item.boundingRect().adjusted(-pad, -pad, pad, pad).contains(drawn.item.mapFromScene(point)):
                return drawn.spec

        return None

    def drawn_label(self, adjustment: LabelAdjustment) -> DrawnLabel | None:
        """The drawn label that has this adjustment, or None if it is not drawn."""
        for drawn in self._drawn:
            if drawn.spec.adjustment is adjustment:
                return drawn

        return None

    # ---- menu entries
    def menu_entries(self, label: LabelSpec) -> list[MenuEntry | None]:
        """The label's own menu items: edit its text or remove it (a label of the user's own), and choose its
        background and border."""
        entries: list[MenuEntry | None] = []
        adjustment = label.adjustment
        free = label.free
        if free is not None:
            entries.append(MenuEntry(STR.LABEL_EDIT_TEXT, lambda: self.edit_text(free)))
            entries.append(MenuEntry(STR.LABEL_REMOVE, lambda: self.delete(free)))
        entries.append(
                MenuEntry(
                        STR.LABEL_BACKGROUND,
                        None,
                        items=tuple(self._background_entry(adjustment=adjustment, background=b) for b in Background)))
        entries.append(
                MenuEntry(
                        STR.LABEL_BORDER,
                        lambda: self.toggle_border(adjustment),
                        checked=adjustment.placement.border))
        return entries

    def _background_entry(self, adjustment: LabelAdjustment, background: Background) -> MenuEntry:
        """One background choice for one label, checked if it is the current one."""
        return MenuEntry(
                STR.background_name(value=background.value, capital=True),
                lambda: self.set_background(adjustment=adjustment, background=background),
                checked=background is adjustment.placement.background)

    def add_entry(self, at: ImagePoint) -> MenuEntry:
        """The item "Add label here..." for this place on the image."""
        return MenuEntry(STR.LABEL_ADD, lambda: self.add(at))

    def all_backgrounds_entry(self) -> MenuEntry:
        """The item with the submenu that gives every label the same background."""
        return MenuEntry(
                STR.LABELS_ALL_BACKGROUNDS,
                None,
                items=tuple(self._all_background_entry(background) for background in Background))

    def _all_background_entry(self, background: Background) -> MenuEntry:
        return MenuEntry(
                STR.background_name(value=background.value, capital=True),
                lambda: self.set_all_backgrounds(background))

    # ---- commands
    def add(self, at: ImagePoint) -> None:
        """Add a label of the user's own, starting at this place on the image (the text is asked for)."""
        host = self.host
        if host.doc.axes is None or not host.mode.can_edit_labels():
            return

        text = ask_text(parent=host, title=STR.LABEL_NAME_FREE, prompt=STR.LABEL_TEXT_PROMPT)
        if text is None:
            return

        host.doc.free_labels.append(FreeLabel(text=text, x_px=at.x, y_px=at.y))
        host.commit()

    def edit_text(self, label: FreeLabel) -> None:
        """Change the text of one of the user's own labels."""
        host = self.host
        text = ask_text(
                parent=host,
                title=STR.LABEL_NAME_FREE,
                prompt=STR.LABEL_TEXT_PROMPT,
                text=label.text)
        if text is None or text == label.text:
            return

        label.text = text
        host.commit()

    def delete(self, label: FreeLabel) -> None:
        """Remove one of the user's own labels."""
        host = self.host
        if label not in host.doc.free_labels:
            return

        host.doc.free_labels.remove(label)
        host.commit()

    def set_background(self, adjustment: LabelAdjustment, background: Background) -> None:
        """Choose the background of one label."""
        if adjustment.placement.background is background:
            return

        adjustment.placement = adjustment.placement.with_background(background)
        self.host.commit()

    def toggle_border(self, adjustment: LabelAdjustment) -> None:
        """Turn the border of one label on or off."""
        adjustment.placement = replace(adjustment.placement, border=not adjustment.placement.border)
        self.host.commit()

    def set_all_backgrounds(self, background: Background) -> None:
        """Give every label the same background."""
        host = self.host
        if host.doc.axes is None:
            return

        if host.doc.set_label_backgrounds(background):
            host.commit()
