#
#  label_drag.py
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

"""Moving a label by press-and-hold, then drag (hold_drag.py).

Once the button has been held on a label long enough it gets an outline; moving the pointer then drags the label (kept
on the image), and releasing the button leaves it there. Esc cancels (the label goes back).

`LabelDrag(host)`: the host is the main window; besides what `HoldDrag` uses it provides `doc`, `scene`,
`graph_labels` (`label_at(point)`, `drawn_label(settings)`, `pad()`), `mode` (`can_edit_labels()`), `commit(message=)`
and `redraw_overlays()`. The view forwards the left button presses, moves and releases, as scene and viewport positions
(x, y); each method answers True if the event was used."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QApplication, QGraphicsRectItem, QGraphicsSimpleTextItem

from ...core.aliases import ImagePoint, ImageVector, Rect, ViewportPoint
from ...core.display import LabelSettings
from ..qt_points import image_point_of, image_rect_of
from ..style import MARKER_COLOR, Z_MARKER, cosmetic_pen
from .hold_drag import DragState, HoldDrag, Timer, qt_timer

if TYPE_CHECKING:
    from ..main_window import MainWindow

OUTLINE_WIDTH = 1.5  # screen pixels


class LabelDrag(HoldDrag):
    def __init__(
            self,
            host: MainWindow,
            make_timer: Callable[[Callable[[], None]], Timer] = qt_timer,
            drag_distance: Callable[[], int] = QApplication.startDragDistance) -> None:
        super().__init__(host=host, make_timer=make_timer, drag_distance=drag_distance)
        self._settings: LabelSettings | None = None  # that of the label pressed on
        self._pressed_at = ImagePoint(x=0.0, y=0.0)  # scene position of the press
        self._item: QGraphicsSimpleTextItem | None = None  # the text item being moved
        self._start_pos = ImagePoint(x=0.0, y=0.0)  # where it was when armed
        self._default = ImagePoint(x=0.0, y=0.0)  # where it would be unmoved
        # its rectangle when armed
        self._bounds = Rect(top_left=ImagePoint(x=0.0, y=0.0), bottom_right=ImagePoint(x=0.0, y=0.0))
        self._shift = ImageVector(x=0.0, y=0.0)  # how far it has been moved (after keeping it on the image)
        self._outline: QGraphicsRectItem | None = None  # the outline item in the scene

    # ---- the mouse
    def on_press(self, scene_pt: ImagePoint, viewport_pt: ViewportPoint) -> bool:
        host = self.host
        if self.active:
            return True  # (a second button pressed meanwhile)

        if not self._may_start() or not host.mode.can_edit_labels():
            return False

        label = host.graph_labels.label_at(scene_pt)
        if label is None:
            return False

        self._settings = label.settings
        self._pressed_at = scene_pt
        self._start_hold(viewport_pt)
        return True

    def on_move(self, scene_pt: ImagePoint, viewport_pt: ViewportPoint) -> bool:
        return self._track(viewport_pt=viewport_pt, drag=lambda: self._move_to(scene_pt))

    def on_release(self, scene_pt: ImagePoint) -> bool:
        return self._release(lambda: self._drop(scene_pt))

    # ---- the steps
    def _arm(self) -> None:
        """The hold time is up: outline the label (if it is still there) and show the move pointer."""
        if self._settings is None:
            return

        found = self.host.graph_labels.drawn_label(self._settings)
        if found is None:
            self._end()
            return

        item, self._default = found.item, found.default
        self._item = item
        self._start_pos = image_point_of(item.pos())
        rect = item.sceneBoundingRect()
        self._bounds = image_rect_of(rect)
        self._shift = ImageVector(x=0.0, y=0.0)
        outline = self.host.scene.addRect(self._outline_rect(self._shift), self._dashed_pen())
        outline.setZValue(Z_MARKER)
        self._outline = outline
        super()._arm()

    def _cancelled(self, state: DragState) -> None:
        if state in (DragState.ARMED, DragState.DRAGGING):
            self.host.redraw_overlays()  # (the label is drawn again where the document has it)

    @staticmethod
    def _dashed_pen() -> QPen:
        pen = cosmetic_pen(color=MARKER_COLOR, width=OUTLINE_WIDTH)
        pen.setStyle(Qt.PenStyle.DashLine)
        return pen

    def _outline_rect(self, shift: ImageVector) -> QRectF:
        """The outline around the label, moved by `shift`: a little beyond the text, as far as the background."""
        bounds = self._bounds
        pad = self.host.graph_labels.pad()
        return QRectF(
                bounds.left + shift.x - pad,
                bounds.top + shift.y - pad,
                bounds.right - bounds.left + 2 * pad,
                bounds.bottom - bounds.top + 2 * pad)

    def _move_to(self, scene_pt: ImagePoint) -> None:
        """Move the label with the pointer, keeping it on the image."""
        image = self.host.image
        assert image is not None
        bounds = self._bounds
        # RI#21: a label larger than the image (not met: labels are small next to a scan) can't stay on it; the
        # limits then cross and it is held at the far edge instead
        dx = min(max(scene_pt.x - self._pressed_at.x, -bounds.left), image.width() - bounds.right)
        dy = min(max(scene_pt.y - self._pressed_at.y, -bounds.top), image.height() - bounds.bottom)
        self._shift = ImageVector(x=dx, y=dy)
        if self._item is not None and self._outline is not None:
            self._item.setPos(self._start_pos.x + dx, self._start_pos.y + dy)
            self._outline.setRect(self._outline_rect(self._shift))

    def _drop(self, scene_pt: ImagePoint) -> None:
        """The button was released after a drag: the label keeps its new place."""
        self._move_to(scene_pt)
        settings = self._settings
        shift = self._shift
        offset = self._default.vector_to(self._start_pos.moved(vector=shift))
        self._end()
        host = self.host
        if settings is None or shift == ImageVector(x=0.0, y=0.0):
            return

        settings.offset = offset
        host.commit()

    def _end(self) -> None:
        """Back to idle, without the outline."""
        outline, self._outline = self._outline, None
        if outline is not None:
            self.host.scene.removeItem(outline)
        super()._end()
        self._settings = None
        self._item = None
