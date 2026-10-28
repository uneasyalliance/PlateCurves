"""Axis calibration: the axes of the graph on the image (a rectangle that may be tilted), and the
conversion between image pixels and data values. No Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from . import STR
from .aliases import DataRange, Directions, JsonDict, Point
from .display import Placement

# Shortest allowed axis, as a fraction of the image width (X axis) or height (Y axis): short
# reference distances make the calibration less accurate.
MIN_AXIS_FRACTION = 0.2


def axis_directions(angle: float) -> Directions:
    """Unit vectors (x, y) of the X axis and of the Y axis for a scan tilt of `angle` degrees
    (counterclockwise as seen on the screen), in image pixel coordinates (y points down). The
    Y axis is the X axis turned 90 degrees counterclockwise: straight up when angle is 0."""
    a = math.radians(angle)
    ux, uy = math.cos(a), -math.sin(a)
    return Directions(x=(ux, uy), y=(uy, -ux))


@dataclass
class AxisCalibration:
    """The axes of the graph on the image: a rectangle that may be tilted (a tilted scan).

    All positions and lengths are in image pixels: scene coordinates, where one unit is one
    pixel of the image, x grows to the right and y grows downward (the pixel at column i, row j
    spans i..i+1, j..j+1). Nothing here depends on the zoom or the window.

    ox, oy      origin point
    angle       direction of the X axis from the origin, in degrees, counterclockwise as seen on
                the screen (0 = to the right; a scan whose X axis climbs to the right is positive)
    x_len       distance from the origin to the X reference point (greater than 0)
    y_len       signed distance from the origin to the Y reference point, along the Y axis (the
                X axis turned 90 degrees counterclockwise); negative = on the other side
    x0, y0      data values (volts, mA) at the origin
    x1          volts at the X reference point
    y1          mA at the Y reference point
    visible     False = the two axis lines (with their tick marks) are hidden
    numbers_visible  False = the tick numbers are hidden
    titles_visible   False = both axis titles are hidden
    x_title     where the X axis title (the units label) has been moved to, and its background
    y_title     the same for the Y axis title
    """

    ox: float
    oy: float
    angle: float
    x_len: float
    y_len: float
    x0: float
    y0: float
    x1: float
    y1: float
    visible: bool = True
    numbers_visible: bool = True
    titles_visible: bool = True
    x_title: Placement = Placement()
    y_title: Placement = Placement()

    def to_dict(self) -> JsonDict:
        data: JsonDict = {k: getattr(self, k) for k in AXIS_FIELDS}
        data["visible"] = self.visible
        data["numbers_visible"] = self.numbers_visible
        data["titles_visible"] = self.titles_visible
        data["x_title"] = self.x_title.to_dict()
        data["y_title"] = self.y_title.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: JsonDict) -> AxisCalibration:
        """From the saved form (the data must already have passed validate_document())."""
        # (a file from before the three settings: "visible": false hid the numbers and titles too)
        older_hidden = data.get("visible", True) is False and "numbers_visible" not in data
        return cls(
                ox=float(data["ox"]),
                oy=float(data["oy"]),
                angle=float(data["angle"]),
                x_len=float(data["x_len"]),
                y_len=float(data["y_len"]),
                x0=float(data["x0"]),
                y0=float(data["y0"]),
                x1=float(data["x1"]),
                y1=float(data["y1"]),
                visible=data.get("visible", True),
                numbers_visible=data.get("numbers_visible", not older_hidden),
                titles_visible=data.get("titles_visible", not older_hidden),
                x_title=Placement.from_dict(data.get("x_title")),
                y_title=Placement.from_dict(data.get("y_title")))

    def validate(self) -> None:
        numbers = (
                self.ox,
                self.oy,
                self.angle,
                self.x_len,
                self.y_len,
                self.x0,
                self.y0,
                self.x1,
                self.y1)
        if not all(math.isfinite(n) for n in numbers):
            raise ValueError(STR.AXES_NOT_FINITE)

        if self.x_len < 1e-6 or abs(self.y_len) < 1e-6 or self.x1 == self.x0 or self.y1 == self.y0:
            raise ValueError(STR.AXES_NOT_DISTINCT)

    def directions(self) -> Directions:
        """Unit vectors of the X axis and of the Y axis (see axis_directions)."""
        return axis_directions(self.angle)

    def x_end(self) -> Point:
        """The X reference point, (x, y) in image pixels."""
        (ux, uy), _ = self.directions()
        return self.ox + self.x_len * ux, self.oy + self.x_len * uy

    def y_end(self) -> Point:
        """The Y reference point, (x, y) in image pixels."""
        _, (vx, vy) = self.directions()
        return self.ox + self.y_len * vx, self.oy + self.y_len * vy

    def axis_points(self) -> dict[str, Point]:
        """The three axis points by name ("origin", "x", "y"), each (x, y) in image pixels."""
        return {"origin": (self.ox, self.oy),
                "x": self.x_end(),
                "y": self.y_end()}

    def corners(self) -> list[Point]:
        """The four corners of the plot rectangle (origin, X end, far corner, Y end), (x, y) each."""
        (ux, uy), (vx, vy) = self.directions()
        fx = self.ox + self.x_len * ux + self.y_len * vx
        fy = self.oy + self.x_len * uy + self.y_len * vy
        return [(self.ox, self.oy),
                self.x_end(),
                (fx, fy),
                self.y_end()]

    def data_range(self) -> DataRange:
        """(x_low, y_low, x_high, y_high): the data covered by the plot rectangle."""
        x_lo, x_hi = sorted((self.x0, self.x1))
        y_lo, y_hi = sorted((self.y0, self.y1))
        return DataRange(x_low=x_lo, y_low=y_lo, x_high=x_hi, y_high=y_hi)

    # data -> image pixels
    def to_image(self, volts: float, ma: float) -> Point:
        """Image position (x, y) of a data point."""
        (ux, uy), (vx, vy) = self.directions()
        s = (volts - self.x0) / (self.x1 - self.x0) * self.x_len  # distance along the X axis
        t = (ma - self.y0) / (self.y1 - self.y0) * self.y_len  # distance along the Y axis
        return self.ox + s * ux + t * vx, self.oy + s * uy + t * vy

    # image pixels -> data (use these for any later point/line/curve tools)
    def to_data(self, px: float, py: float) -> Point:
        """Data point (volts, mA) at an image position."""
        (ux, uy), (vx, vy) = self.directions()
        dx, dy = px - self.ox, py - self.oy
        s = dx * ux + dy * uy
        t = dx * vx + dy * vy
        return (self.x0 + s / self.x_len * (self.x1 - self.x0),
                self.y0 + t / self.y_len * (self.y1 - self.y0))

    def contains(self, px: float, py: float) -> bool:
        """True if the image position is inside the plot rectangle."""
        (ux, uy), (vx, vy) = self.directions()
        dx, dy = px - self.ox, py - self.oy
        s = dx * ux + dy * uy
        t = dx * vx + dy * vy
        return 0 <= s <= self.x_len and min(0.0, self.y_len) <= t <= max(0.0, self.y_len)

    # Moving a point. Each returns a changed copy. (x, y) is the new image position of the point.
    def with_origin_at(self, x: float, y: float) -> AxisCalibration:
        """The whole rectangle moved so that the origin is at (x, y) (angle and lengths stay)."""
        return replace(self, ox=x, oy=y)

    def with_x_end_at(self, x: float, y: float) -> AxisCalibration:
        """The X reference point moved to (x, y): the angle and X length follow it, and the Y axis
        turns with the X axis, keeping its length."""
        return replace(
                self,
                angle=math.degrees(math.atan2(self.oy - y, x - self.ox)),
                x_len=math.hypot(x - self.ox, y - self.oy))

    def with_y_end_at(self, x: float, y: float) -> AxisCalibration:
        """The Y reference point moved to (x, y): the Y axis (and so the angle) and Y length follow
        it, and the X axis turns with the Y axis, keeping its length and its side."""
        dx, dy = x - self.ox, y - self.oy
        length = math.hypot(dx, dy)
        if length < 1e-9:
            return self  # no direction; validate() or the caller's checks refuse the move

        sign = 1.0 if self.y_len >= 0 else -1.0
        vx, vy = sign * dx / length, sign * dy / length  # direction of the Y axis
        # v = (uy, -ux), so the X axis direction is u = (-vy, vx)
        ux, uy = -vy, vx
        return replace(self, angle=math.degrees(math.atan2(-uy, ux)), y_len=sign * length)


# The three axis points, as named in menus
AXIS_POINT_NAMES = {
        "origin": STR.AXIS_POINT_ORIGIN,
        "x": STR.AXIS_POINT_X,
        "y": STR.AXIS_POINT_Y}


def nearest_axis_point(
        points: dict[str, Point],
        x: float,
        y: float,
        radius: float) -> str | None:  # same units as the points
    """Which of the named points ({name: (x, y)}, e.g. AxisCalibration.axis_points() in screen pixels)
    is nearest position (x, y), if one is within `radius` of it (the edge counts); else None."""
    best, best_distance = None, None
    for name, (px, py) in points.items():
        distance = math.hypot(x - px, y - py)
        if distance <= radius and (best_distance is None or distance < best_distance):
            best, best_distance = name, distance
    return best


def axes_acceptable(
        axes: AxisCalibration,
        width: float,  # of the image, in pixels
        height: float,
        lengths: bool) -> bool:
    """True if these axes keep all three points on the image and are valid; if `lengths`, each
    axis must also be at least MIN_AXIS_FRACTION of the image width (X) or height (Y) long."""
    try:
        axes.validate()
    except ValueError:
        return False

    for x, y in ((axes.ox, axes.oy), axes.x_end(), axes.y_end()):
        if not (0 <= x <= width and 0 <= y <= height):
            return False

    if lengths and (axes.x_len < MIN_AXIS_FRACTION * width or abs(axes.y_len) < MIN_AXIS_FRACTION * height):
        return False

    return True


AXIS_FIELDS = (
        "ox",
        "oy",
        "angle",
        "x_len",
        "y_len",
        "x0",
        "y0",
        "x1",
        "y1")
