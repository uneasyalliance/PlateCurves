#
#  test_axis_tool.py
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

"""Tests of the axis tool (pcg/ui/tools/axis_tool.py) with a fake window, view and scene: defining the
axes by clicking (snap guide, minimum length), editing the values of a point, choosing a new
position for a point, and the circle shown near a point."""
import math
import types
from dataclasses import replace

from qt_stubs import MSGS, FakeItem, FakeScene, FakeImage, PF, close  # noqa: F401

import pcg.ui.tools.axis_tool as at
from pcg.core.aliases import ImagePoint, ViewportPoint
from pcg import strings as STR
from pcg.core.axis_calibration import AxisCalibration as AC, AxisPoint, axis_directions
from pcg.core.document import Document

level = AC(origin_x_px=50, origin_y_px=400, angle_deg=0, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)
log = []

# Names the tool draws with, replaced by fakes
at.QPointF = PF
at.QLineF = lambda *a: tuple(a) if len(a) != 2 else (*a[0], *a[1])
at.qpointf = lambda point: point
at.QGraphicsLineItem = type("FakeLine", (FakeItem,), {})
at.QGraphicsEllipseItem = FakeItem
at.cosmetic_pen = lambda color, width: ("pen", width)
at.MARKER_COLOR = None
at.QGraphicsItem = types.SimpleNamespace(GraphicsItemFlag=types.SimpleNamespace(ItemIgnoresTransformations=1))
at.QMessageBox = types.SimpleNamespace(warning=lambda parent, title, text: MSGS.append((title, text)))

host = types.SimpleNamespace(
    doc=Document(), image=FakeImage(450, 450),
    image_item=types.SimpleNamespace(sceneBoundingRect=lambda: "bounds"),
    show_status_message=lambda text: log.append(("status", text)),
    show_prompt=lambda text: log.append(("prompt", text)),
    clear_prompt=lambda: log.append(("prompt", "")),
    update_menus=lambda: None,
    commit=lambda message=None: log.append(("commit", message)),
    redraw_overlays=lambda: log.append(("redraw", host.doc.axes is None or host.doc.axes.lines_visible)),
    animate_to_fit=lambda: log.append("fit"))
view = types.SimpleNamespace(
    set_picking=lambda on: log.append(("picking", on)),
    set_blocked=lambda b: log.append(("blocked", b)),
    animate_to=lambda **k: log.append(("zoom", k.get("x"), k.get("y"), k.get("magnification"))),
    viewport=lambda: types.SimpleNamespace(mapToGlobal=lambda p: ("global", p), mapFromGlobal=lambda pos: pos),
    mapFromScene=lambda pt: (pt.x, pt.y),
    viewport_point=lambda point: ViewportPoint(*point),  # the viewport is the image, unzoomed
    viewport_point_of_global=lambda pos: ViewportPoint(*clicked[0]),
    mapToScene=lambda p: ImagePoint(*clicked[0]))
clicked = [(0.0, 0.0)]
scene = FakeScene()
tool = at.AxisTool(view=view, scene=scene, host=host)
asked = []
answer = None


def fake_ask(parent, title, fields, near=None, clearance=0):
    asked.append((title, [(f.label, f.text) for f in fields], near, clearance))
    return answer


at.ask_numbers = fake_ask


def reset(axes=None, visible=True):
    tool.cancel(message=None)
    host.doc = Document(
        axes=None if axes is None else replace(axes, lines_visible=visible, numbers_visible=visible,
                titles_visible=visible))
    log.clear()
    asked.clear()
    MSGS.clear()


####################################################################################################
##  AXES  >  Defining axes by clicking
####################################################################################################
# ================================================================ defining the axes
def click(step, x, y, value):
    global answer
    answer = None if value is None else [value]
    tool._active = tool._define
    tool._define._step = step
    log.clear()
    MSGS.clear()
    tool.on_click(ImagePoint(x, y))
    return list(log), list(MSGS)


reset()
tool.start_define()
assert tool.picking and ("picking", True) in log and ("zoom", "low", "high", at.AUTO_ZOOM) in log, log
assert ("prompt", at.DEFINE_PROMPTS[0]) in log
tool.cancel(message="x")
assert not tool.picking and ("picking", False) in log
tool.start_define()
tool.handle_escape()  # Esc cancels
assert not tool.picking and ("status", STR.AXES_MSG_CANCELLED) in log and log[-1] != ("prompt", "x")
assert [e for e in log if e[0] == "prompt"][-1] == ("prompt", "")  # the prompt goes with the tool
assert tool.handle_escape() is False  # nothing to cancel

# the origin step, then X and Y by hand
reset()
tool.items.marker = lambda pt: ("marker", pt.x, pt.y)
tool.items.drop = lambda marker: log.append("drop")
tool.popup_anchor = lambda pt: (None, 0)
tool._define._show_expected_point = lambda step: None
tool._active = tool._define
tool._define._step = 0  # the origin popup asks for two values
answer = [0.0, 0.0]
tool.on_click(ImagePoint(50, 400))
assert tool._define._picked_origin == at.PickedOrigin(point=ImagePoint(50.0, 400.0), x0_V=0.0, y0_mA=0.0) and tool._define._step == 1
assert asked[-1][0] == STR.AXIS_ORIGIN_TITLE and asked[-1][1] == [("Plate Volts:", "0.0"), ("Plate milliamps:", "0.0")]
tool._define._snap_cross = None

# hovering while picking the X point: too close to the origin is "not allowed", far away is fine
log.clear()
tool.on_pick_hover(ImagePoint(60, 400))
tool.on_pick_hover(ImagePoint(350, 380))
assert log == [("blocked", True), ("blocked", False)], log

# an X point too short (10 px < 20% of 450 = 90 px) is refused with the message, nothing stored
asked.clear()
_, msgs = click(1, 60, 400, 300.0)
assert msgs == [(STR.AXES_DEFINE, STR.AXIS_TOO_SHORT)], msgs
assert tool._define._step == 1 and tool._define._picked_x_axis is None and not asked
_, msgs = click(1, 350, 380, 0.0)  # same value as the origin's
assert msgs == [(STR.AXES_DEFINE, STR.AXIS_SAME_VALUE)], msgs
lg, msgs = click(1, 350, 380, 300.0)
assert not msgs and tool._define._step == 2, (lg, msgs)
p = tool._define._picked_x_axis
assert close(p.angle_deg, math.degrees(math.atan2(20, 300))) and close(p.x_len_px, math.hypot(300, 20)), p
assert p.x1_V == 300.0, p
assert tool._define._snap_cross is not None and tool._define._snap_cross.visible is False

# the guide goes through the origin at right angles to the X axis, across the whole image
_, (vx, vy) = axis_directions(p.angle_deg)
guides = [i for i in tool.items._items if getattr(i, "line", None) is not None and i is not tool._define._snap_cross]
assert len(guides) == 1
gx1, gy1, gx2, gy2 = guides[0].line
assert close((gx2 - gx1) * 300 + (gy2 - gy1) * -20, 0.0, tol=1e-6)
assert [round(g, 6) for g in sorted((gy1, gy2))] == [0.0, 450.0], (gy1, gy2)

# hovering over the Y step: the crossing line follows the snapped point, parallel to the X axis
log.clear()
tool.on_pick_hover(ImagePoint(90, 100))
assert tool._define._snap_cross.visible and log == [("blocked", False)], log
cx1, cy1, cx2, cy2 = tool._define._snap_cross.line
(ux, uy), _ = axis_directions(p.angle_deg)
assert close((cx2 - cx1) * vx + (cy2 - cy1) * vy, 0.0, tol=1e-6)
d = (90 - 50) * vx + (100 - 400) * vy
sx, sy = 50 + d * vx, 400 + d * vy  # the snapped point lies on the cross line
assert abs((sx - cx1) * uy - (sy - cy1) * ux) < 1e-6
log.clear()
tool.on_pick_hover(ImagePoint(48, 380))  # too near the X axis: not allowed
assert log == [("blocked", True)], log

_, msgs = click(2, 48, 380, 100.0)
assert msgs == [(STR.AXES_DEFINE, STR.AXIS_TOO_SHORT)] and tool._define._step == 2, msgs
lg, msgs = click(2, 90, 100, 100.0)  # a good click far off the guide snaps onto it
assert not msgs and ("commit", STR.AXES_MSG_DEFINED) in lg and "fit" in lg, (lg, msgs)
cal = host.doc.axes
assert close(cal.y_len_px, d) and cal.lines_visible and not tool.picking and tool._define._picked_origin is None and tool._define._picked_x_axis is None
fx, fy = cal.y_end()
assert close(fx, sx) and close(fy, sy)
(ux, uy), _ = cal.directions()
assert close((fx - cal.origin_x_px) * ux + (fy - cal.origin_y_px) * uy, 0.0, tol=1e-6)  # exactly at right angles
vv = cal.to_data(ImagePoint(x=fx, y=fy))
assert close(vv[0], 0.0, tol=1e-6) and close(vv[1], 100.0)

# clicking on the other side of the X axis gives a negative Y length
host.doc = Document()
tool._define._picked_origin = at.PickedOrigin(point=ImagePoint(50.0, 100.0), x0_V=0.0, y0_mA=0.0)
tool._define._picked_x_axis = at.PickedXAxis(angle_deg=0.0, x_len_px=300.0, x1_V=300.0)
tool._define._snap_cross = None
click(2, 70, 300, 50.0)
assert host.doc.axes.y_len_px < 0 and close(host.doc.axes.y_len_px, -200.0), host.doc.axes

# defining is only for a template without axes
reset(axes=level)
tool.start_define()
assert not tool.picking
print("define axes: ok")

####################################################################################################
##  AXES  >  Editing and re-picking points
####################################################################################################
# ================================================================ Edit (the definition popup, filled in)
del tool.items.marker, tool.items.drop, tool.popup_anchor, tool._define._show_expected_point
markers = []
tool.items.marker = lambda pt: markers.append(("marker", pt.x, pt.y)) or "m"
tool.items.drop = lambda marker: markers.append("dropped")
tool.popup_anchor = lambda pt: ("near", 49)


def edit(which, reply, axes=level):
    global answer
    answer = reply
    reset(axes=axes)
    markers.clear()
    tool.edit_axis_point(which)
    return list(log)


lg = edit(AxisPoint.ORIGIN, [10.0, 5.0])
assert asked[0][:2] == (STR.AXIS_ORIGIN_TITLE, [("Plate Volts:", "0.0"), ("Plate milliamps:", "0.0")]), asked
assert asked[0][2:] == ("near", 49), asked
assert markers == [("marker", 50, 400), "dropped"], markers
assert (host.doc.axes.x0_V, host.doc.axes.y0_mA) == (10.0, 5.0) and ("commit",
        STR.AXIS_MSG_VALUES_CHANGED.format(name=STR.AXIS_ORIGIN_TITLE)) in lg
lg = edit(AxisPoint.X, [250.0])
assert asked[0][:2] == (STR.AXIS_POINT_X, [("Plate Volts:", "300.0")]) and host.doc.axes.x1_V == 250.0
assert markers[0] == ("marker", 350, 400)
lg = edit(AxisPoint.Y, [80.0])
assert asked[0][:2] == (STR.AXIS_POINT_Y, [("Plate milliamps:", "50.0")]) and host.doc.axes.y1_mA == 80.0
assert markers[0] == ("marker", 50, 50)
lg = edit(AxisPoint.X, [300.0])  # the same value: no change, not marked modified
assert host.doc.axes == level and lg == [("status", STR.NO_CHANGE)], lg
lg = edit(AxisPoint.X, None)  # cancelled
assert host.doc.axes == level and lg == [] and markers[-1] == "dropped"
lg = edit(AxisPoint.X, [0.0])  # the same as the origin's value
same_value_msg = (STR.AXES_EDIT, STR.AXIS_REFERENCE_SAME_VALUE)
assert host.doc.axes == level and lg == [] and MSGS == [same_value_msg], (lg, MSGS)
lg = edit(AxisPoint.ORIGIN, [300.0, 0.0])  # the origin's volts would equal the X point's
assert host.doc.axes == level and len(MSGS) == 1
lg = edit(AxisPoint.ORIGIN, [0.0, 0.0], axes=AC(origin_x_px=50, origin_y_px=400, angle_deg=1.5, x_len_px=300, y_len_px=350,
        x0_V=0.1, y0_mA=-2.5, x1_V=300, y1_mA=50))
assert asked[0][1] == [("Plate Volts:", "0.1"), ("Plate milliamps:", "-2.5")], asked  # the exact stored numbers
print("edit points: ok")


# ================================================================ choosing a new position
# (these tests start with the axes hidden)
hidden_level = replace(level, lines_visible=False, numbers_visible=False, titles_visible=False)


def start(which, axes=level, visible=False):
    reset(axes=axes, visible=visible)
    markers.clear()
    tool.select_new_axis_point(which)
    assert tool._active is tool._select_new


def pick(which, pos, axes=level, visible=False):
    start(which, axes, visible)
    tool.on_click(ImagePoint(*pos))


def committed():
    return [e for e in log if isinstance(e, tuple) and e[0] == "commit"]


start(AxisPoint.X)  # starting: zoom in on the point, picking cursor, the warning in the message area, no circle
assert ("picking", True) in log and ("zoom", 350.0, 400.0, at.AUTO_ZOOM) in log, log
status = [e[1] for e in log if isinstance(e, tuple) and e[0] == "prompt"][0]
assert status.startswith(STR.AXIS_SELECT_NEW_PROMPT.format(name=STR.AXIS_POINT_X, warning="").rstrip())
assert at.SELECT_NEW_WARNINGS[AxisPoint.X] in status
assert [m for m in markers if m != "dropped"] == [], markers
assert tool._select_new._cross is not None and tool._select_new._guide is not None
start(AxisPoint.ORIGIN)
assert at.SELECT_NEW_WARNINGS[AxisPoint.ORIGIN] in [e[1] for e in log if e[0] == "prompt"][0] and tool._select_new._cross is None
start(AxisPoint.Y)
assert at.SELECT_NEW_WARNINGS[AxisPoint.Y] in [e[1] for e in log if e[0] == "prompt"][0]
assert at.SELECT_NEW_WARNINGS[AxisPoint.X] == (
    "Adjusting the X axis reference point may change the Y axis reference point, "
    "check for best fit to underlying graph")
assert at.SELECT_NEW_WARNINGS[AxisPoint.ORIGIN].startswith(
    "Adjusting the origin reference point will change the X and Y axis reference point, check")
tool.handle_escape()
assert not tool.picking and ("status", STR.AXES_MSG_SELECT_CANCELLED) in log

# hover: the guides for the other point. (The image-sized line is replaced by (x, y, dx, dy) so the
# tests can see where it goes and which way.) Moving X: a line through the origin along the new Y
# axis, and a line across it, parallel to the X axis, at the new Y point.
tool.image_line = lambda x, y, dx, dy: (x, y, dx, dy)
start(AxisPoint.X)
tool.on_pick_hover(ImagePoint(345, 380))
cand = level.with_x_end_at(ImagePoint(x=345, y=380))
(ux, uy), (vx, vy) = cand.directions()
guide, cross = tool._select_new._guide.line, tool._select_new._cross.line
assert guide[:2] == (50, 400) and close(guide[2], vx) and close(guide[3], vy)
assert close(cross[0], cand.y_end()[0]) and close(cross[1], cand.y_end()[1])
assert close(cross[2], ux) and close(cross[3], uy)
assert log[-1] == ("blocked", False)
start(AxisPoint.Y)  # moving Y: the mirror image
tool.on_pick_hover(ImagePoint(40, 70))
cand = level.with_y_end_at(ImagePoint(x=40, y=70))
(ux, uy), (vx, vy) = cand.directions()
guide, cross = tool._select_new._guide.line, tool._select_new._cross.line
assert close(guide[2], ux) and close(guide[3], uy) and close(cross[2], vx) and close(cross[3], vy)
assert close(cross[0], cand.x_end()[0]) and close(cross[1], cand.x_end()[1])
# the "not allowed" cursor over a spot that is too short or off the image
for which, pos, expect in ((AxisPoint.X, (60, 400), True), (AxisPoint.X, (500, 400), True), (AxisPoint.X, (345, 380), False),
                           (AxisPoint.ORIGIN, (-5, 400), True), (AxisPoint.ORIGIN, (60, 390), False), (AxisPoint.Y, (50, 399), True)):
    start(which)
    tool.on_pick_hover(ImagePoint(*pos))
    assert log[-1] == ("blocked", expect), (which, pos, log[-1])

# a click: the value popup (filled in) comes up; accepting it keeps the move, and the view zooms back out
answer = [level.x1_V]  # OK with the values as they are
pick(AxisPoint.X, (345, 380))
assert close(host.doc.axes.x_end()[0], 345) and close(host.doc.axes.x_end()[1], 380)
assert host.doc.axes.y_len_px == level.y_len_px
assert committed() == [("commit", "X axis reference point moved.  " + at.SELECT_NEW_WARNINGS[AxisPoint.X])] and "fit" in log
assert not tool.picking and host.doc.axes.lines_visible is False
assert len(asked) == 1 and asked[0][:2] == (STR.AXIS_POINT_X, [("Plate Volts:", "300.0")]), asked
assert markers == [("marker", 345, 380), "dropped"], markers  # the marker is at the new position
pick(AxisPoint.ORIGIN, (60, 390))  # the origin was (0, 0): no popup
assert (host.doc.axes.origin_x_px, host.doc.axes.origin_y_px) == (60,
        390) and committed()[0][1].startswith("Origin moved.")
assert asked == [] and "fit" in log
answer = [level.y1_mA]
pick(AxisPoint.Y, (40, 60))
assert close(host.doc.axes.y_end()[0], 40) and close(host.doc.axes.y_end()[1], 60)
assert host.doc.axes.x_len_px == level.x_len_px
assert committed()[0][1].startswith("Y axis reference point moved.")
for which, pos in ((AxisPoint.X, (500, 400)), (AxisPoint.X, (60, 400)), (AxisPoint.ORIGIN, (-5, 400)), (AxisPoint.Y, (50, 399))):
    pick(which, pos)  # refused: nothing changes, and it is still picking
    assert MSGS and host.doc.axes == hidden_level and tool.picking and not committed(), (which, pos)
# the move and the values are accepted or rejected together
answer = [400.0]
pick(AxisPoint.X, (345, 380))
assert close(host.doc.axes.x_end()[0], 345) and host.doc.axes.x1_V == 400.0
assert committed()[0][1] == "X axis reference point moved and its values changed.  " + at.SELECT_NEW_WARNINGS[AxisPoint.X]
answer = None  # cancelled
pick(AxisPoint.X, (345, 380))
assert host.doc.axes == hidden_level and not committed() and not tool.picking and "fit" in log
assert ("status", STR.AXIS_MSG_NOT_MOVED.format(name=STR.AXIS_POINT_X)) in log
assert markers == [("marker", 345, 380), "dropped"], markers
answer = [level.x0_V]  # a value equal to the origin's: refused with a warning
MSGS.clear()
pick(AxisPoint.X, (345, 380))
assert host.doc.axes == hidden_level and not committed() and MSGS
assert ("status", STR.AXIS_MSG_NOT_MOVED.format(name=STR.AXIS_POINT_X)) in log
nonzero = replace(level, x0_V=1.0, y0_mA=2.0)
answer = [1.0, 2.0]  # an origin that was not (0, 0) does get the popup, with its values
pick(AxisPoint.ORIGIN, (60, 390), axes=nonzero)
assert asked[0][:2] == (STR.AXIS_ORIGIN_TITLE, [("Plate Volts:", "1.0"), ("Plate milliamps:", "2.0")]), asked
assert (host.doc.axes.origin_x_px, host.doc.axes.origin_y_px) == (60, 390)
answer = None
pick(AxisPoint.ORIGIN, (60, 390), axes=nonzero)
assert host.doc.axes == replace(nonzero, lines_visible=False, numbers_visible=False,
        titles_visible=False) and not committed()
answer = [level.x1_V]
pick(AxisPoint.ORIGIN, (50, 400))  # the same place: no change
assert host.doc.axes == hidden_level and ("status", STR.NO_CHANGE) in log
assert not committed() and not tool.picking
start(AxisPoint.X)
tool.on_click(ImagePoint(345, 380))
assert tool._define._picked_origin is None and tool._define._picked_x_axis is None and tool._select_new._which is None
assert tool._select_new._cross is None and tool._select_new._guide is None
print("select new position: ok")

####################################################################################################
##  AXES  >  Hover circle near a point
####################################################################################################
# ================================================================ the circle near an axis point
del tool.items.marker, tool.items.drop
made, dropped = [], []
tool.items.marker = lambda pt: made.append((pt.x, pt.y)) or ("marker", len(made))
tool.items.drop = lambda m: dropped.append(m)


def hover(x, y, visible=True, axes=level):
    host.doc.axes = None if axes is None else replace(
        axes, lines_visible=visible, numbers_visible=visible, titles_visible=visible)
    tool.update_near(ImagePoint(x, y))


reset(axes=level)
made.clear(); dropped.clear()
hover(200, 200)  # away from every point
assert tool.near_point is None and made == [] and log == []
hover(50 + 25, 400)  # just outside the blue circle (radius 24.5): not near
assert tool.near_point is None and made == []
hover(50 + 24, 400)
assert tool.near_point == AxisPoint.ORIGIN and made == [(50, 400)]
hover(200, 200)
made.clear(); dropped.clear()
host.doc.axes = level
for pos, expect in (((60, 390), AxisPoint.ORIGIN), ((50 + 25, 400), None), ((350, 400 - 24), AxisPoint.X), ((200, 200), None)):
    clicked[0] = pos  # a right click at this screen position (the viewport is the image here)
    assert tool.axis_point_near(pos) == expect, pos
hover(60, 390)  # near the origin, axes visible: the circle, no redraw
assert tool.near_point == AxisPoint.ORIGIN and made == [(50, 400)] and log == []
hover(62, 388)
assert len(made) == 1  # still near: nothing new
hover(340, 420)  # moves on to the X point
assert tool.near_point == AxisPoint.X and made[-1] == (350, 400) and dropped == [("marker", 1)] and log == []
hover(200, 200)  # away: the circle goes
assert tool.near_point is None and dropped[-1] == ("marker", 2)
made.clear(); dropped.clear(); log.clear()  # hidden axes are shown while near, and hidden again
hover(60, 390, visible=False)
assert log == [("redraw", False)] and tool.near_point == AxisPoint.ORIGIN
hover(340, 420, visible=False)  # from point to point: the axes stay shown, no extra redraw
assert log == [("redraw", False)]
hover(200, 200, visible=False)
assert log == [("redraw", False), ("redraw", False)] and tool.near_point is None
hover(60, 390)  # not without axes, not while picking
host.doc.axes = None
tool.update_near(ImagePoint(60, 390))
assert tool.near_point is None
hover(60, 390)
assert tool.near_point == AxisPoint.ORIGIN
tool.select_new_axis_point(AxisPoint.X)  # starting to pick takes the circle away
assert tool.near_point is None
tool._active = tool._select_new
hover(60, 390)  # and none is shown while picking
assert tool.near_point is None
tool.cancel(message=None)
print("near point circle: ok")

# the axis point near a right click
host.doc.axes = level
clicked[0] = (60.0, 395.0)
assert tool.axis_point_near("pos") is AxisPoint.ORIGIN
clicked[0] = (200.0, 200.0)
assert tool.axis_point_near("pos") is None
print("ALL OK")
