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
