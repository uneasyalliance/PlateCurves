#
#  grid_geometry.py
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

"""How a grid voltage tangent and its label are oriented on the screen. No Qt.

A tangent is drawn along its stored slope, through its place on the load line. Its "upper end" is the one that points
up the screen (the right-hand one if it is level). The label starts at the upper end and runs outward along the
tangent, tilted no more than MAX_LABEL_TILT from level (so a steep tangent gets text tilted up and to the right,
"north-northeast"). Screen directions are (x, y) with y pointing down."""
from __future__ import annotations

import math
from typing import NamedTuple

from ..core.aliases import ImageVector
from ..core.axis_calibration import AxisCalibration
from .gauge_geometry import theta_of

MAX_LABEL_TILT = 67.5  # degrees from level
TANGENT_FRACTION = 0.08  # a placed grid voltage tangent is this fraction of the image height long (image pixels)


def tangent_length(image_height: float) -> float:
    """The length, in image pixels (so it scales with the image on the screen), of a placed grid voltage tangent."""
    return TANGENT_FRACTION * image_height


def tangent_direction(axes: AxisCalibration, slope_mA_per_V: float) -> ImageVector:
    """The unit vector from the middle of a grid voltage tangent to its upper end (the end that points up the
    screen; the right-hand one if it is level), for a tangent of this slope in milliamps per volt."""
    theta = math.radians(theta_of(axes=axes, slope_ma_per_v=slope_mA_per_V))
    px, py = math.cos(theta), math.sin(theta)
    if py > 0 or (py == 0 and px < 0):
        px, py = -px, -py

    # (-0.0 is made 0.0)
    return ImageVector(x=px + 0.0, y=py + 0.0)


class LabelStyle(NamedTuple):
    """How a grid tangent label is turned."""
    tilt: float  # degrees
    ends_at_anchor: bool


def label_style(outward: ImageVector) -> LabelStyle:
    """The tilt and where the text ends, for a label at the upper end of a tick that points along `outward`:
    the angle the text is turned counterclockwise as the reader sees it, in degrees (never beyond MAX_LABEL_TILT
    either way, and never upside down), and whether the text ends at the tick (True when the tick leans to the
    left, so the text reads toward it) instead of starting there."""
    ux, uy = outward
    # RI#21: a tick within rounding of vertical (ux about 0) can come out on either side of this test, so the label
    # may sit left of the tick at one place and right of it at the next; MAX_LABEL_TILT keeps it readable either way
    ends_at_anchor = ux < 0
    if ends_at_anchor:
        ux, uy = -ux, -uy  # the text reads from the far end toward the tick (rightward, never upside down)
    tilt = math.degrees(math.atan2(-uy, ux))  # (-90..90]
    return LabelStyle(tilt=max(-MAX_LABEL_TILT, min(MAX_LABEL_TILT, tilt)), ends_at_anchor=ends_at_anchor)
