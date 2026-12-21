#
#  qt_points.py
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

"""The Qt side of the coordinate frames (see .claude/docs/architecture.md): our position types to and from Qt's points.
Everything above `GraphView` uses `ImagePoint` and `ViewportPoint`; Qt's `QPointF` / `QPoint` are made here, where
something is drawn or a Qt event is read, and a `GlobalPoint` is turned back into a `QPoint` only for Qt
(`menu.exec`, `mapFromGlobal`, `screenAt`)."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF
from PySide6.QtGui import QImage

from ..core.aliases import GlobalPoint, ImagePoint, ImageSize, Rect, ViewportPoint


def qpointf(point: ImagePoint) -> QPointF:
    """A scene position (image pixels) as the QPointF Qt's scene items and view take."""
    return QPointF(point.x, point.y)


def image_size_of(image: QImage) -> ImageSize:
    """The size of an image, in image pixels."""
    return ImageSize(width=image.width(), height=image.height())


def image_point_of(qpoint: QPointF) -> ImagePoint:
    """A scene QPointF (what Qt's `mapToScene` gives) as an image position."""
    return ImagePoint(x=qpoint.x(), y=qpoint.y())


def viewport_point_of(qpoint: QPoint | QPointF) -> ViewportPoint:
    """A position in the viewport's own coordinates (an event's position, `mapFromGlobal`) as a viewport position."""
    return ViewportPoint(x=qpoint.x(), y=qpoint.y())


def image_rect_of(qrect: QRectF) -> Rect[ImagePoint]:
    """A rectangle in the scene (`sceneBoundingRect()`) as a rectangle in image pixels."""
    return Rect(
            top_left=ImagePoint(x=qrect.left(), y=qrect.top()),
            bottom_right=ImagePoint(x=qrect.right(), y=qrect.bottom()))


def global_point_of(qpoint: QPoint | QPointF) -> GlobalPoint:
    """A global desktop position (`globalPos()`, `mapToGlobal`) as a `GlobalPoint`."""
    return GlobalPoint(x=qpoint.x(), y=qpoint.y())


def qpoint_of(point: GlobalPoint) -> QPoint:
    """A `GlobalPoint` as Qt's `QPoint`, rounded to whole pixels."""
    return QPoint(round(point.x), round(point.y))


def global_rect_of(qrect: QRect) -> Rect[GlobalPoint]:
    """A rectangle in global desktop coordinates (a monitor's `availableGeometry()`)."""
    return Rect(
            top_left=GlobalPoint(x=qrect.left(), y=qrect.top()),
            bottom_right=GlobalPoint(x=qrect.right(), y=qrect.bottom()))
