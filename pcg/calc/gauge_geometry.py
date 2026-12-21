#
#  gauge_geometry.py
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

"""The geometry of the tangent gauge, the long line that is turned to lie along a plate curve while a grid tangent is
picked. No Qt.

The gauge's direction is an angle `theta` in degrees, in the picture's own frame (x to the right, y down, as in the
scene and on the screen, so the view does not change it): the line has no sense, so it is kept in (-90, 90]. The
plate curve's slope is stored in data units (milliamps per volt); the axis calibration turns one into the other (the
axes may be tilted and scaled differently). A plate curve is never vertical, so the gauge is kept within
GAUGE_LIMIT degrees of the volts axis, measured in the axes' own frame (`graph_angle`)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum, auto
from typing import NamedTuple

from ..core.aliases import FrameVector, ViewportPoint
from ..core.axis_calibration import AxisCalibration
from ..core.tangent_line import LineKind

GAUGE_LIMIT = 89.0  # degrees from the volts axis (in the axes' frame) the gauge may be turned to, at most
AIM_MIN_DISTANCE = 6.0  # screen pixels: nearer to the center than this, the pointer gives no direction


class StepKind(Enum):
    """What an arrow key or a step button does to the gauge (with a direction: +1 is to the right for a slide,
    counterclockwise for a turn)."""

    SLIDE = auto()  # along the load line
    TURN = auto()  # about the gauge's center


@dataclass(frozen=True)
class Gauge:
    """What is drawn: the gauge's center on the load line (its plate voltage), its picture angle `theta`, its length in
    screen pixels, and whether it was adjusted (moved or turned): an untouched one is only a first guess."""

    center_plate_V: float
    theta: float
    length: float
    adjusted: bool = True
    line: LineKind = LineKind.DC  # the line the gauge sits on


def normalize(theta: float) -> float:
    """`theta` (degrees) as an angle of a line, in (-90, 90]."""
    folded = math.fmod(theta, 180.0)
    if folded > 90.0:
        folded -= 180.0
    elif folded <= -90.0:
        folded += 180.0

    return folded


def graph_angle(axes: AxisCalibration, theta: float) -> float:
    """The angle of the line from the volts axis toward the milliamps axis, in the axes' own frame, in (-90, 90].
    RI#21: projecting on the two axis directions is right because the axes are always at right angles (they are one
    angle, `angle_deg`, not two; there is no skew), so this and `from_graph_angle` undo each other."""
    (ux, uy), (vx, vy) = axes.directions()
    dx, dy = math.cos(math.radians(theta)), math.sin(math.radians(theta))
    return normalize(math.degrees(math.atan2(dx * vx + dy * vy, dx * ux + dy * uy)))


def from_graph_angle(axes: AxisCalibration, phi: float) -> float:
    """The picture angle `theta` of the line whose angle in the axes' frame is `phi` (see graph_angle)."""
    (ux, uy), (vx, vy) = axes.directions()
    c, s = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    return normalize(math.degrees(math.atan2(c * uy + s * vy, c * ux + s * vx)))


def clamp(axes: AxisCalibration, theta: float) -> float:
    """`theta`, turned back if needed so that the line stays within GAUGE_LIMIT degrees of the volts axis."""
    phi = graph_angle(axes=axes, theta=theta)
    if abs(phi) <= GAUGE_LIMIT:
        return normalize(theta)

    return from_graph_angle(axes=axes, phi=math.copysign(GAUGE_LIMIT, phi))


class Scales(NamedTuple):
    """Image pixels per volt along the X axis and per milliamp along the Y axis (signed)."""
    per_volt: float
    per_milliamp: float


def _scales(axes: AxisCalibration) -> Scales:
    """Image pixels per volt and per milliamp along the two axes (signed)."""
    # RI#21: axes are validated (`AxisCalibration.validate`): different values at the two ends and lengths above zero
    assert axes.x1_V != axes.x0_V and axes.y1_mA != axes.y0_mA and axes.x_len_px != 0 and axes.y_len_px != 0
    return Scales(
            per_volt=axes.x_len_px / (axes.x1_V - axes.x0_V),
            per_milliamp=axes.y_len_px / (axes.y1_mA - axes.y0_mA))


def slope_of(axes: AxisCalibration, theta: float) -> float:
    """The slope, in milliamps per volt, of a line at picture angle `theta` (which must be within the limit)."""
    kx, ky = _scales(axes)
    return math.tan(math.radians(graph_angle(axes=axes, theta=theta))) * kx / ky


def theta_of(axes: AxisCalibration, slope_ma_per_v: float) -> float:
    """The picture angle of a line with this slope in milliamps per volt."""
    kx, ky = _scales(axes)
    return clamp(axes=axes, theta=from_graph_angle(axes=axes, phi=math.degrees(math.atan(slope_ma_per_v * ky / kx))))


def perpendicular(direction: FrameVector) -> float:
    """The picture angle of the line at right angles to the vector `direction` (the same on the image and on the
    screen: the view only scales)."""
    return normalize(math.degrees(math.atan2(direction.y, direction.x)) + 90.0)


def aim(center: ViewportPoint, pointer: ViewportPoint) -> float | None:
    """The picture angle of the line from `center` toward `pointer`, or None if the pointer is too near."""
    toward = center.vector_to(pointer)
    if toward.length < AIM_MIN_DISTANCE:
        return None

    return normalize(math.degrees(math.atan2(toward.y, toward.x)))


def end_step(half_length: float) -> float:
    """The angle (degrees) that moves the ends of a line of this half length by one pixel."""
    return math.degrees(math.atan2(1.0, half_length))


def gauge_length(
        width: float,
        height: float,
        fraction: float,
        least: float) -> float:
    """The length (pixels) of the gauge in a view of this size: `fraction` of the shorter side, but at least `least`."""
    return max(least, fraction * min(width, height))
