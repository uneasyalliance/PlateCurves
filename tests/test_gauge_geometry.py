#
#  test_gauge_geometry.py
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

"""Tests of the tangent gauge geometry (gauge_geometry): angles, slopes in data units, the limit, the keyboard step.
No Qt is needed."""
import math

from helpers import Checks

import pcg.calc.gauge_geometry as gg
from pcg.core.aliases import DataPoint, ImagePoint, ImageVector, ViewportSize
from pcg.core.axis_calibration import AxisCalibration as AC

check = Checks()
CALIBRATIONS = {
    "level": AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400,
            y1_mA=100),
    "tilted": AC(origin=ImagePoint(x=30, y=90), angle_deg=7, x_len_px=300, y_len_px=-200, x0_V=0, y0_mA=0, x1_V=300,
            y1_mA=60),
    "other scale": AC(origin=ImagePoint(x=5, y=400), angle_deg=-3, x_len_px=500, y_len_px=-300, x0_V=50, y0_mA=10,
            x1_V=450, y1_mA=110)}


def picture_angle(axes, slope):
    """The angle of a line of this slope, found by mapping two data points to the picture."""
    x0, y0 = axes.to_image(DataPoint(x=100.0, y=20.0))
    x1, y1 = axes.to_image(DataPoint(x=110.0, y=20.0 + 10.0 * slope))
    return gg._normalize(math.degrees(math.atan2(y1 - y0, x1 - x0)))


def near(a, b, tolerance=1e-6):
    return abs(a - b) <= tolerance


####################################################################################################
##  GRID TANGENTS  >  Gauge: math
####################################################################################################
def test_angle_normalization():
    # ---- normalize
    check(near(gg._normalize(0.0), 0.0) and near(gg._normalize(90.0), 90.0) and near(gg._normalize(-90.0), 90.0), "ends")
    check(near(gg._normalize(100.0), -80.0) and near(gg._normalize(-100.0), 80.0) and near(gg._normalize(370.0), 10.0), "wrap")
    check(near(gg._normalize(180.0), 0.0) and near(gg._normalize(-180.0), 0.0), "half turns")


def test_slopes_in_data_units():
    # ---- slopes in data units
    for name, axes in CALIBRATIONS.items():
        for slope in (0.0, 0.01, 0.35, 2.0, -0.2, -5.0):
            theta = gg.theta_of(axes, slope)
            check(near(theta, picture_angle(axes, slope), 1e-7), f"{name}: angle of slope {slope}")
            check(near(gg.slope_of(axes, theta), slope, 1e-7 * max(1.0, abs(slope))), f"{name}: slope back {slope}")

        for theta in (-80.0, -45.0, -10.0, 0.0, 12.5, 60.0, 85.0):
            phi = gg._graph_angle(axes, theta)
            check(near(gg._from_graph_angle(axes, phi), gg._normalize(theta)), f"{name}: graph angle round trip {theta}")


def test_slope_limit():
    # ---- the limit: never vertical in the data
    for name, axes in CALIBRATIONS.items():
        (ux, uy), (vx, vy) = axes.directions()
        along_y = gg._normalize(math.degrees(math.atan2(vy, vx)))  # the picture angle of the milliamps axis
        clamped = gg.clamp(axes, along_y)
        check(near(abs(gg._graph_angle(axes, clamped)), gg.GAUGE_LIMIT, 1e-7), f"{name}: the milliamps axis is turned back")
        check(math.isfinite(gg.slope_of(axes, clamped)), f"{name}: the slope is finite")
        check(near(gg.clamp(axes, 20.0), 20.0), f"{name}: inside the limit nothing changes")
        huge = gg.theta_of(axes, 1e12)
        check(near(abs(gg._graph_angle(axes, huge)), gg.GAUGE_LIMIT, 1e-7), f"{name}: a huge slope is limited")


def test_perpendicular_step_length():
    # ---- perpendicular, step, length
    check(near(gg.perpendicular(ImageVector(1.0, 0.0)), 90.0) and near(gg.perpendicular(ImageVector(0.0, 1.0)), 0.0), "perpendicular")
    check(near(gg.perpendicular(ImageVector(1.0, 1.0)), -45.0) and near(gg.perpendicular(ImageVector(-1.0, 1.0)), 45.0), "perpendicular, slanted")
    check(near(math.tan(math.radians(gg.end_step(150.0))) * 150.0, 1.0), "a step moves the end by a pixel")
    check(near(gg.gauge_length(ViewportSize(1000.0, 500.0), 0.4, 120.0), 200.0), "length from the shorter side")
    check(near(gg.gauge_length(ViewportSize(200.0, 100.0), 0.4, 120.0), 120.0), "least length")


test_angle_normalization()
test_slopes_in_data_units()
test_slope_limit()
test_perpendicular_step_length()
check.finish()
