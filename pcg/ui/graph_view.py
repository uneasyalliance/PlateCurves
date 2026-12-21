#
#  graph_view.py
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

"""The graphics view: zoom, pan, and point picking. The automatic zoom animation is in view_animation."""
from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, cast

from PySide6.QtCore import (
        QEvent,
        QPoint,
        QPointF,
        QRectF,
        Qt,
        Signal)
from PySide6.QtGui import (
        QColor,
        QContextMenuEvent,
        QCursor,
        QFocusEvent,
        QKeyEvent,
        QMouseEvent,
        QNativeGestureEvent,
        QPainter,
        QPen,
        QPixmap,
        QResizeEvent,
        QWheelEvent)
from PySide6.QtWidgets import (
        QApplication,
        QGraphicsItem,
        QGraphicsScene,
        QGraphicsView,
        QLabel)

from ..calc.gauge_geometry import StepKind
from ..core.aliases import Anchor, GlobalPoint, ImagePoint, ViewportPoint, ViewportSize
from .qt_points import global_point_of, image_point_of, qpoint_of, qpointf, viewport_point_of
from .style import PICK_CURSOR_SIZE
from .view_animation import ViewAnimator

if TYPE_CHECKING:
    from .tools.label_drag import LabelDrag
    from .tools.operating_drag import OperatingDrag

WHEEL_ZOOM_STEP = 1.15  # zoom factor of one wheel notch (Ctrl/Cmd + wheel)
PINCH_MIN_FACTOR = 0.5  # RI#13: one pinch event shrinks the view by at most this much (it is a few % usually)
ZOOM_MAX = 10.0  # zoom in up to 10 times the baseline size (original size, or the fitted size)
ZOOM_MIN = 0.25  # zoom out to 1/4 of the baseline size


class GaugeInput(Protocol):
    """Who takes the keys and the wheel that turn or slide the tangent gauge; each answers True if it used the event
    (it does so only while a grid tangent is being picked)."""

    def gauge_step(self, kind: StepKind, direction: int, fast: bool) -> bool: ...

    def gauge_wheel(self, notches: float, fast: bool = False) -> bool: ...


GAUGE_KEYS = {
        Qt.Key.Key_Left.value: (StepKind.SLIDE, -1),
        Qt.Key.Key_Right.value: (StepKind.SLIDE, 1),
        Qt.Key.Key_Up.value: (StepKind.TURN, 1),
        Qt.Key.Key_Down.value: (StepKind.TURN, -1)}


class GraphView(QGraphicsView):
    clicked = Signal(object)  # an ImagePoint, emitted only while picking
    dragged = Signal(object)  # an ImagePoint: the pointer moved while picking with the left button down
    hovered = Signal(object, object)  # an ImagePoint and a ViewportPoint (not emitted while panning)
    viewport_exited = Signal()  # pointer left the viewport (not emitted for the other reasons below)
    pointer_exited = Signal()  # pointer left the viewport, or a pan started
    context_requested = Signal(object)  # right click: a GlobalPoint (not while picking)
    resized = Signal()  # the view changed size

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        # (setRenderHints replaces the defaults, so the text antialiasing has to be named too: rotated text such as the
        # axis titles is drawn rough without it)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        # Panning is done by hand (below) so the pointer stays the standard arrow.
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setBackgroundBrush(QColor(60, 60, 60))
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self._picking = False
        self._small_cursor = False  # picking with the standard cross-hair pointer, not the large crosshair
        self._arrow_cursor = False  # picking with the standard arrow (the tool draws the target)
        self._blocked = False  # picking, but the pointer is where a click would be refused
        self._space_down = False  # Space held: dragging pans
        self._press_picked = False  # a press was taken while picking, and the button is still down
        self._animator = ViewAnimator(self, on_finished=self._update_zoom_base)  # automatic zoom / pan
        self._pan_start: QPoint | None = None
        self._moving_label = False  # a label is being dragged: the four-arrow pointer
        self.label_drag: LabelDrag | None = None  # set by the main window; gets the left button events
        self.operating_drag: OperatingDrag | None = None  # likewise (the operating point's dot)
        self.gauge_input: GaugeInput | None = None  # set by the main window; gets the gauge's keys and wheel
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # so the arrow keys and Space work
        self._zoom_base = 1.0  # size the zoom limits are measured from (1.0 = original image size)

        # Small tooltip-style readout, positioned by hand (above and right of the pointer)
        self._tip = QLabel(self.viewport())
        self._tip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._tip.setStyleSheet(
                "QLabel { background-color: #ffffe1; color: black; border: 1px solid #767676;"
                " padding: 1px 4px; }")
        self._tip.hide()

    def set_picking(self, on: bool, small_cursor: bool = False, arrow_cursor: bool = False) -> None:
        """Start or stop picking: clicks are sent as `clicked`, and the pointer is a crosshair (a large one,
        or the standard cross-hair pointer if `small_cursor`, or the standard arrow if `arrow_cursor`: the tool
        shows where a click would go)."""
        self._picking = on
        self._small_cursor = small_cursor
        self._arrow_cursor = arrow_cursor
        self._blocked = False
        self._update_cursor()

    def set_moving_label(self, on: bool) -> None:
        """While a label is being moved: the four-arrow pointer."""
        self._moving_label = on
        self._update_cursor()

    def set_blocked(self, blocked: bool) -> None:
        """While picking: show the "not allowed" pointer instead of the crosshair."""
        if blocked != self._blocked:
            self._blocked = blocked
            self._update_cursor()

    def _update_cursor(self) -> None:
        """Closed hand while panning, four arrows while a label is moved, open hand while Space is held, a
        crosshair while picking points (a "not allowed" pointer where a click would be refused), otherwise
        the standard arrow."""
        if self._pan_start is not None:
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self._moving_label:
            self.viewport().setCursor(Qt.CursorShape.SizeAllCursor)
        elif self._space_down:
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
        elif self._picking and self._blocked:
            self.viewport().setCursor(Qt.CursorShape.ForbiddenCursor)
        elif self._picking and self._arrow_cursor:
            self.viewport().unsetCursor()
        elif self._picking and self._small_cursor:
            self.viewport().setCursor(Qt.CursorShape.CrossCursor)
        elif self._picking:
            self.viewport().setCursor(self._crosshair_cursor())
        else:
            self.viewport().unsetCursor()  # back to the standard arrow

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.resized.emit()

    def viewport_extent(self) -> ViewportSize:
        """The size of the viewport in pixels."""
        size = self.viewport().size()
        return ViewportSize(width=float(size.width()), height=float(size.height()))

    def visible_scene_rect(self) -> QRectF:
        """The part of the scene now shown in the view."""
        return self.mapToScene(self.viewport().rect()).boundingRect()

    def global_point(self, point: ImagePoint) -> GlobalPoint:
        """The screen position of an image position."""
        return global_point_of(self.viewport().mapToGlobal(self.mapFromScene(qpointf(point))))

    def viewport_point(self, point: ImagePoint) -> ViewportPoint:
        """Where an image position is in the viewport."""
        p = self.viewportTransform().map(qpointf(point))  # (not mapFromScene: that rounds to whole pixels, and the
        return viewport_point_of(p)  # gauge's half-pixel steps would be lost)

    def scene_point_of_global(self, global_pos: GlobalPoint) -> ImagePoint:
        """A screen position as an image position."""
        return image_point_of(self.mapToScene(self.viewport().mapFromGlobal(qpoint_of(global_pos))))

    def viewport_point_of_global(self, global_pos: GlobalPoint) -> ViewportPoint:
        """A screen position as a viewport position."""
        return viewport_point_of(self.viewport().mapFromGlobal(qpoint_of(global_pos)))

    def _crosshair_cursor(self) -> QCursor:
        """A large crosshair: a thin dark line with a light edge so it shows on any background.
        Its hot spot (the default, the middle of the picture) is where the lines cross."""
        ratio = self.devicePixelRatioF()
        size = PICK_CURSOR_SIZE
        pixmap = QPixmap(round(size * ratio), round(size * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        mid = size / 2  # the middle of the center pixel
        for color, width in ((QColor(255, 255, 255), 3), (QColor(0, 0, 0), 1)):
            pen = QPen(color)
            pen.setWidthF(width)
            painter.setPen(pen)
            painter.drawLine(QPointF(0, mid), QPointF(size, mid))
            painter.drawLine(QPointF(mid, 0), QPointF(mid, size))
        painter.end()
        return QCursor(pixmap)

    def show_tip(self, text: str, vp_pos: ViewportPoint) -> None:
        """Show the tooltip `text` next to viewport position `vp_pos`."""
        self._tip.setText(text)
        self._tip.adjustSize()
        w, h = self._tip.width(), self._tip.height()
        x = int(vp_pos.x) + 14
        y = int(vp_pos.y) - h - 6
        x = max(0, min(x, self.viewport().width() - w))
        y = max(0, min(y, self.viewport().height() - h))
        self._tip.move(x, y)
        self._tip.show()
        self._tip.raise_()

    def hide_tip(self) -> None:
        self._tip.hide()

    def viewportEvent(self, event: QEvent) -> bool:
        gesture = cast(QNativeGestureEvent, event)  # used only when event.type() is NativeGesture
        if event.type() == QEvent.Type.Leave:
            self.pointer_exited.emit()
            self.viewport_exited.emit()
        elif (event.type() == QEvent.Type.NativeGesture
              and gesture.gestureType() == Qt.NativeGestureType.ZoomNativeGesture):
            # trackpad pinch; RI#13: a very fast pinch could give -1 or less, a scale of zero or below
            self.zoom_by(max(PINCH_MIN_FACTOR, 1.0 + gesture.value()))
            event.accept()
            return True

        return super().viewportEvent(event)

    def zoom_scale(self) -> float:
        """Current zoom relative to the original image size (1.0 = original pixels)."""
        return self.transform().m11()

    def zoom_by(self, factor: float, pivot: ImagePoint | None = None) -> None:
        """Zoom by a factor. The zoom limits are ZOOM_MIN .. ZOOM_MAX times the baseline size.
        A step that crosses a limit is applied in full, but once a limit has been exceeded
        no further zooming in that direction is allowed. With a `pivot` (a scene point) that spot stays where it is on
        the screen (first brought to the middle if it is out of view); otherwise the pointer's spot stays."""
        self.stop_animation()
        current = self.zoom_scale()
        if current <= 0:
            return

        lo, hi = self._zoom_base * ZOOM_MIN, self._zoom_base * ZOOM_MAX
        eps = 1e-9
        if factor > 1 and current > hi * (1 + eps):
            return  # already beyond the enlarge limit

        if factor < 1 and current < lo * (1 - eps):
            return  # already beyond the shrink limit

        if pivot is None:
            self.scale(factor, factor)
            return

        spot = qpointf(pivot)
        if not self.viewport().rect().contains(self.mapFromScene(spot)):
            self.centerOn(spot)

        before = self.viewportTransform().map(spot)  # (not mapFromScene: that rounds to whole pixels)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.scale(factor, factor)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        after = self.viewportTransform().map(spot)
        bar_x, bar_y = self.horizontalScrollBar(), self.verticalScrollBar()
        bar_x.setValue(bar_x.value() + round(after.x() - before.x()))
        bar_y.setValue(bar_y.value() + round(after.y() - before.y()))

    def fit_item(self, item: QGraphicsItem) -> None:
        """Fit an item to the window, ignoring the zoom limits."""
        self.stop_animation()
        self.fitInView(item, Qt.AspectRatioMode.KeepAspectRatio)
        self._update_zoom_base()

    def _update_zoom_base(self) -> None:
        """The baseline for the zoom limits is the original size, unless the current size is
        outside the limits (it was fitted or zoomed automatically); then the current size
        becomes the baseline."""
        current = self.zoom_scale()
        self._zoom_base = 1.0 if ZOOM_MIN <= current <= ZOOM_MAX else current

    def is_animating(self) -> bool:
        return self._animator.is_running()

    def stop_animation(self) -> None:
        self._animator.stop()

    def animate_to(
            self,
            x: Anchor,  # what is in the middle of the window: a scene coordinate, or "low" / "high"
            y: Anchor,
            bounds: QRectF,  # scene rectangle to fit
            magnification: float) -> None:  # times the zoom that fits `bounds`
        """Smoothly zoom and pan to `magnification` times the zoom that fits `bounds` (see
        ViewAnimator.start)."""
        self._animator.start(
                x=x,
                y=y,
                bounds=bounds,
                magnification=magnification)

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Ctrl + wheel (Cmd + wheel on macOS) zooms, Shift + wheel scrolls sideways, and the
        wheel or a trackpad swipe scrolls as usual for the platform."""
        self.pointer_exited.emit()  # the readout would be out of date
        self.stop_animation()
        delta = event.angleDelta()
        modifiers = event.modifiers()
        if self._space_down and self.gauge_input is not None:
            # Space + wheel turns the tangent gauge (Shift: ten times as fast); the momentum of a trackpad swipe after
            # the fingers lift is ignored
            momentum = event.phase() == Qt.ScrollPhase.ScrollMomentum
            fast = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
            if self.gauge_input.gauge_wheel(notches=0.0 if momentum else (delta.y() or delta.x()) / 120, fast=fast):
                event.accept()
                return

        if modifiers & Qt.KeyboardModifier.ControlModifier:  # Cmd on macOS, Ctrl elsewhere
            self.zoom_by(WHEEL_ZOOM_STEP ** (delta.y() / 120))
            event.accept()
        elif modifiers & Qt.KeyboardModifier.ShiftModifier:
            # Some systems already turn Shift + wheel into a sideways wheel; others don't
            amount = delta.x() or delta.y()
            pixels: float = event.pixelDelta().x() or event.pixelDelta().y()
            bar = self.horizontalScrollBar()
            if not pixels:
                pixels = amount / 120 * QApplication.wheelScrollLines() * bar.singleStep()
            bar.setValue(bar.value() - round(pixels))
            event.accept()
        else:
            super().wheelEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self._space_down = True
                self._update_cursor()
            event.accept()
            return

        step = GAUGE_KEYS.get(event.key())
        modifiers = event.modifiers()  # (macOS adds "keypad" to the arrow keys, so only the others are looked at)
        others = (
                Qt.KeyboardModifier.ControlModifier
                | Qt.KeyboardModifier.AltModifier
                | Qt.KeyboardModifier.MetaModifier)
        fast = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        if (  step is not None
              and not modifiers & others
              and self.gauge_input is not None
              and self.gauge_input.gauge_step(kind=step[0], direction=step[1], fast=fast)):
            event.accept()  # the arrow keys slide and turn the tangent gauge (instead of scrolling the view)
            return

        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self._space_down = False
                self._update_cursor()
            event.accept()
            return

        super().keyReleaseEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        # A released Space key would never be seen
        self._space_down = False
        self._pan_start = None
        self._press_picked = False
        if self.label_drag is not None:
            self.label_drag.cancel()
        if self.operating_drag is not None:
            self.operating_drag.cancel()
        self._update_cursor()
        super().focusOutEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        left = event.button() == Qt.MouseButton.LeftButton
        if left and self._space_down:  # Space + drag pans
            self.stop_animation()
            self._pan_start = event.position().toPoint()
            self.pointer_exited.emit()  # hide the readout while panning
            self._update_cursor()
            event.accept()
            return

        dot_drag = self.operating_drag
        if left and not self._picking and dot_drag is not None:
            pos = event.position().toPoint()
            if dot_drag.on_press(viewport_point_of(pos)):
                self.pointer_exited.emit()  # hide the readout
                event.accept()
                return

        drag = self.label_drag
        if left and not self._picking and drag is not None:
            pos = event.position().toPoint()
            if drag.on_press(scene_pt=self.scene_pos(pos), viewport_pt=viewport_point_of(pos)):
                self.pointer_exited.emit()  # hide the readout
                event.accept()
                return

        if left and self._picking:
            if self.is_animating():
                event.accept()  # the view is still moving: the click would land in the wrong place
                return

            self._press_picked = True  # (dragging goes on telling where the pointer is, see mouseMoveEvent)
            self.clicked.emit(self.scene_pos(event.position().toPoint()))
            event.accept()
            return

        super().mousePressEvent(event)

    def focus_view(self) -> None:
        """Take the keyboard focus (the arrow keys, Space and Enter of a grid tangent session need it here)."""
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def scene_pos(self, viewport_pos: QPoint) -> ImagePoint:
        return image_point_of(self.mapToScene(viewport_pos))

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        drag = self.label_drag
        dot_drag = self.operating_drag
        moving = (drag is not None and drag.active) or (dot_drag is not None and dot_drag.active)
        if not self._picking and not moving:
            self.pointer_exited.emit()  # hide the readout while the menu is open
            self.context_requested.emit(global_point_of(event.globalPos()))
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        if self._pan_start is not None:
            d = pos - self._pan_start
            self._pan_start = pos
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            event.accept()
            return

        dot_drag = self.operating_drag
        if dot_drag is not None and dot_drag.active:
            if dot_drag.on_move(viewport_point_of(pos)):
                event.accept()
                return

        drag = self.label_drag
        if drag is not None and drag.active:
            if drag.on_move(scene_pt=self.scene_pos(pos), viewport_pt=viewport_point_of(pos)):
                event.accept()
                return

        if self._press_picked and self._picking and event.buttons() & Qt.MouseButton.LeftButton:
            self.dragged.emit(self.scene_pos(pos))
            event.accept()
            return

        self.hovered.emit(self.scene_pos(pos), viewport_point_of(pos))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._press_picked = False
        dot_drag = self.operating_drag
        if event.button() == Qt.MouseButton.LeftButton and dot_drag is not None and dot_drag.active:
            release = event.position().toPoint()
            dot_drag.on_release(viewport_point_of(release))
            event.accept()
            return

        drag = self.label_drag
        if event.button() == Qt.MouseButton.LeftButton and drag is not None and drag.active:
            drag.on_release(self.scene_pos(event.position().toPoint()))
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton and self._pan_start is not None:
            self._pan_start = None
            self._update_cursor()
            event.accept()
            return

        super().mouseReleaseEvent(event)
