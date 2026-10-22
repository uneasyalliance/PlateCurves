"""The graphics view: zoom, pan, automatic zoom animation, and point picking."""
from PySide6.QtCore import QEasingCurve, QEvent, QPointF, Qt, Signal, QVariantAnimation
from PySide6.QtGui import QColor, QCursor, QPainter, QPen, QPixmap, QTransform
from PySide6.QtWidgets import QApplication, QGraphicsView, QLabel

from .geometry import anchored_center, blend_view
from .style import MARKER_SIZE

WHEEL_ZOOM_STEP = 1.15  # zoom factor of one wheel notch (Ctrl/Cmd + wheel)
AUTO_ZOOM_MS = 1000  # duration of one automatic zoom / pan
ZOOM_MAX = 10.0  # zoom in up to 10 times the baseline size (original size, or the fitted size)
ZOOM_MIN = 0.25  # zoom out to 1/4 of the baseline size


class GraphView(QGraphicsView):
    clicked = Signal(QPointF)  # scene coordinates, emitted only while picking
    hovered = Signal(QPointF, object)  # scene point, viewport QPoint (not emitted while panning)
    left_viewport = Signal()  # pointer left the viewport (not emitted for the other reasons below)
    pointer_left = Signal()  # pointer left the viewport, or a pan started
    context_requested = Signal(object)  # right click: global screen QPoint (not while picking)

    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        # Panning is done by hand (below) so the pointer stays the standard arrow.
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setBackgroundBrush(QColor(60, 60, 60))
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self._picking = False
        self._blocked = False  # picking, but the pointer is where a click would be refused
        self._space_down = False  # Space held: dragging pans
        self._animation = None  # running automatic zoom / pan, if any
        self._pan_start = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # so the arrow keys and Space work
        self._zoom_base = 1.0  # size the zoom limits are measured from (1.0 = original image size)

        # Small tooltip-style readout, positioned by hand (above and right of the pointer)
        self._tip = QLabel(self.viewport())
        self._tip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._tip.setStyleSheet(
            "QLabel { background-color: #ffffe1; color: black; border: 1px solid #767676;"
            " padding: 1px 4px; }"
        )
        self._tip.hide()

    def set_picking(self, on):
        self._picking = on
        self._blocked = False
        self._update_cursor()

    def set_blocked(self, blocked):
        """While picking: show the "not allowed" pointer instead of the crosshair."""
        if blocked != self._blocked:
            self._blocked = blocked
            self._update_cursor()

    def _update_cursor(self):
        """Closed hand while panning, open hand while Space is held, a crosshair while picking
        points (a "not allowed" pointer where a click would be refused), otherwise the standard
        arrow."""
        if self._pan_start is not None:
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self._space_down:
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
        elif self._picking and self._blocked:
            self.viewport().setCursor(Qt.CursorShape.ForbiddenCursor)
        elif self._picking:
            self.viewport().setCursor(self._crosshair_cursor())
        else:
            self.viewport().unsetCursor()  # back to the standard arrow

    def _crosshair_cursor(self):
        """A large crosshair: a thin dark line with a light edge so it shows on any background.
        Its hot spot (the default, the middle of the picture) is where the lines cross."""
        ratio = self.devicePixelRatioF()
        size = MARKER_SIZE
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

    def show_tip(self, text, vp_pos):
        self._tip.setText(text)
        self._tip.adjustSize()
        w, h = self._tip.width(), self._tip.height()
        x = vp_pos.x() + 14
        y = vp_pos.y() - h - 6
        x = max(0, min(x, self.viewport().width() - w))
        y = max(0, min(y, self.viewport().height() - h))
        self._tip.move(x, y)
        self._tip.show()
        self._tip.raise_()

    def hide_tip(self):
        self._tip.hide()

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.Leave:
            self.pointer_left.emit()
            self.left_viewport.emit()
        elif (
            event.type() == QEvent.Type.NativeGesture
            and event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture
        ):
            self.zoom_by(1.0 + event.value())  # trackpad pinch
            event.accept()
            return True
        return super().viewportEvent(event)

    def zoom_scale(self):
        """Current zoom relative to the original image size (1.0 = original pixels)."""
        return self.transform().m11()

    def zoom_by(self, factor):
        """Zoom by a factor. The zoom limits are ZOOM_MIN .. ZOOM_MAX times the baseline size.
        A step that crosses a limit is applied in full, but once a limit has been exceeded
        no further zooming in that direction is allowed."""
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
        self.scale(factor, factor)

    def fit_item(self, item):
        """Fit an item to the window, ignoring the zoom limits."""
        self.stop_animation()
        self.fitInView(item, Qt.AspectRatioMode.KeepAspectRatio)
        self._update_zoom_base()

    def _update_zoom_base(self):
        """The baseline for the zoom limits is the original size, unless the current size is
        outside the limits (it was fitted or zoomed automatically); then the current size
        becomes the baseline."""
        current = self.zoom_scale()
        self._zoom_base = 1.0 if ZOOM_MIN <= current <= ZOOM_MAX else current

    def is_animating(self):
        return self._animation is not None

    def stop_animation(self):
        if self._animation is not None:
            animation, self._animation = self._animation, None
            animation.stop()
            animation.deleteLater()

    def animate_to(self, x, y, bounds, magnification):
        """Smoothly zoom and pan (taking AUTO_ZOOM_MS) to `magnification` times the zoom that
        fits `bounds` (a QRectF) in the window. x and y say what is in the middle of the window
        horizontally and vertically: a scene coordinate, or "low" / "high" to put that edge of
        `bounds` against that edge of the window (see anchored_center)."""
        self.stop_animation()
        view = self.viewport().size()
        if bounds.isEmpty() or view.width() <= 0 or view.height() <= 0:
            return
        fit = min(view.width() / bounds.width(), view.height() / bounds.height())
        start_scale = self.zoom_scale()
        start_center = self.mapToScene(self.viewport().rect().center())
        start = (start_center.x(), start_center.y())
        end_scale = fit * magnification
        end = (
            anchored_center(
                low=bounds.left(), high=bounds.right(), half=view.width() / 2 / end_scale, where=x
            ),
            anchored_center(
                low=bounds.top(), high=bounds.bottom(), half=view.height() / 2 / end_scale, where=y
            ),
        )

        def step(t):
            scale, x, y = blend_view(
                start_scale=start_scale, end_scale=end_scale, start_center=start, end_center=end, t=t
            )
            self.setTransform(QTransform.fromScale(scale, scale))
            self.centerOn(QPointF(x, y))

        animation = QVariantAnimation(self)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setDuration(AUTO_ZOOM_MS)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation.valueChanged.connect(step)
        animation.finished.connect(lambda: self._animation_finished(animation))
        self._animation = animation
        animation.start()

    def _animation_finished(self, animation):
        if self._animation is animation:  # not one that was replaced or stopped
            self._animation = None
            animation.deleteLater()
            self._update_zoom_base()

    def wheelEvent(self, event):
        """Ctrl + wheel (Cmd + wheel on macOS) zooms, Shift + wheel scrolls sideways, and the
        wheel or a trackpad swipe scrolls as usual for the platform."""
        self.pointer_left.emit()  # the readout would be out of date
        self.stop_animation()
        delta = event.angleDelta()
        modifiers = event.modifiers()
        if modifiers & Qt.KeyboardModifier.ControlModifier:  # Cmd on macOS, Ctrl elsewhere
            self.zoom_by(WHEEL_ZOOM_STEP ** (delta.y() / 120))
            event.accept()
        elif modifiers & Qt.KeyboardModifier.ShiftModifier:
            # Some systems already turn Shift + wheel into a sideways wheel; others don't
            amount = delta.x() or delta.y()
            pixels = event.pixelDelta().x() or event.pixelDelta().y()
            bar = self.horizontalScrollBar()
            if not pixels:
                pixels = amount / 120 * QApplication.wheelScrollLines() * bar.singleStep()
            bar.setValue(bar.value() - round(pixels))
            event.accept()
        else:
            super().wheelEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self._space_down = True
                self._update_cursor()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self._space_down = False
                self._update_cursor()
            event.accept()
            return
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event):
        # A released Space key would never be seen
        self._space_down = False
        self._pan_start = None
        self._update_cursor()
        super().focusOutEvent(event)

    def mousePressEvent(self, event):
        left = event.button() == Qt.MouseButton.LeftButton
        if left and self._space_down:  # Space + drag pans
            self.stop_animation()
            self._pan_start = event.position().toPoint()
            self.pointer_left.emit()  # hide the readout while panning
            self._update_cursor()
            event.accept()
            return
        if left and self._picking:
            if self.is_animating():
                event.accept()  # the view is still moving: the click would land in the wrong place
                return
            self.clicked.emit(self.mapToScene(event.position().toPoint()))
            event.accept()
            return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        if not self._picking:
            self.pointer_left.emit()  # hide the readout while the menu is open
            self.context_requested.emit(event.globalPos())
        event.accept()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self._pan_start is not None:
            d = pos - self._pan_start
            self._pan_start = pos
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            event.accept()
            return
        self.hovered.emit(self.mapToScene(pos), pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._pan_start is not None:
            self._pan_start = None
            self._update_cursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)
