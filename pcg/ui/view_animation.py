#
#  view_animation.py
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

"""The automatic zoom / pan of the graph view: one smooth animation at a time."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import (
        QEasingCurve,
        QRectF,
        QVariantAnimation)
from PySide6.QtGui import QTransform

from ..core.aliases import Anchor, ImagePoint
from ..core.geometry import anchored_center, blend_view
from .qt_points import qpointf

if TYPE_CHECKING:
    from .graph_view import GraphView

AUTO_ZOOM_MS = 1000  # duration of one automatic zoom / pan


class ViewAnimator:
    """Animates `view` (a QGraphicsView that also has `zoom_scale()`) to a new zoom and center.
    `on_finished()` is called when an animation ends by itself (not when it is stopped or replaced)."""

    def __init__(self, view: GraphView, on_finished: Callable[[], None]) -> None:
        self._view = view
        self._on_finished = on_finished
        self._animation: QVariantAnimation | None = None

    def is_running(self) -> bool:
        return self._animation is not None

    def stop(self) -> None:
        if self._animation is not None:
            animation, self._animation = self._animation, None
            animation.stop()
            animation.deleteLater()

    def start(
            self,
            x: Anchor,  # what is in the middle of the window: a scene coordinate, or "low" / "high"
            y: Anchor,
            bounds: QRectF,  # scene rectangle to fit
            magnification: float) -> None:  # times the zoom that fits `bounds`
        """Smoothly zoom and pan (taking AUTO_ZOOM_MS) to `magnification` times the zoom that
        fits `bounds` (a QRectF) in the window. x and y say what is in the middle of the window
        horizontally and vertically: a scene coordinate, or "low" / "high" to put that edge of
        `bounds` against that edge of the window (see anchored_center)."""

        def step(t: float) -> None:
            scale, center = blend_view(
                    start_scale=start_scale,
                    end_scale=end_scale,
                    start_center=start,
                    end_center=end,
                    t=t)
            view.setTransform(QTransform.fromScale(scale, scale))
            view.centerOn(qpointf(center))

        self.stop()
        view = self._view
        size = view.viewport().size()
        if bounds.isEmpty() or size.width() <= 0 or size.height() <= 0:
            return

        fit = min(size.width() / bounds.width(), size.height() / bounds.height())
        start_scale = view.zoom_scale()
        start_center = view.mapToScene(view.viewport().rect().center())
        start = ImagePoint(x=start_center.x(), y=start_center.y())
        assert magnification > 0  # RI#21: the callers zoom by fixed factors above zero
        end_scale = fit * magnification
        end_x = anchored_center(
                low=bounds.left(),
                high=bounds.right(),
                half=size.width() / 2 / end_scale,
                where=x)
        end_y = anchored_center(
                low=bounds.top(),
                high=bounds.bottom(),
                half=size.height() / 2 / end_scale,
                where=y)
        end = ImagePoint(x=end_x, y=end_y)

        animation = QVariantAnimation(view)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setDuration(AUTO_ZOOM_MS)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation.valueChanged.connect(step)
        animation.finished.connect(lambda: self._finished(animation))
        self._animation = animation
        animation.start()

    def _finished(self, animation: QVariantAnimation) -> None:
        current = self._animation
        if current is not None and current is animation:  # not one that was replaced or stopped
            self._animation = None
            current.deleteLater()
            self._on_finished()
