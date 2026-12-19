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
from typing import Any, Literal, NamedTuple

Point = tuple[float, float]  # (x, y)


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


class Segment(NamedTuple):
    """A straight piece between two points."""
    start: Point
    end: Point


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
