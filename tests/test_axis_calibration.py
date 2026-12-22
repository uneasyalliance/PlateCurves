#
#  test_axis_calibration.py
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

"""Tests of the axis calibration (no Qt): the math, the hit test, moving the points and the
acceptable axes. Also checks that the module does not import Qt."""
import copy
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg.core.aliases import DataPoint, ImagePoint
from pcg.core.axis_calibration import (  # noqa: E402
    AxisCalibration as AC,
    AxisPoint,
    axes_acceptable,
    axis_directions,
    nearest_axis_point)


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


level = AC(origin_x_px=50, origin_y_px=400, angle_deg=0, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)
tilted = AC(origin_x_px=50, origin_y_px=400, angle_deg=3.8, x_len_px=300.67, y_len_px=337.9, x0_V=0, y0_mA=0,
        x1_V=300, y1_mA=100)
rotated = AC(origin_x_px=200, origin_y_px=100, angle_deg=-171.5, x_len_px=250, y_len_px=-180, x0_V=10, y0_mA=-5,
        x1_V=-40, y1_mA=25)
flipped = AC(origin_x_px=400, origin_y_px=50, angle_deg=180, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)  # scan upside down
mirrored = AC(origin_x_px=50, origin_y_px=40, angle_deg=0, x_len_px=300, y_len_px=-350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)  # Y axis points down
ALL = [("level", level), ("tilted", tilted), ("rotated", rotated), ("flipped", flipped), ("mirrored", mirrored)]


# ---------------------------------------------------------------- calibration math
def check_round_trip(cal, label):
    for volts, ma in [(cal.x0_V, cal.y0_mA), (cal.x1_V, cal.y1_mA), (cal.x1_V, cal.y0_mA), (cal.x0_V, cal.y1_mA),
                      (123.456, 7.89), (-5.0, 400.0)]:
        px, py = cal.to_image(DataPoint(x=volts, y=ma))
        v2, m2 = cal.to_data(ImagePoint(x=px, y=py))
        assert close(v2, volts) and close(m2, ma), (label, volts, ma, v2, m2)
    ox, oy = cal.to_image(DataPoint(x=cal.x0_V, y=cal.y0_mA))
    assert close(ox, cal.origin_x_px) and close(oy, cal.origin_y_px), label
    ex, ey = cal.to_image(DataPoint(x=cal.x1_V, y=cal.y0_mA))
    assert close(ex, cal.x_end()[0]) and close(ey, cal.x_end()[1]), label
    fx, fy = cal.to_image(DataPoint(x=cal.x0_V, y=cal.y1_mA))
    assert close(fx, cal.y_end()[0]) and close(fy, cal.y_end()[1]), label
    (ux, uy), (vx, vy) = cal.directions()
    assert close(ux * vx + uy * vy, 0.0) and close(math.hypot(ux, uy), 1.0) and close(math.hypot(vx, vy), 1.0), label
    c = cal.corners()  # the corners of the rectangle are at right angles
    e1 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    e2 = (c[3][0] - c[0][0], c[3][1] - c[0][1])
    assert close(e1[0] * e2[0] + e1[1] * e2[1], 0.0, tol=1e-6), (label, c)
    assert cal.contains(ImagePoint(x=(c[0][0] + c[2][0]) / 2, y=(c[0][1] + c[2][1]) / 2)), label
    assert not cal.contains(ImagePoint(x=c[0][0] - 50 * ux, y=c[0][1] - 50 * uy)), label


####################################################################################################
##  AXES  >  Calibration math and geometry
####################################################################################################
def test_calibration_math_and_geometry():
    for label, cal in ALL:
        cal.validate()
        check_round_trip(cal, label)

    px, py = level.to_image(DataPoint(x=150, y=25))  # a level scan: pixel y falls as mA rises
    assert close(px, 200) and close(py, 400 - 175), (px, py)
    assert tilted.x_end()[1] < tilted.origin_y_px and tilted.y_end()[0] < tilted.origin_x_px  # X axis climbing to the right
    moved = copy.copy(tilted)  # a data point's image position moves rigidly with the origin
    moved.origin_x_px += 10
    moved.origin_y_px -= 4
    a1, a2 = tilted.to_image(DataPoint(x=77, y=33)), moved.to_image(DataPoint(x=77, y=33))
    assert close(a2[0] - a1[0], 10) and close(a2[1] - a1[1], -4)
    assert axis_directions(0) == ((1.0, -0.0), (-0.0, -1.0))  # straight up is Y

    for bad in (dict(x_len_px=0.0), dict(x_len_px=-5.0), dict(y_len_px=0.0), dict(x1_V=0.0), dict(y1_mA=0.0),
            dict(angle_deg=float("nan"))):
        cal = copy.copy(level)
        for k, v in bad.items():
            setattr(cal, k, v)
        try:
            cal.validate()
        except ValueError:
            continue
        raise AssertionError(("validate accepted", bad))
    print("calibration math: ok")


def test_hit_test():
    # ---------------------------------------------------------------- hit test (within a radius of the point)
    near = lambda cal, x, y: nearest_axis_point(points=cal.axis_points(), point=ImagePoint(x=x, y=y), radius=24.5)
    assert level.axis_points() == {AxisPoint.ORIGIN: (50, 400), AxisPoint.X: level.x_end(), AxisPoint.Y: level.y_end()}
    assert near(level, 50 + 24.5, 400) is AxisPoint.ORIGIN  # the edge of the circle counts
    assert near(level, 50 + 24.6, 400) is None and near(level, 50, 400 - 24.6) is None
    assert near(level, 50 + 17, 400 - 17) is AxisPoint.ORIGIN and near(level, 50 + 18, 400 - 18) is None  # a radius, not a box
    assert near(level, 340, 420) is AxisPoint.X and near(level, 45, 60) is AxisPoint.Y and near(level, 200, 200) is None
    short = AC(origin_x_px=50, origin_y_px=400, angle_deg=0, x_len_px=20, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300,
            y1_mA=50)  # origin and X point close
    assert near(short, 62, 400) is AxisPoint.X and near(short, 56, 400) is AxisPoint.ORIGIN  # the nearest one wins
    assert near(tilted, *tilted.y_end()) is AxisPoint.Y
    print("hit test: ok")


def test_moving_the_points():
    # ---------------------------------------------------------------- moving the points
    for label, cal in ALL:
        ox, oy = cal.origin_x_px, cal.origin_y_px
        n = cal.with_origin_at(ImagePoint(x=70, y=380))  # the whole rectangle moves
        assert (n.origin_x_px, n.origin_y_px, n.angle_deg, n.x_len_px, n.y_len_px) == (70, 380, cal.angle_deg,
                cal.x_len_px, cal.y_len_px), label
        tx, ty = cal.x_end()[0] + 7, cal.x_end()[1] - 12  # the X point lands where it is put; Y keeps its length
        n = cal.with_x_end_at(ImagePoint(x=tx, y=ty))
        assert close(n.x_end()[0], tx) and close(n.x_end()[1], ty) and n.y_len_px == cal.y_len_px and (n.origin_x_px,
                n.origin_y_px) == (ox, oy)
        (ux, uy), (vx, vy) = n.directions()
        assert close(ux * vx + uy * vy, 0.0), label
        tx, ty = cal.y_end()[0] - 9, cal.y_end()[1] + 5  # same for the Y point; X keeps its length and its side
        n = cal.with_y_end_at(ImagePoint(x=tx, y=ty))
        assert close(n.y_end()[0], tx) and close(n.y_end()[1], ty), (label, n.y_end(), tx, ty)
        assert n.x_len_px == cal.x_len_px and (n.origin_x_px, n.origin_y_px) == (ox,
                oy) and (n.y_len_px > 0) == (cal.y_len_px > 0), label
        (ux, uy), (vx, vy) = n.directions()
        assert close(ux * vx + uy * vy, 0.0), label
        ex, ey = cal.y_end()  # straight out along its own axis: only the length changes
        n = cal.with_y_end_at(ImagePoint(x=ox + (ex - ox) * 1.1, y=oy + (ey - oy) * 1.1))
        assert close(n.angle_deg, cal.angle_deg, tol=1e-6) and close(abs(n.y_len_px), abs(cal.y_len_px) * 1.1), label
    assert level.with_y_end_at(ImagePoint(x=50, y=400)) == level  # no direction: unchanged
    n = tilted.with_x_end_at(ImagePoint(x=300, y=100))  # the data values never change
    assert (n.x0_V, n.y0_mA, n.x1_V, n.y1_mA) == (tilted.x0_V, tilted.y0_mA, tilted.x1_V, tilted.y1_mA)
    print("moving points: ok")


def test_acceptable_axes():
    # ---------------------------------------------------------------- acceptable axes (on a 450 x 450 image)
    ok = lambda cal, lengths=True: axes_acceptable(axes=cal, width=450, height=450, lengths=lengths)
    assert ok(level) and ok(tilted) and ok(flipped) and ok(mirrored)
    assert not ok(level.with_origin_at(ImagePoint(x=50, y=50)))  # the Y end would be off the top
    assert not ok(level.with_origin_at(ImagePoint(x=-1, y=400))) and ok(level.with_origin_at(ImagePoint(x=0, y=400)))  # the edge is fine
    assert not ok(level.with_x_end_at(ImagePoint(x=130, y=400))) and ok(level.with_x_end_at(ImagePoint(x=140, y=400)))  # 20% of 450 = 90
    assert ok(level.with_x_end_at(ImagePoint(x=130, y=400)), lengths=False)  # the length limit only when asked for
    assert not ok(level.with_x_end_at(ImagePoint(x=50, y=400)), lengths=False)  # but a zero length is never valid
    assert not ok(level.with_x_end_at(ImagePoint(x=500, y=400)))  # the X end would be off the image
    assert not ok(level.with_y_end_at(ImagePoint(x=50, y=340))) and ok(level.with_y_end_at(ImagePoint(x=50, y=310)))  # Y: 60 < 90 <= 90
    print("acceptable axes: ok")


test_calibration_math_and_geometry()
test_hit_test()
test_moving_the_points()
test_acceptable_axes()
assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
