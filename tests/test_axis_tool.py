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

import contextlib

from qt_stubs import MSGS, FakeItem, FakeScene, FakeImage, PF, close  # noqa: F401

import pcg.ui.tools.axis_tool as at
from pcg.core.aliases import ImagePoint, ViewportPoint
from pcg import strings as STR
from pcg.core.axis_calibration import AxisCalibration as AC, AxisPoint, axis_directions
from pcg.core.document import Document
from helpers import patched

level = AC(origin=ImagePoint(x=50, y=400), angle_deg=0, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)


@contextlib.contextmanager
def bench():
    """An axis tool on a fake view, scene and host, with the names it draws with replaced by fakes. Gives the tool and
    everything the fakes record; `answer` is what the value popup answers next."""
    b = types.SimpleNamespace(log=[], asked=[], answer=None, clicked=[(0.0, 0.0)])

    def fake_ask(parent, title, fields, near=None, clearance=0):
        b.asked.append((title, [(f.label, f.text) for f in fields], near, clearance))
        return b.answer

    host = types.SimpleNamespace(
        doc=Document(), image=FakeImage(450, 450),
        image_item=types.SimpleNamespace(sceneBoundingRect=lambda: "bounds"),
        show_status_message=lambda text: b.log.append(("status", text)),
        show_prompt=lambda text: b.log.append(("prompt", text)),
        clear_prompt=lambda: b.log.append(("prompt", "")),
        update_menus=lambda: None,
        commit=lambda message=None: b.log.append(("commit", message)),
        redraw_overlays=lambda: b.log.append(("redraw", b.host.doc.axes is None or b.host.doc.axes.lines_visible)),
        animate_to_fit=lambda: b.log.append("fit"))
    view = types.SimpleNamespace(
        set_picking=lambda on: b.log.append(("picking", on)),
        set_blocked=lambda blocked: b.log.append(("blocked", blocked)),
        animate_to=lambda **k: b.log.append(("zoom", k.get("x"), k.get("y"), k.get("magnification"))),
        viewport=lambda: types.SimpleNamespace(mapToGlobal=lambda p: ("global", p), mapFromGlobal=lambda pos: pos),
        mapFromScene=lambda pt: (pt.x, pt.y),
        viewport_point=lambda point: ViewportPoint(*point),  # the viewport is the image, unzoomed
        viewport_point_of_global=lambda pos: ViewportPoint(*b.clicked[0]),
        mapToScene=lambda p: ImagePoint(*b.clicked[0]))
    scene = FakeScene()
    b.host, b.view, b.scene = host, view, scene
    with patched(
            at,
            QPointF=PF,
            QLineF=lambda *a: tuple(a) if len(a) != 2 else (*a[0], *a[1]),
            qpointf=lambda point: point,
            QGraphicsLineItem=type("FakeLine", (FakeItem,), {}),
            QGraphicsEllipseItem=FakeItem,
            cosmetic_pen=lambda color, width: ("pen", width),
            MARKER_COLOR=None,
            QGraphicsItem=types.SimpleNamespace(GraphicsItemFlag=types.SimpleNamespace(ItemIgnoresTransformations=1)),
            QMessageBox=types.SimpleNamespace(warning=lambda parent, title, text: MSGS.append((title, text))),
            ask_numbers=fake_ask):
        b.tool = at.AxisTool(view=view, scene=scene, host=host)
        yield b


def reset(b, axes=None, visible=True):
    b.tool.cancel(message=None)
    b.host.doc = Document(
        axes=None if axes is None else replace(axes, lines_visible=visible, numbers_visible=visible,
                titles_visible=visible))
    b.log.clear()
    b.asked.clear()
    MSGS.clear()


# ================================================================ defining the axes
def click(b, step, x, y, value):
    b.answer = None if value is None else [value]
    b.tool._active_tool = b.tool._define_tool
    b.tool._define_tool._step = step
    b.log.clear()
    MSGS.clear()
    b.tool.on_click(ImagePoint(x, y))
    return list(b.log), list(MSGS)


def committed(b):
    return [e for e in b.log if isinstance(e, tuple) and e[0] == "commit"]


def hover(b, x, y, visible=True, axes=level):
    b.host.doc.axes = None if axes is None else replace(
        axes, lines_visible=visible, numbers_visible=visible, titles_visible=visible)
    b.tool.update_near_point(ImagePoint(x, y))


####################################################################################################
##  AXES  >  Defining axes by clicking
####################################################################################################
def test_defining_axes_by_clicking():
    with bench() as b:
        reset(b)
        b.tool.start_define()
        assert b.tool.picking and ("picking", True) in b.log and ("zoom", "low", "high", at.AUTO_ZOOM) in b.log, b.log
        assert ("prompt", at.DEFINE_PROMPTS[0]) in b.log
        b.tool.cancel(message="x")
        assert not b.tool.picking and ("picking", False) in b.log
        b.tool.start_define()
        b.tool.handle_escape()  # Esc cancels
        assert not b.tool.picking and ("status", STR.AXES_MSG_CANCELLED) in b.log and b.log[-1] != ("prompt", "x")
        assert [e for e in b.log if e[0] == "prompt"][-1] == ("prompt", "")  # the prompt goes with the tool
        assert b.tool.handle_escape() is False  # nothing to cancel


def test_picking_origin_then_x_and_y():
    with bench() as b:
        # the origin step, then X and Y by hand
        reset(b)
        b.tool._guide_items.marker = lambda pt: ("marker", pt.x, pt.y)
        real_drop = b.tool._guide_items.drop  # (still used for the guide lines, which clear() drops one by one)
        b.tool._guide_items.drop = lambda m: b.log.append("drop") if isinstance(m, tuple) else real_drop(m)
        b.tool.popup_anchor = lambda pt: (None, 0)
        b.tool._define_tool._show_expected_point = lambda step: None
        b.tool._active_tool = b.tool._define_tool
        b.tool._define_tool._step = 0  # the origin popup asks for two values
        b.answer = [0.0, 0.0]
        b.tool.on_click(ImagePoint(50, 400))
        assert b.tool._define_tool._picked_origin == at.PickedOrigin(point=ImagePoint(50.0, 400.0), x0_V=0.0, y0_mA=0.0) and b.tool._define_tool._step == 1
        assert b.asked[-1][0] == STR.AXIS_ORIGIN_TITLE and b.asked[-1][1] == [("Plate Volts:", "0.0"), ("Plate milliamps:", "0.0")]
        b.tool._define_tool._snap_cross = None

        # hovering while picking the X point: too close to the origin is "not allowed", far away is fine
        b.log.clear()
        b.tool.on_pick_hover(ImagePoint(60, 400))
        b.tool.on_pick_hover(ImagePoint(350, 380))
        assert b.log == [("blocked", True), ("blocked", False)], b.log

        # an X point too short (10 px < 20% of 450 = 90 px) is refused with the message, nothing stored
        b.asked.clear()
        _, msgs = click(b, 1, 60, 400, 300.0)
        assert msgs == [(STR.AXES_DEFINE, STR.AXIS_TOO_SHORT)], msgs
        assert b.tool._define_tool._step == 1 and b.tool._define_tool._picked_x_axis is None and not b.asked
        _, msgs = click(b, 1, 350, 380, 0.0)  # same value as the origin's
        assert msgs == [(STR.AXES_DEFINE, STR.AXIS_SAME_VALUE)], msgs
        lg, msgs = click(b, 1, 350, 380, 300.0)
        assert not msgs and b.tool._define_tool._step == 2, (lg, msgs)
        p = b.tool._define_tool._picked_x_axis
        assert close(p.angle_deg, math.degrees(math.atan2(20, 300))) and close(p.x_len_px, math.hypot(300, 20)), p
        assert p.x1_V == 300.0, p
        assert b.tool._define_tool._snap_cross is not None and b.tool._define_tool._snap_cross.visible is False

        # the guide goes through the origin at right angles to the X axis, across the whole image
        _, (vx, vy) = axis_directions(p.angle_deg)
        guides = [i for i in b.tool._guide_items._items if getattr(i, "line", None) is not None and i is not b.tool._define_tool._snap_cross]
        assert len(guides) == 1
        gx1, gy1, gx2, gy2 = guides[0].line
        assert close((gx2 - gx1) * 300 + (gy2 - gy1) * -20, 0.0, tol=1e-6)
        assert [round(g, 6) for g in sorted((gy1, gy2))] == [0.0, 450.0], (gy1, gy2)

        # hovering over the Y step: the crossing line follows the snapped point, parallel to the X axis
        b.log.clear()
        b.tool.on_pick_hover(ImagePoint(90, 100))
        assert b.tool._define_tool._snap_cross.visible and b.log == [("blocked", False)], b.log
        cx1, cy1, cx2, cy2 = b.tool._define_tool._snap_cross.line
        (ux, uy), _ = axis_directions(p.angle_deg)
        assert close((cx2 - cx1) * vx + (cy2 - cy1) * vy, 0.0, tol=1e-6)
        d = (90 - 50) * vx + (100 - 400) * vy
        sx, sy = 50 + d * vx, 400 + d * vy  # the snapped point lies on the cross line
        assert abs((sx - cx1) * uy - (sy - cy1) * ux) < 1e-6
        b.log.clear()
        b.tool.on_pick_hover(ImagePoint(48, 380))  # too near the X axis: not allowed
        assert b.log == [("blocked", True)], b.log

        _, msgs = click(b, 2, 48, 380, 100.0)
        assert msgs == [(STR.AXES_DEFINE, STR.AXIS_TOO_SHORT)] and b.tool._define_tool._step == 2, msgs
        lg, msgs = click(b, 2, 90, 100, 100.0)  # a good click far off the guide snaps onto it
        assert not msgs and ("commit", STR.AXES_MSG_DEFINED) in lg and "fit" in lg, (lg, msgs)
        cal = b.host.doc.axes
        assert close(cal.y_len_px, d) and cal.lines_visible and not b.tool.picking and b.tool._define_tool._picked_origin is None and b.tool._define_tool._picked_x_axis is None
        fx, fy = cal.y_end()
        assert close(fx, sx) and close(fy, sy)
        (ux, uy), _ = cal.directions()
        assert close((fx - cal.origin.x) * ux + (fy - cal.origin.y) * uy, 0.0, tol=1e-6)  # exactly at right angles
        vv = cal.to_data(ImagePoint(x=fx, y=fy))
        assert close(vv[0], 0.0, tol=1e-6) and close(vv[1], 100.0)

        # clicking on the other side of the X axis gives a negative Y length
        b.host.doc = Document()
        b.tool._define_tool._picked_origin = at.PickedOrigin(point=ImagePoint(50.0, 100.0), x0_V=0.0, y0_mA=0.0)
        b.tool._define_tool._picked_x_axis = at.PickedXAxis(angle_deg=0.0, x_len_px=300.0, x1_V=300.0)
        b.tool._define_tool._snap_cross = None
        click(b, 2, 70, 300, 50.0)
        assert b.host.doc.axes.y_len_px < 0 and close(b.host.doc.axes.y_len_px, -200.0), b.host.doc.axes


def test_no_defining_when_axes_exist():
    with bench() as b:
        # defining is only for a template without axes
        reset(b, axes=level)
        b.tool.start_define()
        assert not b.tool.picking
        print("define axes: ok")


####################################################################################################
##  AXES  >  Editing and re-picking points
####################################################################################################
def test_editing_a_point():
    with bench() as b:
        # ================================================================ Edit (the definition popup, filled in)
        markers = []
        b.tool._guide_items.marker = lambda pt: markers.append(("marker", pt.x, pt.y)) or "m"
        real_drop = b.tool._guide_items.drop  # (still used for the guide lines, which clear() drops one by one)
        b.tool._guide_items.drop = lambda m: markers.append("dropped") if m == "m" else real_drop(m)
        b.tool.popup_anchor = lambda pt: ("near", 49)

        def edit(b, which, reply, axes=level):
            b.answer = reply
            reset(b, axes=axes)
            markers.clear()
            b.tool.edit_axis_point(which)
            return list(b.log)

        lg = edit(b, AxisPoint.ORIGIN, [10.0, 5.0])
        assert b.asked[0][:2] == (STR.AXIS_ORIGIN_TITLE, [("Plate Volts:", "0.0"), ("Plate milliamps:", "0.0")]), b.asked
        assert b.asked[0][2:] == ("near", 49), b.asked
        assert markers == [("marker", 50, 400), "dropped"], markers
        assert (b.host.doc.axes.x0_V, b.host.doc.axes.y0_mA) == (10.0, 5.0) and ("commit",
                STR.AXIS_MSG_VALUES_CHANGED.format(name=STR.AXIS_ORIGIN_TITLE)) in lg
        lg = edit(b, AxisPoint.X, [250.0])
        assert b.asked[0][:2] == (STR.AXIS_POINT_X, [("Plate Volts:", "300.0")]) and b.host.doc.axes.x1_V == 250.0
        assert markers[0] == ("marker", 350, 400)
        lg = edit(b, AxisPoint.Y, [80.0])
        assert b.asked[0][:2] == (STR.AXIS_POINT_Y, [("Plate milliamps:", "50.0")]) and b.host.doc.axes.y1_mA == 80.0
        assert markers[0] == ("marker", 50, 50)
        lg = edit(b, AxisPoint.X, [300.0])  # the same value: no change, not marked modified
        assert b.host.doc.axes == level and lg == [("status", STR.NO_CHANGE)], lg
        lg = edit(b, AxisPoint.X, None)  # cancelled
        assert b.host.doc.axes == level and lg == [] and markers[-1] == "dropped"
        lg = edit(b, AxisPoint.X, [0.0])  # the same as the origin's value
        same_value_msg = (STR.AXES_EDIT, STR.AXIS_REFERENCE_SAME_VALUE)
        assert b.host.doc.axes == level and lg == [] and MSGS == [same_value_msg], (lg, MSGS)
        lg = edit(b, AxisPoint.ORIGIN, [300.0, 0.0])  # the origin's volts would equal the X point's
        assert b.host.doc.axes == level and len(MSGS) == 1
        lg = edit(b, AxisPoint.ORIGIN, [0.0, 0.0], axes=AC(origin=ImagePoint(x=50, y=400), angle_deg=1.5, x_len_px=300, y_len_px=350,
                x0_V=0.1, y0_mA=-2.5, x1_V=300, y1_mA=50))
        assert b.asked[0][1] == [("Plate Volts:", "0.1"), ("Plate milliamps:", "-2.5")], b.asked  # the exact stored numbers
        print("edit points: ok")

        # ================================================================ choosing a new position
        # (these tests start with the axes hidden)
        hidden_level = replace(level, lines_visible=False, numbers_visible=False, titles_visible=False)

        def start(b, which, axes=level, visible=False):
            reset(b, axes=axes, visible=visible)
            markers.clear()
            b.tool.select_new_axis_point(which)
            assert b.tool._active_tool is b.tool._axis_point_tool

        def pick(b, which, pos, axes=level, visible=False):
            start(b, which, axes, visible)
            b.tool.on_click(ImagePoint(*pos))

        start(b, AxisPoint.X)  # starting: zoom in on the point, picking cursor, the warning in the message area, no circle
        assert ("picking", True) in b.log and ("zoom", 350.0, 400.0, at.AUTO_ZOOM) in b.log, b.log
        status = [e[1] for e in b.log if isinstance(e, tuple) and e[0] == "prompt"][0]
        assert status.startswith(STR.AXIS_SELECT_NEW_PROMPT.format(name=STR.AXIS_POINT_X, warning="").rstrip())
        assert at.SELECT_NEW_WARNINGS[AxisPoint.X] in status
        assert [m for m in markers if m != "dropped"] == [], markers
        assert b.tool._axis_point_tool._cross is not None and b.tool._axis_point_tool._guide is not None
        start(b, AxisPoint.ORIGIN)
        assert at.SELECT_NEW_WARNINGS[AxisPoint.ORIGIN] in [e[1] for e in b.log if e[0] == "prompt"][0] and b.tool._axis_point_tool._cross is None
        start(b, AxisPoint.Y)
        assert at.SELECT_NEW_WARNINGS[AxisPoint.Y] in [e[1] for e in b.log if e[0] == "prompt"][0]
        assert at.SELECT_NEW_WARNINGS[AxisPoint.X] == (
            "Adjusting the X axis reference point may change the Y axis reference point, "
            "check for best fit to underlying graph")
        assert at.SELECT_NEW_WARNINGS[AxisPoint.ORIGIN].startswith(
            "Adjusting the origin reference point will change the X and Y axis reference point, check")
        b.tool.handle_escape()
        assert not b.tool.picking and ("status", STR.AXES_MSG_SELECT_CANCELLED) in b.log

        # hover: the guides for the other point. (The image-sized line is replaced by (x, y, dx, dy), the point and the direction, so the
        # tests can see where it goes and which way.) Moving X: a line through the origin along the new Y
        # axis, and a line across it, parallel to the X axis, at the new Y point.
        b.tool.image_line = lambda through, direction: (*through, *direction)
        start(b, AxisPoint.X)
        b.tool.on_pick_hover(ImagePoint(345, 380))
        cand = level.with_x_end_at(ImagePoint(x=345, y=380))
        (ux, uy), (vx, vy) = cand.directions()
        guide, cross = b.tool._axis_point_tool._guide.line, b.tool._axis_point_tool._cross.line
        assert guide[:2] == (50, 400) and close(guide[2], vx) and close(guide[3], vy)
        assert close(cross[0], cand.y_end()[0]) and close(cross[1], cand.y_end()[1])
        assert close(cross[2], ux) and close(cross[3], uy)
        assert b.log[-1] == ("blocked", False)
        start(b, AxisPoint.Y)  # moving Y: the mirror image
        b.tool.on_pick_hover(ImagePoint(40, 70))
        cand = level.with_y_end_at(ImagePoint(x=40, y=70))
        (ux, uy), (vx, vy) = cand.directions()
        guide, cross = b.tool._axis_point_tool._guide.line, b.tool._axis_point_tool._cross.line
        assert close(guide[2], ux) and close(guide[3], uy) and close(cross[2], vx) and close(cross[3], vy)
        assert close(cross[0], cand.x_end()[0]) and close(cross[1], cand.x_end()[1])
        # the "not allowed" cursor over a spot that is too short or off the image
        for which, pos, expect in ((AxisPoint.X, (60, 400), True), (AxisPoint.X, (500, 400), True), (AxisPoint.X, (345, 380), False),
                                   (AxisPoint.ORIGIN, (-5, 400), True), (AxisPoint.ORIGIN, (60, 390), False), (AxisPoint.Y, (50, 399), True)):
            start(b, which)
            b.tool.on_pick_hover(ImagePoint(*pos))
            assert b.log[-1] == ("blocked", expect), (which, pos, b.log[-1])

        # a click: the value popup (filled in) comes up; accepting it keeps the move, and the view zooms back out
        b.answer = [level.x1_V]  # OK with the values as they are
        pick(b, AxisPoint.X, (345, 380))
        assert close(b.host.doc.axes.x_end()[0], 345) and close(b.host.doc.axes.x_end()[1], 380)
        assert b.host.doc.axes.y_len_px == level.y_len_px
        assert committed(b) == [("commit", "X axis reference point moved.  " + at.SELECT_NEW_WARNINGS[AxisPoint.X])] and "fit" in b.log
        assert not b.tool.picking and b.host.doc.axes.lines_visible is False
        assert len(b.asked) == 1 and b.asked[0][:2] == (STR.AXIS_POINT_X, [("Plate Volts:", "300.0")]), b.asked
        assert markers == [("marker", 345, 380), "dropped"], markers  # the marker is at the new position
        pick(b, AxisPoint.ORIGIN, (60, 390))  # the origin was (0, 0): no popup
        assert (b.host.doc.axes.origin.x, b.host.doc.axes.origin.y) == (60,
                390) and committed(b)[0][1].startswith("Origin moved.")
        assert b.asked == [] and "fit" in b.log
        b.answer = [level.y1_mA]
        pick(b, AxisPoint.Y, (40, 60))
        assert close(b.host.doc.axes.y_end()[0], 40) and close(b.host.doc.axes.y_end()[1], 60)
        assert b.host.doc.axes.x_len_px == level.x_len_px
        assert committed(b)[0][1].startswith("Y axis reference point moved.")
        for which, pos in ((AxisPoint.X, (500, 400)), (AxisPoint.X, (60, 400)), (AxisPoint.ORIGIN, (-5, 400)), (AxisPoint.Y, (50, 399))):
            pick(b, which, pos)  # refused: nothing changes, and it is still picking
            assert MSGS and b.host.doc.axes == hidden_level and b.tool.picking and not committed(b), (which, pos)
        # the move and the values are accepted or rejected together
        b.answer = [400.0]
        pick(b, AxisPoint.X, (345, 380))
        assert close(b.host.doc.axes.x_end()[0], 345) and b.host.doc.axes.x1_V == 400.0
        assert committed(b)[0][1] == "X axis reference point moved and its values changed.  " + at.SELECT_NEW_WARNINGS[AxisPoint.X]
        b.answer = None  # cancelled
        pick(b, AxisPoint.X, (345, 380))
        assert b.host.doc.axes == hidden_level and not committed(b) and not b.tool.picking and "fit" in b.log
        assert ("status", STR.AXIS_MSG_NOT_MOVED.format(name=STR.AXIS_POINT_X)) in b.log
        assert markers == [("marker", 345, 380), "dropped"], markers
        b.answer = [level.x0_V]  # a value equal to the origin's: refused with a warning
        MSGS.clear()
        pick(b, AxisPoint.X, (345, 380))
        assert b.host.doc.axes == hidden_level and not committed(b) and MSGS
        assert ("status", STR.AXIS_MSG_NOT_MOVED.format(name=STR.AXIS_POINT_X)) in b.log
        nonzero = replace(level, x0_V=1.0, y0_mA=2.0)
        b.answer = [1.0, 2.0]  # an origin that was not (0, 0) does get the popup, with its values
        pick(b, AxisPoint.ORIGIN, (60, 390), axes=nonzero)
        assert b.asked[0][:2] == (STR.AXIS_ORIGIN_TITLE, [("Plate Volts:", "1.0"), ("Plate milliamps:", "2.0")]), b.asked
        assert (b.host.doc.axes.origin.x, b.host.doc.axes.origin.y) == (60, 390)
        b.answer = None
        pick(b, AxisPoint.ORIGIN, (60, 390), axes=nonzero)
        assert b.host.doc.axes == replace(nonzero, lines_visible=False, numbers_visible=False,
                titles_visible=False) and not committed(b)
        b.answer = [level.x1_V]
        pick(b, AxisPoint.ORIGIN, (50, 400))  # the same place: no change
        assert b.host.doc.axes == hidden_level and ("status", STR.NO_CHANGE) in b.log
        assert not committed(b) and not b.tool.picking
        start(b, AxisPoint.X)
        b.tool.on_click(ImagePoint(345, 380))
        assert b.tool._define_tool._picked_origin is None and b.tool._define_tool._picked_x_axis is None and b.tool._axis_point_tool._moving_point is None
        assert b.tool._axis_point_tool._cross is None and b.tool._axis_point_tool._guide is None
        print("select new position: ok")


####################################################################################################
##  AXES  >  Hover circle near a point
####################################################################################################
def test_hover_circle():
    with bench() as b:
        # ================================================================ the circle near an axis point
        made, dropped = [], []
        b.tool._guide_items.marker = lambda pt: made.append((pt.x, pt.y)) or ("marker", len(made))
        real_drop = b.tool._guide_items.drop  # (still used for the guide lines, which clear() drops one by one)
        b.tool._guide_items.drop = lambda m: dropped.append(m) if isinstance(m, tuple) else real_drop(m)

        reset(b, axes=level)
        made.clear(); dropped.clear()
        made.clear(); dropped.clear()
        hover(b, 200, 200)  # away from every point
        assert b.tool.near_point is None and made == [] and b.log == []
        hover(b, 50 + 25, 400)  # just outside the blue circle (radius 24.5): not near
        assert b.tool.near_point is None and made == []
        hover(b, 50 + 24, 400)
        assert b.tool.near_point == AxisPoint.ORIGIN and made == [(50, 400)]
        hover(b, 200, 200)
        made.clear(); dropped.clear()
        made.clear(); dropped.clear()
        b.host.doc.axes = level
        for pos, expect in (((60, 390), AxisPoint.ORIGIN), ((50 + 25, 400), None), ((350, 400 - 24), AxisPoint.X), ((200, 200), None)):
            b.clicked[0] = pos  # a right click at this screen position (the viewport is the image here)
            assert b.tool.axis_point_near(pos) == expect, pos
        hover(b, 60, 390)  # near the origin, axes visible: the circle, no redraw
        assert b.tool.near_point == AxisPoint.ORIGIN and made == [(50, 400)] and b.log == []
        hover(b, 62, 388)
        assert len(made) == 1  # still near: nothing new
        hover(b, 340, 420)  # moves on to the X point
        assert b.tool.near_point == AxisPoint.X and made[-1] == (350, 400) and dropped == [("marker", 1)] and b.log == []
        hover(b, 200, 200)  # away: the circle goes
        assert b.tool.near_point is None and dropped[-1] == ("marker", 2)
        made.clear(); dropped.clear(); b.log.clear()  # hidden axes are shown while near, and hidden again
        made.clear(); dropped.clear(); b.log.clear()  # hidden axes are shown while near, and hidden again
        made.clear(); dropped.clear(); b.log.clear()  # hidden axes are shown while near, and hidden again
        hover(b, 60, 390, visible=False)
        assert b.log == [("redraw", False)] and b.tool.near_point == AxisPoint.ORIGIN
        hover(b, 340, 420, visible=False)  # from point to point: the axes stay shown, no extra redraw
        assert b.log == [("redraw", False)]
        hover(b, 200, 200, visible=False)
        assert b.log == [("redraw", False), ("redraw", False)] and b.tool.near_point is None
        hover(b, 60, 390)  # not without axes, not while picking
        b.host.doc.axes = None
        b.tool.update_near_point(ImagePoint(60, 390))
        assert b.tool.near_point is None
        hover(b, 60, 390)
        assert b.tool.near_point == AxisPoint.ORIGIN
        b.tool.select_new_axis_point(AxisPoint.X)  # starting to pick takes the circle away
        assert b.tool.near_point is None
        b.tool._active_tool = b.tool._axis_point_tool
        hover(b, 60, 390)  # and none is shown while picking
        assert b.tool.near_point is None
        b.tool.cancel(message=None)
        print("near point circle: ok")

        # the axis point near a right click
        b.host.doc.axes = level
        b.clicked[0] = (60.0, 395.0)
        assert b.tool.axis_point_near("pos") is AxisPoint.ORIGIN
        b.clicked[0] = (200.0, 200.0)
        assert b.tool.axis_point_near("pos") is None


test_defining_axes_by_clicking()
test_picking_origin_then_x_and_y()
test_no_defining_when_axes_exist()
test_editing_a_point()
test_hover_circle()
print("ALL OK")
