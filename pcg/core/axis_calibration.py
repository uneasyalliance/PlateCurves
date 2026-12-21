#
#  axis_calibration.py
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

"""Axis calibration: the axes of the graph on the image (a rectangle that may be tilted), and the
conversion between image pixels and data values. No Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from .. import strings as STR
from .aliases import DataPoint, DataRange, Directions, FramePoint, ImagePoint, JsonDict, Rect, assert_same_frame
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

    origin_x_px, origin_y_px  origin point
    angle_deg   direction of the X axis from the origin, in degrees, counterclockwise as seen on
                the screen (0 = to the right; a scan whose X axis climbs to the right is positive)
    x_len_px    distance from the origin to the X reference point (greater than 0)
    y_len_px    signed distance from the origin to the Y reference point, along the Y axis (the
                X axis turned 90 degrees counterclockwise); negative = on the other side
    x0_V, y0_mA data values (volts, mA) at the origin
    x1_V        volts at the X reference point
    y1_mA       mA at the Y reference point
    lines_visible    False = the two axis lines (with their tick marks) are hidden
    numbers_visible  False = the tick numbers are hidden
    titles_visible   False = both axis titles are hidden
    x_title     where the X axis title (the units label) has been moved to, and its background
    y_title     the same for the Y axis title
    """

    origin_x_px: float
    origin_y_px: float
    angle_deg: float
    x_len_px: float
    y_len_px: float
    x0_V: float
    y0_mA: float
    x1_V: float
    y1_mA: float
    lines_visible: bool = True
    numbers_visible: bool = True
    titles_visible: bool = True
    x_title: Placement = Placement()
    y_title: Placement = Placement()

    def to_dict(self) -> JsonDict:
        """The saved form: the nine numbers, the three true / false settings when false, and the two titles'
        placements. (The fields are named as the keys in the files.)"""
        data: JsonDict = {name: getattr(self, name) for name in AXIS_FIELDS}
        for name in AXIS_VISIBLE_FIELDS:  # (written only when hidden)
            if not getattr(self, name):
                data[name] = False
        data["x_title"] = self.x_title.to_dict()
        data["y_title"] = self.y_title.to_dict()
        return data

    @classmethod
    def from_numbers(cls, numbers: dict[str, float]) -> AxisCalibration:
        """From the nine numbers by name (the settings and titles are the defaults)."""
        return cls(**{name: float(numbers[name]) for name in AXIS_FIELDS})  # type: ignore[arg-type]

    @classmethod
    def from_dict(cls, data: JsonDict) -> AxisCalibration:
        """From the saved form (the data must already have passed validate_document())."""
        return cls(
                **{name: float(data[name]) for name in AXIS_FIELDS},  # type: ignore[arg-type]
                lines_visible=data.get("lines_visible", True),
                numbers_visible=data.get("numbers_visible", True),
                titles_visible=data.get("titles_visible", True),
                x_title=Placement.from_dict(data.get("x_title")),
                y_title=Placement.from_dict(data.get("y_title")))

    def validate(self) -> None:
        numbers = (
                self.origin_x_px,
                self.origin_y_px,
                self.angle_deg,
                self.x_len_px,
                self.y_len_px,
                self.x0_V,
                self.y0_mA,
                self.x1_V,
                self.y1_mA)
        if not all(math.isfinite(n) for n in numbers):
            raise ValueError(STR.AXES_NOT_FINITE)

        if self.x_len_px < 1e-6 or abs(self.y_len_px) < 1e-6 or self.x1_V == self.x0_V or self.y1_mA == self.y0_mA:
            raise ValueError(STR.AXES_NOT_DISTINCT)

    def directions(self) -> Directions:
        """Unit vectors of the X axis and of the Y axis (see axis_directions)."""
        return axis_directions(self.angle_deg)

    def origin(self) -> ImagePoint:
        """The origin."""
        return ImagePoint(x=self.origin_x_px, y=self.origin_y_px)

    def x_end(self) -> ImagePoint:
        """The X reference point."""
        (ux, uy), _ = self.directions()
        return ImagePoint(x=self.origin_x_px + self.x_len_px * ux, y=self.origin_y_px + self.x_len_px * uy)

    def y_end(self) -> ImagePoint:
        """The Y reference point."""
        _, (vx, vy) = self.directions()
        return ImagePoint(x=self.origin_x_px + self.y_len_px * vx, y=self.origin_y_px + self.y_len_px * vy)

    def axis_points(self) -> dict[str, ImagePoint]:
        """The three axis points by name ("origin", "x", "y")."""
        return {"origin": self.origin(),
                "x": self.x_end(),
                "y": self.y_end()}

    def corners(self) -> list[ImagePoint]:
        """The four corners of the plot rectangle (origin, X end, far corner, Y end)."""
        (ux, uy), (vx, vy) = self.directions()
        fx = self.origin_x_px + self.x_len_px * ux + self.y_len_px * vx
        fy = self.origin_y_px + self.x_len_px * uy + self.y_len_px * vy
        return [self.origin(),
                self.x_end(),
                ImagePoint(x=fx, y=fy),
                self.y_end()]

    def data_range(self) -> DataRange:
        """(x_low, y_low, x_high, y_high): the data covered by the plot rectangle."""
        x_lo, x_hi = sorted((self.x0_V, self.x1_V))
        y_lo, y_hi = sorted((self.y0_mA, self.y1_mA))
        return DataRange(
                x_low=x_lo,
                y_low=y_lo,
                x_high=x_hi,
                y_high=y_hi)

    def data_rect(self) -> Rect[DataPoint]:
        """The plot rectangle in data units (the same as `data_range`)."""
        x_lo, y_lo, x_hi, y_hi = self.data_range()
        return Rect(top_left=DataPoint(x=x_lo, y=y_lo), bottom_right=DataPoint(x=x_hi, y=y_hi))

    # data -> image pixels
    def to_image(self, point: DataPoint) -> ImagePoint:
        """The image position of a data point."""
        (ux, uy), (vx, vy) = self.directions()
        s = (point.x - self.x0_V) / (self.x1_V - self.x0_V) * self.x_len_px  # distance along the X axis
        t = (point.y - self.y0_mA) / (self.y1_mA - self.y0_mA) * self.y_len_px  # distance along the Y axis
        return ImagePoint(x=self.origin_x_px + s * ux + t * vx, y=self.origin_y_px + s * uy + t * vy)

    # image pixels -> data (use these for any later point/line/curve tools)
    def to_data(self, point: ImagePoint) -> DataPoint:
        """The data point at an image position."""
        (ux, uy), (vx, vy) = self.directions()
        dx, dy = point.x - self.origin_x_px, point.y - self.origin_y_px
        s = dx * ux + dy * uy
        t = dx * vx + dy * vy
        return DataPoint(
                x=self.x0_V + s / self.x_len_px * (self.x1_V - self.x0_V),
                y=self.y0_mA + t / self.y_len_px * (self.y1_mA - self.y0_mA))

    def contains(self, point: ImagePoint) -> bool:
        """True if the image position is inside the plot rectangle."""
        (ux, uy), (vx, vy) = self.directions()
        dx, dy = point.x - self.origin_x_px, point.y - self.origin_y_px
        s = dx * ux + dy * uy
        t = dx * vx + dy * vy
        return 0 <= s <= self.x_len_px and min(0.0, self.y_len_px) <= t <= max(0.0, self.y_len_px)

    # Moving a point. Each returns a changed copy. `point` is the new image position of the point.
    def with_origin_at(self, point: ImagePoint) -> AxisCalibration:
        """The whole rectangle moved so that the origin is at `point` (angle and lengths stay)."""
        return replace(self, origin_x_px=point.x, origin_y_px=point.y)

    def with_x_end_at(self, point: ImagePoint) -> AxisCalibration:
        """The X reference point moved to `point`: the angle and X length follow it, and the Y axis
        turns with the X axis, keeping its length."""
        return replace(
                self,
                angle_deg=math.degrees(math.atan2(self.origin_y_px - point.y, point.x - self.origin_x_px)),
                x_len_px=math.hypot(point.x - self.origin_x_px, point.y - self.origin_y_px))

    def with_y_end_at(self, point: ImagePoint) -> AxisCalibration:
        """The Y reference point moved to `point`: the Y axis (and so the angle) and Y length follow
        it, and the X axis turns with the Y axis, keeping its length and its side."""
        dx, dy = point.x - self.origin_x_px, point.y - self.origin_y_px
        length = math.hypot(dx, dy)
        if length < 1e-9:
            return self  # no direction; validate() or the caller's checks refuse the move

        sign = 1.0 if self.y_len_px >= 0 else -1.0
        vx, vy = sign * dx / length, sign * dy / length  # direction of the Y axis
        # v = (uy, -ux), so the X axis direction is u = (-vy, vx)
        ux, uy = -vy, vx
        return replace(self, angle_deg=math.degrees(math.atan2(-uy, ux)), y_len_px=sign * length)


# The three axis points, as named in menus
AXIS_POINT_NAMES = {
        "origin": STR.AXIS_POINT_ORIGIN,
        "x": STR.AXIS_POINT_X,
        "y": STR.AXIS_POINT_Y}


def nearest_axis_point(
        points: dict[str, FramePoint],
        point: FramePoint,  # in the same frame as `points`
        radius: float) -> str | None:  # in that frame's units
    """Which of the named points (AxisCalibration.axis_points(), perhaps converted to another frame) is nearest
    `point`, if one is within `radius` of it (the edge counts); else None."""
    assert_same_frame(point, *points.values())
    best, best_distance = None, None
    for name, (px, py) in points.items():
        distance = math.hypot(point.x - px, point.y - py)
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

    for x, y in axes.axis_points().values():
        if not (0 <= x <= width and 0 <= y <= height):
            return False

    if lengths and (axes.x_len_px < MIN_AXIS_FRACTION * width
                    or abs(axes.y_len_px) < MIN_AXIS_FRACTION * height):
        return False

    return True


# The fields that are numbers (named with their units, as the keys in the saved files), and the true / false settings
AXIS_FIELDS = (
        "origin_x_px",
        "origin_y_px",
        "angle_deg",
        "x_len_px",
        "y_len_px",
        "x0_V",
        "y0_mA",
        "x1_V",
        "y1_mA")
AXIS_VISIBLE_FIELDS = ("lines_visible", "numbers_visible", "titles_visible")
