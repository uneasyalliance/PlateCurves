"""Tests of the logic that needs no Qt: calibration math, moving axis points, the hit test,
the document and its file format, and the geometry helpers. Also checks that those modules
really do not import Qt."""
import copy
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg import constants, geometry  # noqa: E402
from pcg.calibration import (  # noqa: E402
    AXIS_FIELDS,
    AxisCalibration as AC,
    axes_acceptable,
    axis_directions,
    nearest_axis_point,
)
from pcg.document import Document  # noqa: E402
from pcg.filekinds import GRAPH_FILE, OPEN_KINDS, TEMPLATE_FILE, kind_for_path  # noqa: E402
from pcg.validation import validate_document  # noqa: E402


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
    for volts, ma in [(cal.x0, cal.y0), (cal.x1, cal.y1), (cal.x1, cal.y0), (cal.x0, cal.y1), (123.456, 7.89), (-5.0, 400.0)]:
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

# ---------------------------------------------------------------- hit test (within 10% of the width / height)
near = lambda cal, x, y: nearest_axis_point(axes=cal, x=x, y=y, width=450, height=450)
assert constants.NEAR_FRACTION == 0.10
assert near(level, 95, 355) == "origin"  # 10% of 450 = 45, the edge counts
assert near(level, 50 + 45.1, 400) is None and near(level, 50, 400 - 45.1) is None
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

# ---------------------------------------------------------------- the document and its file format
T, G = TEMPLATE_FILE, GRAPH_FILE
assert [kind_for_path(p).key for p in ("a.PCG_TMPL", "x/b.pcg", "c.jpg", "d.png", "e")] == [
    "template", "graph", "image", "image", "image"]
assert [k.shortcut for k in OPEN_KINDS] == ["Ctrl+I", "Ctrl+L", "Ctrl+O"]

mini = lambda f: {"format": f, "version": "0.1", "image_path": "/x.png", "image_sha256": "ab"}
doc = Document(image_path="/x.png", image_sha256="ab", axes=tilted)
data = doc.to_dict(T)
assert list(data["axes"]) == list(AXIS_FIELDS) and validate_document(data, T) == []
assert Document.from_dict(data, T, "/a/b.pcg_tmpl").axes == tilted
old = dict(mini(T.format), axes=dict(ox=10, oy=70, x0=0, y0=0, x1_px=90, x1=400, y1_px=5, y1=100))
problems = validate_document(old, T)  # files from before the tilt-aware axes are invalid, not repaired
assert any("missing data" in p and "angle" in p for p in problems), problems
assert any("unexpected data" in p and "x1_px" in p for p in problems), problems

for kind in (T, G):  # round trip, and the ways a file can be wrong
    d = Document(image_path="/x.png", image_sha256="ab", axes=level, axes_visible=False,
                 power_watts=2.0, power_visible=False)
    if kind.has_load_line:
        d.load_line = {"kind": "current", "current_ma": 3.0}
    data = json.loads(json.dumps(d.to_dict(kind)))
    assert validate_document(data, kind) == [], kind.key
    if kind.has_load_line:
        data["template_path"] = None
    r = Document.from_dict(data, kind, "/a/b" + kind.ext)
    assert (r.axes_visible, r.power_visible, r.power_watts, r.axes) == (False, False, 2.0, level)
    assert r.load_line == ({"kind": "current", "current_ma": 3.0} if kind.has_load_line else None)
    bad = dict(data, power_visible="yes")
    assert any("power_visible" in p for p in validate_document(bad, kind))
    other = G if kind is T else T
    assert any("expected" in p for p in validate_document(data, other))
    assert validate_document([], kind) == ["the file does not contain a JSON object"]
    assert any("image data" in p for p in validate_document(dict(data, image_data="..."), kind))
assert any("no axis definitions" in p for p in validate_document(
    dict(mini(G.format), load_line={"kind": "current", "current_ma": 1.0}), G))

ends = Document(axes=level, load_line={"kind": "resistor", "ra_kohm": 2.0, "b_plus_v": 250.0}).load_line_data_ends()
assert ends == ((0.0, 125.0), (250.0, 0.0)), ends
ends = Document(axes=level, load_line={"kind": "current", "current_ma": 5.0}).load_line_data_ends()
assert ends == ((0.0, 5.0), (300.0, 5.0)), ends
print("document and files: ok")

# ---------------------------------------------------------------- geometry helpers
assert geometry.tick_values(a=0, b=400) == [0, 50, 100, 150, 200, 250, 300, 350, 400]
assert geometry.tick_values(a=5, b=5) == []
assert geometry.fmt_fixed(v=-0.0001, decimals=2) == "0.00" and geometry.fmt_fixed(v=12.345, decimals=1) == "12.3"
assert geometry.reading_decimals(a=0, b=400) == 1 and geometry.reading_decimals(a=0, b=50) == 2
assert geometry.clip_segment(x1=-10, y1=5, x2=10, y2=5, left=0, top=0, right=8, bottom=8) == (0.0, 5.0, 8.0, 5.0)
assert geometry.clip_segment(x1=-10, y1=-5, x2=-1, y2=-1, left=0, top=0, right=8, bottom=8) is None
assert geometry.anchored_center(low=0, high=100, half=10, where="low") == 10
assert geometry.anchored_center(low=0, high=100, half=10, where="high") == 90
assert geometry.anchored_center(low=0, high=100, half=10, where=3) == 10  # kept inside the range
assert geometry.anchored_center(low=0, high=100, half=60, where=3) == 50  # the view is larger: the middle
s, x, y = geometry.blend_view(start_scale=1.0, end_scale=4.0, start_center=(0, 0), end_center=(100, 50), t=0.5)
assert close(s, 2.0) and (x, y) == (50.0, 25.0)  # the zoom changes by equal factors in equal times
w, h = geometry.default_window_size(available_width=1000, available_height=1000)
assert (w, h) == (1000, 750), (w, h)  # 4:3, but no wider than the screen
w, h = geometry.default_window_size(available_width=3000, available_height=1032)
assert (w, h) == (1333, 1000), (w, h)
x, y = geometry.popup_position(point=(500, 500), size=(100, 50), area=(0, 0, 1000, 1000), clearance=20)
assert (x, y) == (520, 430)  # above and to the right
x, y = geometry.popup_position(point=(950, 20), size=(100, 50), area=(0, 0, 1000, 1000), clearance=20)
assert (x, y) == (830, 40)  # no room to the right or above: left and below
print("geometry: ok")

assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
