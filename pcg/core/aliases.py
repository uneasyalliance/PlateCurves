#
#  aliases.py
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

"""Type aliases shared by the modules."""
from __future__ import annotations

import math
from typing import Any, Generic, Literal, NamedTuple, TypeVar


class ViewportSize(NamedTuple):
    """The size of the graph view's viewport, in screen pixels (not a position or a vector)."""
    width: float
    height: float


class GlobalSize(NamedTuple):
    """The size of a popup in screen pixels, as it is placed among the monitors with `GlobalPoint`s."""
    width: float
    height: float


class ImageSize(NamedTuple):
    """The size of the imported image, in image pixels (not a position or a vector)."""
    width: int
    height: int


# A vector is a displacement or a direction: the difference of two positions of one frame, or a unit vector along a
# line. It depends on the frame's axes and scale, so it has its own type for each frame that has them in use.
class ImageVector(NamedTuple):
    """A displacement or direction in image pixels (x to the right, y down), in the scan's orientation: the unit
    vectors along the axes, the direction of a grid tangent, a label's offset."""
    x: float
    y: float

    def scaled(self, factor: float) -> ImageVector:
        """This vector `factor` times as long."""
        return ImageVector(x=self.x * factor, y=self.y * factor)

    def plus(self, other: ImageVector) -> ImageVector:
        """The two displacements one after the other. (`+` would join the tuples.)"""
        return ImageVector(x=self.x + other.x, y=self.y + other.y)

    def dot_product(self, other: ImageVector) -> float:
        return self.x * other.x + self.y * other.y

    @property
    def length(self) -> float:
        return math.hypot(self.x, self.y)

    @property
    def angle_deg(self) -> float:
        """The direction, in degrees counterclockwise on the screen from the direction to the right."""
        return math.degrees(math.atan2(0.0 - self.y, self.x))  # (y is down; 0.0 - y is never a negative zero)


class ViewportVector(NamedTuple):
    """A displacement or direction in viewport pixels, as the view is now zoomed and panned: the direction of a load
    line as it looks on the screen, the pointer's distance from the gauge's center."""
    x: float
    y: float

    def scaled(self, factor: float) -> ViewportVector:
        """This vector `factor` times as long."""
        return ViewportVector(x=self.x * factor, y=self.y * factor)

    def dot_product(self, other: ViewportVector) -> float:
        return self.x * other.x + self.y * other.y

    @property
    def length(self) -> float:
        return math.hypot(self.x, self.y)


# The frames a position can be in. They are told apart by type, so that mypy refuses a position given in the wrong
# frame; each frame has its own conversions (`AxisCalibration.to_image` / `to_data`, `GraphView.viewport_point`, ...).
class ImagePoint(NamedTuple):
    """A position in image pixels: the pixels of the loaded scan, x to the right and y down from its top left
    corner (pixel i spans i..i+1). These are also the scene's coordinates, and the frame the axis points are saved
    in. It does not change with the zoom or pan."""
    x: float
    y: float

    def moved(self, vector: ImageVector, factor: float = 1.0) -> ImagePoint:
        """The position `factor` times `vector` away from this one."""
        return ImagePoint(x=self.x + factor * vector.x, y=self.y + factor * vector.y)

    def vector_to(self, other: ImagePoint) -> ImageVector:
        """The displacement from this position to `other`."""
        return ImageVector(x=other.x - self.x, y=other.y - self.y)


class ViewportPoint(NamedTuple):
    """A position in viewport pixels: the pixels of the graph view's drawing area (its top left corner is (0, 0)),
    as it is now zoomed and panned. The pointer, the sizes measured in pixels (hit distances, minimum spacing) and
    the gauge's steps are in this frame. Not rounded to whole pixels."""
    x: float
    y: float

    def moved(self, vector: ViewportVector, factor: float = 1.0) -> ViewportPoint:
        """The position `factor` times `vector` away from this one."""
        return ViewportPoint(x=self.x + factor * vector.x, y=self.y + factor * vector.y)

    def vector_to(self, other: ViewportPoint) -> ViewportVector:
        """The displacement from this position to `other`."""
        return ViewportVector(x=other.x - self.x, y=other.y - self.y)


class DataPoint(NamedTuple):
    """A position in the graph's data units: `x` along its X axis, `y` along its Y axis, as read off the calibrated
    axes. `AxisCalibration` converts it to and from image pixels."""
    x: float
    y: float


class AxisFramePoint(NamedTuple):
    """A position in the frame of the axes: its distances from the origin in image pixels, each positive toward that
    axis's reference point. So `x` is also the distance from the Y axis line, and `y` that from the X axis line.
    `AxisCalibration.along_axes` makes one from an `ImagePoint`."""
    x: float
    y: float


class GlobalPoint(NamedTuple):
    """A position on the desktop, which spans all the monitors (screen coordinates): (0, 0) is the primary monitor's top
    left corner, so a monitor to its left or above it has negative coordinates. For a popup's place, a right-click's
    place and a monitor's available area. It is Qt's `QPoint` frame, kept as our type only where it is computed with
    (`popup_position`)."""
    x: float
    y: float


# For code that works in any one frame (`clip_segment`, `nearest_axis_point`, `Segment`, `Rect`). It is
# constrained to exactly these four position types (not `AxisFramePoint`, which no such code takes), not bound to `tuple`: within one call or one `Segment[...]` it is
# solved to a single one of them, so mypy rejects mixing frames, which as plain tuples would compare equal and pass.
FramePoint = TypeVar("FramePoint", ImagePoint, ViewportPoint, DataPoint, GlobalPoint)


# For code that works with a vector of either frame (`perpendicular`: the picture angle at right angles to it).
FrameVector = TypeVar("FrameVector", ImageVector, ViewportVector)


def assert_same_frame(*points: tuple[float, float]) -> None:
    """The check at run time for what mypy checks before it: all `points` are of one frame type (they compare equal as
    plain tuples whatever their frame, so a mix would otherwise go unnoticed). For the helpers that take any frame."""
    assert len({type(point) for point in points}) == 1, points


class Segment(NamedTuple, Generic[FramePoint]):
    """A straight piece between two points of the same frame, `Segment[ImagePoint]` for example."""
    start: FramePoint
    end: FramePoint

    @property
    def middle(self) -> FramePoint:
        """The point halfway along, in the same frame."""
        return type(self.start)(x=(self.start.x + self.end.x) / 2, y=(self.start.y + self.end.y) / 2)


class Rect(NamedTuple, Generic[FramePoint]):
    """A rectangle between two corners of the same frame, `Rect[ImagePoint]` for example. `top_left` holds `left` and
    `top`, `bottom_right` holds `right` and `bottom`, numerically `left <= right` and `top <= bottom` (so in the data
    frame `top` is the lower current)."""
    top_left: FramePoint
    bottom_right: FramePoint

    @property
    def left(self) -> float:
        return self.top_left[0]

    @property
    def top(self) -> float:
        return self.top_left[1]

    @property
    def right(self) -> float:
        return self.bottom_right[0]

    @property
    def bottom(self) -> float:
        return self.bottom_right[1]


class Directions(NamedTuple):
    """The unit vectors along the X axis and along the Y axis."""
    x: ImageVector
    y: ImageVector


JsonDict = dict[str, Any]  # the contents of a JSON file
Anchor = float | Literal["low", "high"]  # a scene coordinate, or the low / high end of the range
