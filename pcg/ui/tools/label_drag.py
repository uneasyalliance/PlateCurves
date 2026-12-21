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

"""Moving a label by press-and-hold, then drag.

To avoid moving a label by accident, the mouse button has to be held down on the label for a moment (HOLD_MS)
without the pointer leaving the spot. The label then gets an outline and the pointer turns into the four-arrow
move pointer; moving the pointer now drags the label (kept on the image), and releasing the button leaves it
there. Esc cancels (the label goes back). A press that is released early, or that moves away before the time is
up, does nothing at all.

`LabelDrag(host)`: the host is the main window; it provides `doc`, `image`, `scene`, `view`
(`set_moving_label(on)`, `is_animating()`), `overlay` (`label_at(point)`, `label_geometry(ref)`), `mode`
(`can_edit_labels()`), `commit(message=)`, `redraw_overlays()`. The view forwards the left button presses, moves and
releases, as scene and viewport positions (x, y); each method answers True if the event was used."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from enum import Enum, auto
from typing import TYPE_CHECKING, Protocol

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QApplication, QGraphicsRectItem, QGraphicsSimpleTextItem

from ...core import labels
from ...core.aliases import ImagePoint, Point, Rect, ViewportPoint
from ...core.labels import LabelRef
from ..qt_points import image_point_of
from ..style import MARKER_COLOR, Z_MARKER, cosmetic_pen

if TYPE_CHECKING:
    from ..main_window import MainWindow

HOLD_MS = 350  # how long the button has to be held on a label before it can be dragged
OUTLINE_WIDTH = 1.5  # screen pixels


class Timer(Protocol):
    def start(self) -> None: ...

    def stop(self) -> None: ...


def qt_timer(callback: Callable[[], None]) -> Timer:
    """A one-shot timer that calls `callback` HOLD_MS after start()."""
    timer = QTimer()  # RI#23: no Qt parent (kept alive by its owner, LabelDrag / OperatingDrag)
    timer.setSingleShot(True)
    timer.setInterval(HOLD_MS)
    timer.timeout.connect(callback)
    return timer


class DragState(Enum):
    IDLE = auto()
    PENDING = auto()  # the button is down on a label; waiting for the hold time to pass
    ARMED = auto()  # held long enough: outlined, the pointer is the move pointer, a move starts the drag
    DRAGGING = auto()


class LabelDrag:
    def __init__(
            self,
            host: MainWindow,
            make_timer: Callable[[Callable[[], None]], Timer] = qt_timer,
            drag_distance: Callable[[], int] = QApplication.startDragDistance) -> None:
        self.host = host
        self.state = DragState.IDLE
        self._drag_distance = drag_distance
        self._timer = make_timer(self._held)
        self._ref: LabelRef | None = None
        self._pressed_at = ImagePoint(x=0.0, y=0.0)  # scene position of the press
        self._pressed_in_viewport = ViewportPoint(x=0.0, y=0.0)
        self._item: QGraphicsSimpleTextItem | None = None  # the text item being moved
        self._start_pos = ImagePoint(x=0.0, y=0.0)  # where it was when armed
        self._default = ImagePoint(x=0.0, y=0.0)  # where it would be unmoved
        self._bounds = Rect(
                left=0.0,
                top=0.0,
                right=0.0,
                bottom=0.0)  # its scene rectangle when armed
        self._shift: Point = (0.0, 0.0)  # how far it has been moved (after keeping it on the image)
        self._outline: QGraphicsRectItem | None = None  # the outline item in the scene

    @property
    def active(self) -> bool:
        """True from the press on a label until the button is released (or Esc)."""
        return self.state is not DragState.IDLE

    # ---- the mouse
    def on_press(self, scene_pt: ImagePoint, viewport_pt: ViewportPoint) -> bool:
        host = self.host
        if self.active:
            return True  # (a second button pressed meanwhile)

        if host.image is None or host.view.is_animating() or not host.mode.can_edit_labels():
            return False

        ref = host.overlay.label_at(scene_pt)
        if ref is None:
            return False

        self.state = DragState.PENDING
        self._ref = ref
        self._pressed_at, self._pressed_in_viewport = scene_pt, viewport_pt
        self._timer.start()
        return True

    def on_move(self, scene_pt: ImagePoint, viewport_pt: ViewportPoint) -> bool:
        if self.state is DragState.PENDING:
            moved = max(
                    abs(viewport_pt.x - self._pressed_in_viewport.x),
                    abs(viewport_pt.y - self._pressed_in_viewport.y))
            if moved > self._drag_distance():  # moved away before the time was up: not a drag
                self._end()
                return False

            return True

        if self.state is DragState.ARMED:
            self.state = DragState.DRAGGING
        if self.state is DragState.DRAGGING:
            self._move_to(scene_pt)
            return True

        return False

    def on_release(self, scene_pt: ImagePoint) -> bool:
        state = self.state
        if state is DragState.IDLE:
            return False

        if state is DragState.DRAGGING:
            self._move_to(scene_pt)
            self._finish()
        else:
            self._end()

        return True

    def handle_escape(self) -> bool:
        """Esc: the label goes back. True if a drag was cancelled."""
        if self.state in (DragState.ARMED, DragState.DRAGGING):
            self.cancel()
            return True

        return False

    def cancel(self) -> None:
        """Stop without moving anything (the label is drawn again where the document has it)."""
        if not self.active:
            return  # (nothing to undo; at shutdown the timer may already be deleted, so it must not be touched)

        was_armed = self.state in (DragState.ARMED, DragState.DRAGGING)
        self._end()
        if was_armed:
            self.host.redraw_overlays()

    # ---- the steps
    def _held(self) -> None:
        """The hold time is up: outline the label (if it is still there) and show the move pointer."""
        if self.state is not DragState.PENDING or self._ref is None:
            return

        found = self.host.overlay.label_geometry(self._ref)
        if found is None:
            self._end()
            return

        item, self._default = found
        self._item = item
        self._start_pos = image_point_of(item.pos())
        rect = item.sceneBoundingRect()
        self._bounds = Rect(
                left=rect.left(),
                top=rect.top(),
                right=rect.right(),
                bottom=rect.bottom())
        self._shift = (0.0, 0.0)
        self.state = DragState.ARMED
        outline = self.host.scene.addRect(self._outline_rect(dx=0.0, dy=0.0), self._dashed_pen())
        outline.setZValue(Z_MARKER)
        self._outline = outline
        self.host.view.set_moving_label(True)

    @staticmethod
    def _dashed_pen() -> QPen:
        pen = cosmetic_pen(color=MARKER_COLOR, width=OUTLINE_WIDTH)
        pen.setStyle(Qt.PenStyle.DashLine)
        return pen

    def _outline_rect(self, dx: float, dy: float) -> QRectF:
        """The outline around the label, moved by (dx, dy): a little beyond the text, as far as the background."""
        left, top, right, bottom = self._bounds
        pad = self.host.overlay.label_pad()
        return QRectF(
                left + dx - pad,
                top + dy - pad,
                right - left + 2 * pad,
                bottom - top + 2 * pad)

    def _move_to(self, scene_pt: ImagePoint) -> None:
        """Move the label with the pointer, keeping it on the image."""
        image = self.host.image
        assert image is not None
        left, top, right, bottom = self._bounds
        # RI#21: a label larger than the image (not met: labels are small next to a scan) can't stay on it; the
        # limits then cross and it is held at the far edge instead
        dx = min(max(scene_pt.x - self._pressed_at.x, -left), image.width() - right)
        dy = min(max(scene_pt.y - self._pressed_at.y, -top), image.height() - bottom)
        self._shift = (dx, dy)
        if self._item is not None and self._outline is not None:
            self._item.setPos(self._start_pos.x + dx, self._start_pos.y + dy)
            self._outline.setRect(self._outline_rect(dx=dx, dy=dy))

    def _finish(self) -> None:
        """The button was released after a drag: the label keeps its new place."""
        ref = self._ref
        dx, dy = self._shift
        offset = (self._start_pos.x + dx - self._default.x, self._start_pos.y + dy - self._default.y)
        self._end()
        host = self.host
        if ref is None or (dx, dy) == (0.0, 0.0):
            return

        current = labels.placement(doc=host.doc, ref=ref)
        labels.set_placement(
                doc=host.doc,
                ref=ref,
                new=replace(current, dx_px=offset[0], dy_px=offset[1]))
        host.commit()

    def _end(self) -> None:
        """Back to idle: stop the timer, drop the outline, restore the pointer."""
        self._timer.stop()
        outline, self._outline = self._outline, None
        if outline is not None:
            self.host.scene.removeItem(outline)
            self.host.view.set_moving_label(False)
        self.state = DragState.IDLE
        self._ref = None
        self._item = None
