"""Tests of the axis calibration (no Qt): the math, the hit test, moving the points and the
acceptable axes. Also checks that the module does not import Qt."""
import copy
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg.axis_calibration import (  # noqa: E402
    AxisCalibration as AC,
    axes_acceptable,
    axis_directions,
    nearest_axis_point)


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


level = AC(ox=50, oy=400, angle=0, x_len=300, y_len=350, x0=0, y0=0, x1=300, y1=50)
tilted = AC(ox=50, oy=400, angle=3.8, x_len=300.67, y_len=337.9, x0=0, y0=0, x1=300, y1=100)
rotated = AC(ox=200, oy=100, angle=-171.5, x_len=250, y_len=-180, x0=10, y0=-5, x1=-40, y1=25)
flipped = AC(ox=400, oy=50, angle=180, x_len=300, y_len=350, x0=0, y0=0, x1=300, y1=50)  # scan upside down
mirrored = AC(ox=50, oy=40, angle=0, x_len=300, y_len=-350, x0=0, y0=0, x1=300, y1=50)  # Y axis points down
ALL = [("level", level), ("tilted", tilted), ("rotated", rotated), ("flipped", flipped), ("mirrored", mirrored)]


# ---------------------------------------------------------------- calibration math
def check_round_trip(cal, label):
    for volts, ma in [(cal.x0, cal.y0), (cal.x1, cal.y1), (cal.x1, cal.y0), (cal.x0, cal.y1),
                      (123.456, 7.89), (-5.0, 400.0)]:
        px, py = cal.to_image(volts=volts, ma=ma)
        v2, m2 = cal.to_data(px=px, py=py)
        assert close(v2, volts) and close(m2, ma), (label, volts, ma, v2, m2)
    ox, oy = cal.to_image(volts=cal.x0, ma=cal.y0)
    assert close(ox, cal.ox) and close(oy, cal.oy), label
    ex, ey = cal.to_image(volts=cal.x1, ma=cal.y0)
    assert close(ex, cal.x_end()[0]) and close(ey, cal.x_end()[1]), label
    fx, fy = cal.to_image(volts=cal.x0, ma=cal.y1)
    assert close(fx, cal.y_end()[0]) and close(fy, cal.y_end()[1]), label
    (ux, uy), (vx, vy) = cal.directions()
    assert close(ux * vx + uy * vy, 0.0) and close(math.hypot(ux, uy), 1.0) and close(math.hypot(vx, vy), 1.0), label
    c = cal.corners()  # the corners of the rectangle are at right angles
    e1 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    e2 = (c[3][0] - c[0][0], c[3][1] - c[0][1])
    assert close(e1[0] * e2[0] + e1[1] * e2[1], 0.0, tol=1e-6), (label, c)
    assert cal.contains(px=(c[0][0] + c[2][0]) / 2, py=(c[0][1] + c[2][1]) / 2), label
    assert not cal.contains(px=c[0][0] - 50 * ux, py=c[0][1] - 50 * uy), label


for label, cal in ALL:
    cal.validate()
    check_round_trip(cal, label)

px, py = level.to_image(volts=150, ma=25)  # a level scan: pixel y falls as mA rises
assert close(px, 200) and close(py, 400 - 175), (px, py)
assert tilted.x_end()[1] < tilted.oy and tilted.y_end()[0] < tilted.ox  # X axis climbing to the right
moved = copy.copy(tilted)  # a data point's image position moves rigidly with the origin
moved.ox += 10
moved.oy -= 4
a1, a2 = tilted.to_image(volts=77, ma=33), moved.to_image(volts=77, ma=33)
assert close(a2[0] - a1[0], 10) and close(a2[1] - a1[1], -4)
assert axis_directions(0) == ((1.0, -0.0), (-0.0, -1.0))  # straight up is Y

for bad in (dict(x_len=0.0), dict(x_len=-5.0), dict(y_len=0.0), dict(x1=0.0), dict(y1=0.0), dict(angle=float("nan"))):
    cal = copy.copy(level)
    for k, v in bad.items():
        setattr(cal, k, v)
    try:
        cal.validate()
    except ValueError:
        continue
    raise AssertionError(("validate accepted", bad))
print("calibration math: ok")

# ---------------------------------------------------------------- hit test (within a radius of the point)
near = lambda cal, x, y: nearest_axis_point(points=cal.axis_points(), x=x, y=y, radius=24.5)
assert level.axis_points() == {"origin": (50, 400), "x": level.x_end(), "y": level.y_end()}
assert near(level, 50 + 24.5, 400) == "origin"  # the edge of the circle counts
assert near(level, 50 + 24.6, 400) is None and near(level, 50, 400 - 24.6) is None
assert near(level, 50 + 17, 400 - 17) == "origin" and near(level, 50 + 18, 400 - 18) is None  # a radius, not a box
assert near(level, 340, 420) == "x" and near(level, 45, 60) == "y" and near(level, 200, 200) is None
short = AC(ox=50, oy=400, angle=0, x_len=20, y_len=350, x0=0, y0=0, x1=300, y1=50)  # origin and X point close
assert near(short, 62, 400) == "x" and near(short, 56, 400) == "origin"  # the nearest one wins
assert near(tilted, *tilted.y_end()) == "y"
print("hit test: ok")

# ---------------------------------------------------------------- moving the points
for label, cal in ALL:
    ox, oy = cal.ox, cal.oy
    n = cal.with_origin_at(70, 380)  # the whole rectangle moves
    assert (n.ox, n.oy, n.angle, n.x_len, n.y_len) == (70, 380, cal.angle, cal.x_len, cal.y_len), label
    tx, ty = cal.x_end()[0] + 7, cal.x_end()[1] - 12  # the X point lands where it is put; Y keeps its length
    n = cal.with_x_end_at(tx, ty)
    assert close(n.x_end()[0], tx) and close(n.x_end()[1], ty) and n.y_len == cal.y_len and (n.ox, n.oy) == (ox, oy)
    (ux, uy), (vx, vy) = n.directions()
    assert close(ux * vx + uy * vy, 0.0), label
    tx, ty = cal.y_end()[0] - 9, cal.y_end()[1] + 5  # same for the Y point; X keeps its length and its side
    n = cal.with_y_end_at(tx, ty)
    assert close(n.y_end()[0], tx) and close(n.y_end()[1], ty), (label, n.y_end(), tx, ty)
    assert n.x_len == cal.x_len and (n.ox, n.oy) == (ox, oy) and (n.y_len > 0) == (cal.y_len > 0), label
    (ux, uy), (vx, vy) = n.directions()
    assert close(ux * vx + uy * vy, 0.0), label
    ex, ey = cal.y_end()  # straight out along its own axis: only the length changes
    n = cal.with_y_end_at(ox + (ex - ox) * 1.1, oy + (ey - oy) * 1.1)
    assert close(n.angle, cal.angle, tol=1e-6) and close(abs(n.y_len), abs(cal.y_len) * 1.1), label
assert level.with_y_end_at(50, 400) == level  # no direction: unchanged
n = tilted.with_x_end_at(300, 100)  # the data values never change
assert (n.x0, n.y0, n.x1, n.y1) == (tilted.x0, tilted.y0, tilted.x1, tilted.y1)
print("moving points: ok")

# ---------------------------------------------------------------- acceptable axes (on a 450 x 450 image)
ok = lambda cal, lengths=True: axes_acceptable(axes=cal, width=450, height=450, lengths=lengths)
assert ok(level) and ok(tilted) and ok(flipped) and ok(mirrored)
assert not ok(level.with_origin_at(50, 50))  # the Y end would be off the top
assert not ok(level.with_origin_at(-1, 400)) and ok(level.with_origin_at(0, 400))  # the edge is fine
assert not ok(level.with_x_end_at(130, 400)) and ok(level.with_x_end_at(140, 400))  # 20% of 450 = 90
assert ok(level.with_x_end_at(130, 400), lengths=False)  # the length limit only when asked for
assert not ok(level.with_x_end_at(50, 400), lengths=False)  # but a zero length is never valid
assert not ok(level.with_x_end_at(500, 400))  # the X end would be off the image
assert not ok(level.with_y_end_at(50, 340)) and ok(level.with_y_end_at(50, 310))  # Y: 60 < 90 <= 90
print("acceptable axes: ok")

assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
