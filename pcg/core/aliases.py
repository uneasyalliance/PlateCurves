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
from typing import Any, Generic, Literal, NamedTuple, TypeVar

Point = tuple[float, float]  # (x, y): a vector, a size or an offset; a position is one of the three frame types below


# The frames a position can be in. They are told apart by type, so that mypy refuses a position given in the wrong
# frame; each frame has its own conversions (`AxisCalibration.to_image` / `to_data`, `GraphView.viewport_point`, ...).
class ImagePoint(NamedTuple):
    """A position in image pixels: the pixels of the loaded scan, x to the right and y down from its top left
    corner (pixel i spans i..i+1). These are also the scene's coordinates, and the frame the axis points are saved
    in. It does not change with the zoom or pan."""
    x: float
    y: float


class ViewportPoint(NamedTuple):
    """A position in viewport pixels: the pixels of the graph view's drawing area (its top left corner is (0, 0)),
    as it is now zoomed and panned. The pointer, the sizes measured in pixels (hit distances, minimum spacing) and
    the gauge's steps are in this frame. Not rounded to whole pixels."""
    x: float
    y: float


class DataPoint(NamedTuple):
    """A position in the graph's data units: `x` along its X axis, `y` along its Y axis (now plate volts and plate
    milliamps), as read off the calibrated axes. `AxisCalibration` converts it to and from image pixels."""
    x: float
    y: float


# For code that works in any one frame (`point_segment_distance`, `nearest_axis_point`, `Segment`). It is constrained to
# exactly the three position types, not bound to `tuple`: within one call or one `Segment[...]` it is solved to a single
# one of them, so mypy rejects mixing frames, which as plain tuples would compare equal and pass.
FramePoint = TypeVar("FramePoint", ImagePoint, ViewportPoint, DataPoint)


class Rect(NamedTuple):
    """A rectangle."""
    left: float
    top: float
    right: float
    bottom: float


class Line(NamedTuple):
    """A straight line from (x1, y1) to (x2, y2)."""
    x1: float
    y1: float
    x2: float
    y2: float


class Segment(NamedTuple, Generic[FramePoint]):
    """A straight piece between two points of the same frame, `Segment[ImagePoint]` for example."""
    start: FramePoint
    end: FramePoint


class Directions(NamedTuple):
    """The unit vectors along the X axis and along the Y axis."""
    x: Point
    y: Point


class DataRange(NamedTuple):
    """The data covered by the plot rectangle."""
    x_low: float
    y_low: float
    x_high: float
    y_high: float


JsonDict = dict[str, Any]  # the contents of a JSON file
Anchor = float | Literal["low", "high"]  # a scene coordinate, or the low / high end of the range
