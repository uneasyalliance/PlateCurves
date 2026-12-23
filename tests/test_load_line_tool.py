#
#  test_load_line_tool.py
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

"""Tests of the DC load line commands: the tool itself (pcg/ui/tools/load_line_tool.py) with a fake host, and
drawing through the graph mode."""
import types

from qt_stubs import FakeImage

from helpers import (
        patched, AC_GRID_ADD, AC_GRID_MARK, DC_GRID_ADD, DC_GRID_MARK, LINE_REMOVED_DC, REMOVE_AC_LINE, REMOVE_DC_LINE, offered)
from pcg.ui.graph_labels import GraphLabels
import pcg.ui.tools.load_line_tool as llt
from pcg.core.aliases import DataPoint, ImagePoint, ViewportPoint
from pcg.ui.dialogs import OneOfAnswer
from pcg import strings as STR
from pcg.core.ac_load_line import AcLoadLine
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.display import LabeledElementVisibility
from pcg.core.document import Document
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.ui.tools.modes import mode_for
from pcg.core.mode_id import ModeId
from pcg.core.tangent_line import LoadLineKind

S = ModeId
cal = AC(origin_x_px=10, origin_y_px=70, angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


def make_host(mode_id=S.GRAPH, axes=cal, **doc_kw):
    h = types.SimpleNamespace(doc=Document(axes=axes, **doc_kw), status=[], scene=None, picking_calls=[], redraws=0)
    h.view = types.SimpleNamespace(
        set_picking=lambda on, small_cursor=False: h.picking_calls.append((on, small_cursor)),
        viewport_point=lambda point: ViewportPoint(*point), viewport_point_of_global=lambda pos: ViewportPoint(*pos),
        focus_view=lambda: None,
        scene_point_of_global=lambda pos: ImagePoint(*pos))  # the viewport is the image
    h.label_under = None  # the label the pointer is on
    h.graph_labels = GraphLabels(scene=None, host=h)
    h.graph_labels.label_at = lambda pt: h.label_under
    h.prompts = []  # what the instructions section shows over time ("" = nothing)
    h.show_status_message = h.status.append
    h.show_prompt = h.prompts.append
    h.clear_prompt = lambda: h.prompts.append("")
    h.update_menus = lambda: None
    h.redraw_overlays = lambda: setattr(h, "redraws", h.redraws + 1)
    h.image = None if mode_id == S.EMPTY else FakeImage(450, 450)
    h.save = lambda: None
    h._set_mode = lambda st: (h.mode.leave(), setattr(h, "mode", mode_for(st, h)))
    h._set_modified = lambda m: setattr(h.doc, "modified", m)

    def commit(message=None):
        h.doc.modified = True
        h.status.append(message)

    h.commit = commit
    h.mode = mode_for(mode_id, h)
    if hasattr(h.mode, "_axis_tool"):  # the axis tool is not under test here: nothing is near an axis point
        h.mode._axis_tool = types.SimpleNamespace(
            picking=False, near_point=None, update_near=lambda pt: None, set_near=lambda which: None,
            cancel=lambda message: None, handle_escape=lambda: False, axis_point_near=lambda pos: None,
            on_click=lambda pt: None)
    return h


def operating_host(line):
    """A graph mode host with a load line. On this graph (0-400 V, 0-100 mA, drawn from (10, 70) to (90, 5) on
    the image) the resistor line below is visible from (100 V, 100 mA) at image (30, 5) to (300 V, 0 mA) at (70, 70)."""
    return make_host(S.GRAPH, load_line=line)


def pointer(h, x, y):
    """The pointer at image (x, y) (the viewport is the image): the tooltip the mode answers."""
    return h.mode.hover(ImagePoint(x, y))


def texts(entries):
    return [e.text for e in entries if e is not None]


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  DC load line: commands
####################################################################################################
def test_drawing_and_clearing():
    # ---------------------------------------------------------------- the tool
    h = make_host()
    tool = llt.LoadLineTool(h)
    with patched(llt, ask_numbers=lambda **k: [300.0, 2.0]):
        tool.draw_resistor()
        assert h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0) and h.doc.modified
        assert h.status[-1] == STR.LOAD_LINE_RESISTOR_DRAWN.format(ra=STR.kilohms(2), b_plus=STR.volts(300))
        llt.ask_numbers = lambda **k: [5.0]
        tool.draw_constant_current()
        assert h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)  # one line: nothing changes
        tool.clear()
        tool.draw_constant_current()
        assert h.doc.load_line == LoadLine.constant_current(current_mA=5.0)
        assert h.status[-1] == STR.LOAD_LINE_CONSTANT_DRAWN.format(current=STR.milliamps(5))
        tool.clear()
        assert h.doc.load_line is None and h.status[-1] == LINE_REMOVED_DC
        # the popups refuse a line that would not show on the graph (here 0-400 V, 0-100 mA)
        asked = []
        llt.ask_numbers = lambda **k: asked.append(k) or None
        tool.draw_resistor()
        check = asked[-1]["check"]
        assert check([300.0, 2.0]) is None and "No part" in check([1000.0, 0.1])
        tool.draw_constant_current()
        check = asked[-1]["check"]
        assert check([50.0]) is None and check([0.0]) is not None and check([100.0]) is not None
        assert f"greater than {STR.milliamps(0)} and less than {STR.milliamps(100)}" in check([150.0])
        llt.ask_numbers = lambda **k: None  # cancelled: nothing is drawn
        tool.draw_constant_current()
        assert h.doc.load_line is None
        print("load line tool: ok")


def test_commands_through_the_mode():
    # ---------------------------------------------------------------- through the modes
    h = make_host(S.GRAPH)  # drawing needs only axes
    with patched(llt, ask_numbers=lambda **k: [300.0, 2.0]):
        h.mode._draw_resistor_load_line()
        assert h.mode.mode_id == S.GRAPH and h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
        llt.ask_numbers = lambda **k: [5.0]
        h.mode._clear_load_line()
        h.mode._draw_constant_current_load_line()
        assert h.doc.load_line == LoadLine.constant_current(current_mA=5.0)
        h.mode._clear_load_line()
        assert h.doc.load_line is None and h.status[-1] == LINE_REMOVED_DC
        n = len(h.status)
        h.mode._clear_load_line()  # nothing to clear
        assert len(h.status) == n

        h = make_host(S.GRAPH)  # cancelling the values draws nothing
        llt.ask_numbers = lambda **k: None
        h.mode._draw_constant_current_load_line()
        assert h.doc.load_line is None

        h = make_host(S.GRAPH, axes=None)  # drawing needs axes
        llt.ask_numbers = lambda **k: [1.0]
        h.mode._draw_constant_current_load_line()
        assert h.doc.load_line is None and h.mode.load_line_menu_entries() == []
        assert make_host(S.EMPTY, axes=None).mode.load_line_menu_entries() == []
        h = make_host(S.GRAPH)
        h.mode._clear_load_line()  # nothing to clear
        assert h.status == []
        print("load lines through the modes: ok")

        res = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
        res.operating_point_plate_V = 180.0
        h = operating_host(res)
        mode, tool = h.mode, h.mode._load_lines
        # while the point is picked the mode refuses to delete the line (RI#10: as the menu does); the tool itself, deleting
        # the line, ends picking and takes the point away
        mode._select_operating_point()
        mode._clear_load_line()
        assert tool.picking and h.doc.load_line is not None
        tool.clear()
        assert not tool.picking and h.doc.load_line is None and h.picking_calls[-1] == (False, False)
        mode._select_operating_point()  # no line: nothing to pick on
        assert not tool.picking
        h = operating_host(res)
        h.mode._select_operating_point()
        llt.ask_numbers = lambda **k: [5.0]
        h.mode._draw_constant_current_load_line()  # (refused: choosing the operating point is under way)
        assert h.mode._load_lines.picking and h.doc.load_line == res
        h.mode._load_lines.reset()
        h.mode._draw_constant_current_load_line()  # (refused: one load line, remove it first)
        assert h.doc.load_line == res
        h = operating_host(LoadLine.constant_current(current_mA=500.0))  # none of it in the plot
        h.mode._select_operating_point()
        assert not h.mode._load_lines.picking
        h = operating_host(res)
        h.mode._select_operating_point()
        h.mode.reset()  # leaving the mode or clearing the scene while picking
        assert not h.mode._load_lines.picking and h.picking_calls[-1] == (False, False)
        print("operating point: ok")


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  Operating point: right-click menus and locking
####################################################################################################
def test_operating_point_menus_and_locking():
    # ---------------------------------------------------------------- the operating point

    res = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    h = operating_host(res)
    mode, tool = h.mode, h.mode._load_lines
    mode._select_operating_point()  # the cross-hair pointer, a prompt, and the next click is a pick
    assert tool.picking and h.picking_calls == [(True, True)] and h.prompts[-1] == STR.OPERATING_PICK_PROMPT
    assert pointer(h, 50, 40) is None and h.redraws == 1  # no tooltip while picking; the preview dot moves
    preview = mode.operating_preview()
    assert preview is not None and res.spans(preview) and 0 <= res.current_at(preview) <= 100 and 100 <= preview <= 300
    pointer(h, 50, 40)  # the same spot: no redraw
    assert h.redraws == 1
    pointer(h, 200, 200)  # beyond the end of the line: the nearest end
    assert mode.operating_preview() == 300.0
    pointer(h, 0, 0)
    assert mode.operating_preview() == 100.0
    mode.pointer_exited_viewport()  # the preview goes with the pointer
    assert mode.operating_preview() is None
    assert mode.context_menu_entries((50, 40)) == []  # no right-click menu while picking
    mode.handle_escape()  # Esc cancels: nothing changes
    assert not tool.picking and h.picking_calls[-1] == (False, False) and h.doc.load_line.operating_point_plate_V is None
    assert h.status[-1] == STR.OPERATING_MSG_NOT_CHANGED and mode.handle_escape() is False and not h.doc.modified
    assert h.prompts[-1] == ""  # the prompt goes when picking ends

    mode._select_operating_point()
    pointer(h, 50, 40)
    mode.on_click(ImagePoint(50, 40))  # a click sets it, ends picking, and marks the document modified
    point = h.doc.load_line.operating_point_plate_V
    assert point == preview and not tool.picking and h.picking_calls[-1] == (False, False) and h.doc.modified
    assert mode.operating_preview() is None and h.status[-1].startswith("Operating point set: ")
    assert h.prompts[-1] == ""
    mode.on_click(ImagePoint(60, 60))  # not picking: a click does nothing
    assert h.doc.load_line.operating_point_plate_V == point

    # the readout while the pointer is on the dot; the dot is on the line, so the line is highlighted too
    dot = h.view.viewport_point(cal.to_image(DataPoint(x=point, y=res.current_at(point))))
    readout = "Operating point:\n" + res.text(point)
    assert pointer(h, dot[0] + 2, dot[1]) == readout
    assert pointer(h, dot[0] + 20, dot[1] + 20) != readout
    assert "Grid:" not in readout  # no grid tangents: the grid voltage is not known

    # with two grid tangents around the point, the third line gives the interpolated grid voltage
    h.doc.load_line.tangents.points = [GridTangent(grid_V=-2.0, plate_V=point - 50, slope_mA_per_V=0.1),
                                     GridTangent(grid_V=-6.0, plate_V=point + 50, slope_mA_per_V=0.1)]
    assert pointer(h, dot[0] + 2, dot[1]) == readout + "\nGrid: " + STR.volts(-4.0)
    h.doc.load_line.tangents.points.clear()

    ends = ((30, 5), (70, 70))
    far_end = max(ends, key=lambda e: abs(e[0] - dot[0]) + abs(e[1] - dot[1]))

    # with an AC load line the point is locked: no drag, a right-click menu that says so; the tooltip still works
    h.doc.load_line.ac_load_line = AcLoadLine(rl_kohm=20.0)
    assert mode.can_drag_operating((dot[0] + 2, dot[1])) is False
    assert pointer(h, dot[0] + 2, dot[1]) == readout
    locked = [e.text for e in mode.context_menu_entries((dot[0] + 2, dot[1])) if e is not None]  # the combined menu
    assert STR.MENU_OPERATING_SET not in locked and STR.MENU_OPERATING_LOCKED not in locked, locked
    assert STR.MENU_OPERATING_EDIT not in locked and STR.MENU_OPERATING_REMOVE not in locked, locked
    assert REMOVE_DC_LINE not in locked and REMOVE_AC_LINE in locked, locked  # (nothing grayed out is offered)
    assert locked == [DC_GRID_MARK, DC_GRID_ADD, AC_GRID_MARK, AC_GRID_ADD, REMOVE_AC_LINE, STR.VISIBILITY_MENU], locked
    # with the dot hidden the point still has its menu while both lines are shown
    h.doc.load_line.operating_point_visible = False
    at_dot = (dot[0] + 2, dot[1])
    assert mode._load_lines.on_operating_point(at_dot)
    assert STR.VISIBILITY_MENU in [e.text for e in mode.context_menu_entries(at_dot) if e] and REMOVE_AC_LINE in [
        e.text for e in mode.context_menu_entries(at_dot) if e]
    h.doc.load_line.line_visible = False  # a hidden line: nothing to point at
    assert not mode._load_lines.on_operating_point(at_dot)
    h.doc.load_line.line_visible = True
    h.doc.load_line.ac_load_line = AcLoadLine(rl_kohm=20.0, visibility=LabeledElementVisibility.HIDDEN)
    assert not mode._load_lines.on_operating_point(at_dot)
    h.doc.load_line.ac_load_line = AcLoadLine(rl_kohm=20.0)
    h.doc.load_line.operating_point_visible = True

    # where the two lines are on top of each other (here along the whole line) the pointer is on both: one combined menu,
    # and both are highlighted
    assert mode._load_lines.lines_at(ViewportPoint(*far_end)) == (LoadLineKind.DC, LoadLineKind.AC)
    assert texts(mode.context_menu_entries(far_end)) == locked
    mode.hover(ImagePoint(*far_end))
    assert mode.load_line_highlighted() is True and mode.ac_line_highlighted() is True
    mode.pointer_exited_viewport()
    assert mode.load_line_highlighted() is False and mode.ac_line_highlighted() is False
    # which lines the pointer is on, from how far it is from each (NEAR_LINE_PIXELS = 5, SAME_PLACE_PIXELS = 2)
    tool_class = llt.LoadLineTool
    real_distance = tool_class._distance_to
    for dc, ac, expected in (
            (None, None, ()), (4.0, None, (LoadLineKind.DC,)), (None, 4.0, (LoadLineKind.AC,)), (6.0, 4.0, (LoadLineKind.AC,)),
            (4.0, 6.0, (LoadLineKind.DC,)), (6.0, 7.0, ()), (1.0, 4.0, (LoadLineKind.DC,)), (4.0, 1.0, (LoadLineKind.AC,)),
            (3.0, 4.0, (LoadLineKind.DC, LoadLineKind.AC)), (2.0, 4.0, (LoadLineKind.DC,)),
            (0.0, 0.0, (LoadLineKind.DC, LoadLineKind.AC))):
        tool_class._distance_to = lambda self, kind, here: dc if kind is LoadLineKind.DC else ac
        assert mode._load_lines.lines_at(ViewportPoint(0, 0)) == expected, (dc, ac, expected)
    tool_class._distance_to = real_distance
    # the right-click menu and the highlight follow it: on the AC line alone its own menu, on the DC line alone its own
    tool_class._distance_to = lambda self, kind, here: 4.0 if kind is LoadLineKind.DC else 0.5
    assert texts(mode.context_menu_entries(far_end)) == [AC_GRID_MARK, AC_GRID_ADD, REMOVE_AC_LINE, STR.VISIBILITY_MENU]
    mode.hover(ImagePoint(*far_end))
    assert mode.load_line_highlighted() is False and mode.ac_line_highlighted() is True
    tool_class._distance_to = lambda self, kind, here: 0.5 if kind is LoadLineKind.DC else 4.0
    dc_only = texts(mode.context_menu_entries(far_end))
    assert STR.MENU_OPERATING_LOCKED in dc_only and REMOVE_AC_LINE not in dc_only, dc_only
    mode.hover(ImagePoint(*far_end))
    assert mode.load_line_highlighted() is True and mode.ac_line_highlighted() is False
    # the DC line can't be deleted while the AC load line is there: the menu item is off, the right-click one is
    # disabled (the AC load line's removal is in its own right-click menu and the Load Line menu, not here)
    assert not offered(mode, REMOVE_DC_LINE) and offered(mode, REMOVE_AC_LINE)
    on_line = {e.text: e for e in mode.context_menu_entries(far_end) if e is not None}
    assert not on_line[REMOVE_DC_LINE].enabled and REMOVE_AC_LINE not in on_line, on_line.keys()
    tool_class._distance_to = real_distance
    mode.pointer_exited_viewport()
    mode._clear_load_line()
    assert h.doc.load_line is not None, "not deleted"
    h.doc.load_line.ac_load_line = None
    assert offered(mode, REMOVE_DC_LINE) and mode.can_drag_operating((dot[0] + 2, dot[1])) is True
    assert REMOVE_AC_LINE not in [e.text for e in mode.context_menu_entries(far_end) if e is not None]

    # right-click on the line: set the point there (replacing the old one); remove it only on the dot; deleting the line
    # takes it along
    away = [e.text for e in mode.context_menu_entries(far_end) if e]
    # (not on the dot)
    assert away == [
        STR.MENU_OPERATING_SET, DC_GRID_MARK, DC_GRID_ADD,
        REMOVE_DC_LINE, STR.VISIBILITY_MENU], away
    entries = mode.context_menu_entries((dot[0] + 2, dot[1]))
    # (on the dot: both lines' commands in one menu; "Edit operating point..." needs 2 grid tangents, so it is left out)
    assert [e.text for e in entries if e] == [
        STR.MENU_OPERATING_SET, STR.MENU_OPERATING_REMOVE, DC_GRID_MARK, DC_GRID_ADD, REMOVE_DC_LINE,
        STR.MENU_AC_LOAD_LINE, STR.VISIBILITY_MENU]
    assert [e is None for e in entries].count(True) == 3, "in four groups"
    mode.context_menu_entries(far_end)[0].slot()
    assert h.doc.load_line.operating_point_plate_V is not None and h.doc.load_line.operating_point_plate_V != point
    next(e for e in entries if e and e.text == STR.MENU_OPERATING_REMOVE).slot()
    assert h.doc.load_line.operating_point_plate_V is None and h.status[-1] == STR.OPERATING_MSG_REMOVED
    n = len(h.status)
    mode._remove_operating_point()  # none to remove
    assert len(h.status) == n


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  Operating point: choosing and setting it
####################################################################################################
def test_operating_point_by_parameters():
    # by parameters: needs 2 grid tangents; one of Rk, Ib, Ec
    h = operating_host(LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
    mode = h.mode
    asked = []
    with patched(llt, ask_one_of=lambda **k: asked.append(k) or OneOfAnswer(box=1, value=40.0)):
        mode._set_operating_point_by_parameters()  # no grid tangents: nothing is asked
        assert not asked and h.doc.load_line.operating_point_plate_V is None
        h.doc.load_line.tangents.points = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1)]
        mode._set_operating_point_by_parameters()  # one tangent is not enough
        assert not asked
        h.doc.load_line.tangents.points.append(GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1))
        assert offered(h.mode, STR.MENU_OPERATING_BY_PARAMETERS)
        mode._set_operating_point_by_parameters()
        fields, outside = asked[0]["fields"], asked[0]["check"]
        assert [f[2] for f in fields] == [True, True, True] and "-2" in fields[2][1] and "-6" in fields[2][1], fields
        assert outside(2, -4.0) is None and outside(2, -7.0) is not None and outside(1, 150.0) is not None
        assert h.doc.load_line.operating_point_plate_V == 220.0  # (Ib 40 mA is at 220 V)
        llt.ask_one_of = lambda **k: OneOfAnswer(box=2, value=-4.0)  # Ec -4 V: halfway between the tangents
        mode._set_operating_point_by_parameters()
        assert h.doc.load_line.operating_point_plate_V == 180.0 and h.status[-1].startswith("Operating point set")
        llt.ask_one_of = lambda **k: asked.append(k)  # cancelled (None)
        mode._set_operating_point_by_parameters()
        assert h.doc.load_line.operating_point_plate_V == 180.0
        fields, follow = asked[-1]["fields"], asked[-1]["others"]
        assert [f[3] for f in fields] == ["0.0667", "60", "-4"], fields  # the present values: Rk, Ib, Ec
        assert follow(2, -3.0) == ["0.0375", "80", "-3"]  # Ec -3 V is at 140 V: Ib 80 mA, Rk 3 V / 80 mA
        assert follow(1, 70.0) == ["0.05", "70", "-3.5"], follow(1, 70.0)
        assert follow(2, -9.0) == ["0.0667", "60", "-4"]  # a value out of range: the starting texts
        h.doc.load_line.tangents.points.clear()
        h2 = operating_host(LoadLine.constant_current(current_mA=5.0))
        h2.doc.load_line.tangents.points = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1),
                                          GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1)]
        asked.clear()
        llt.ask_one_of = lambda **k: asked.append(k) or None
        h2.mode._set_operating_point_by_parameters()  # a constant current line has one current: that box is unusable
        assert [f[2] for f in asked[0]["fields"]] == [True, False, True]
        llt.ask_one_of = lambda **k: None

        # a constant current line: the point slides along it in volts
        h2.mode._select_operating_point()
        pointer(h2, 40, 30)
        h2.mode.on_click(ImagePoint(40, 30))
        assert h2.doc.load_line.current_at(5.0) == 5.0 and 0 <= h2.doc.load_line.operating_point_plate_V <= 400


def test_notice_when_outside_the_tangents():
    # placing the operating point where it is not between two grid voltage tangents: a notice (the point is placed)
    notices = []
    with patched(llt, show_notice=lambda **k: notices.append(k)):
        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
        h = operating_host(line)
        h.mode._load_lines._set_operating_point(150.0)
        assert notices == [] and line.operating_point_plate_V == 150.0  # no tangents: nothing to be between
        line.tangents.points = [GridTangent(grid_V=-1.0, plate_V=120.0, slope_mA_per_V=0.2),
                              GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.2)]
        h.mode._load_lines._set_operating_point(160.0)
        assert notices == [] and line.operating_point_plate_V == 160.0  # between
        h.mode._load_lines._set_operating_point(250.0)
        assert line.operating_point_plate_V == 250.0  # (placed all the same)
        assert notices == [{"parent": h, "title": STR.GRID_POPUP_TITLE, "message": STR.GRID_OPERATING_BETWEEN}]
        print("operating point between tangents: ok")

        # the grid voltage of the operating point has to be negative: grid tangents running up to 0 V make the plate voltages
        # up to the 0 V place refused (a notice for a click, the dot stops there when dragged)
        notices.clear()
        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
        line.tangents.points = [GridTangent(grid_V=0.0, plate_V=120.0, slope_mA_per_V=0.2),
                              GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.2)]
        h = operating_host(line)
        tool = h.mode._load_lines
        tool._snapped = lambda here: float(here[0])  # (the pointer's x is the plate voltage)
        tool.set_operating_here(ViewportPoint(100.0, 0.0))
        assert line.operating_point_plate_V is None and notices[-1]["message"] == STR.OPERATING_GRID_NEGATIVE
        tool.set_operating_here(ViewportPoint(150.0, 0.0))
        assert line.operating_point_plate_V == 150.0
        h.mode._select_operating_point()
        tool.on_pick_click((110.0, 0.0))  # refused: still choosing
        assert tool.picking and line.operating_point_plate_V == 150.0 and len(notices) == 2
        tool.on_pick_click((180.0, 0.0))
        assert not tool.picking and line.operating_point_plate_V == 180.0

        assert h.mode.can_drag_operating(h.view.viewport_point(h.doc.axes.to_image(DataPoint(x=180.0, y=60.0))))
        tool.drag_to((100.0, 0.0))  # dragged past the 0 V place: stops just past it
        assert abs(h.mode.operating_preview() - 120.1) < 1e-9, h.mode.operating_preview()
        tool.drag_to((160.0, 0.0))
        assert h.mode.operating_preview() == 160.0 and line.operating_point_plate_V == 180.0  # (not set until released)
        tool.finish_drag()
        assert line.operating_point_plate_V == 160.0 and h.mode.operating_preview() is None
        tool.drag_to((190.0, 0.0))
        tool.cancel_drag()
        assert line.operating_point_plate_V == 160.0 and h.mode.operating_preview() is None
        line.operating_point_plate_V = 170.0
        tool.drag_to((170.0, 0.0))
        n = len(h.status)
        tool.finish_drag()  # not moved: nothing is committed
        assert len(h.status) == n and line.operating_point_plate_V == 170.0
        print("operating point: grid voltage below zero, dragging: ok")


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  Operating point: cathode resistor line
####################################################################################################
def test_cathode_resistor():
    # ---------------------------------------------------------------- a cathode resistor
    # the geometry: the line runs from (0 V, B+/(Ra + Rk)) to (B+, 0 mA)
    rk_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=0.5)
    assert rk_line.has_cathode_resistor() and rk_line._dc_kohm() == 2.5
    assert rk_line.data_ends(cal) == ((0.0, 120.0), (300.0, 0.0)), rk_line.data_ends(cal)
    assert rk_line.current_at(100.0) == 80.0 and rk_line.volts_at_ma(80.0) == 100.0
    assert not LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0).has_cathode_resistor()
    assert LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0).current_at(100.0) == 100.0, "no Rk: as before"


def test_cathode_resistor_dialog():
    # the dialog's third value (Rk; 0 for an empty box) and the message
    h = make_host()
    tool = llt.LoadLineTool(h)
    asked = []
    with patched(llt, ask_numbers=lambda **k: asked.append(k) or [300.0, 2.0, 0.1]):
        tool.draw_resistor_cathode()
        assert h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=0.1)
        assert h.status[-1] == STR.LOAD_LINE_RESISTOR_RK_DRAWN.format(
                ra=STR.kilohms(2), rk=STR.kilohms(0.1), b_plus=STR.volts(300))
        fields = asked[-1]["fields"]
        assert len(fields) == 3 and not any(f.optional for f in fields), "Rk is required here"
        assert [f.label for f in fields] == [STR.LOAD_LINE_RESISTOR_B_PLUS.format(unit=STR.UNIT_VOLT),
                                             STR.LOAD_LINE_RESISTOR_RA.format(unit=STR.UNIT_KILOHM),
                                             STR.LOAD_LINE_RESISTOR_RK.format(unit=STR.UNIT_KILOHM)], "B+ is the first box"
        assert asked[-1]["title"] == STR.LOAD_LINE_RK_TITLE and asked[-1]["note"] == STR.LOAD_LINE_RK_NOTE
        asked.clear()
        llt.ask_numbers = lambda **k: asked.append(k) or [300.0, 2.0]
        tool.clear()
        tool.draw_resistor()  # the plain resistor line asks for Ra and B+ only, and never has Rk
        assert len(asked[-1]["fields"]) == 2 and asked[-1].get("note") is None
        assert asked[-1]["fields"][0].label == STR.LOAD_LINE_RESISTOR_B_PLUS.format(unit=STR.UNIT_VOLT), "B+ first"
        assert asked[-1]["title"] == STR.LOAD_LINE_RESISTOR_TITLE
        assert h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0) and not h.doc.load_line.has_cathode_resistor()
        llt.ask_numbers = lambda **k: asked.append(k) or [5.0]
        tool.clear()
        tool.draw_constant_current()  # (a constant current line asks for no Rk)
        assert len(asked[-1]["fields"]) == 1 and asked[-1].get("note") is None

        # the operating point of a line with Rk is calculated, not chosen: no chosen-point commands
        line = h.doc.load_line
        tangents = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1),
                    GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1)]
        llt.ask_numbers = lambda **k: [300.0, 2.0, 0.1]
        h = make_host()
        tool = llt.LoadLineTool(h)
        tool.draw_resistor_cathode()
        line = h.doc.load_line
        assert line.operating_V() is None, "no tangents: no point yet"
        line.tangents.points = list(tangents)
        bias = line.operating_V()
        # -Ec = Rk * Ib with Ec = -2 - 0.025 (Eb - 100) and Ib = (300 - Eb) / (Ra + Rk)
        expected = (0.1 / 2.1 * 300 + 0.5) / (0.025 + 0.1 / 2.1)
        assert bias is not None and abs(bias - expected) < 1e-6, bias
        grid = -2.0 + (bias - 100.0) * (-4.0 / 160.0)
        assert abs(-grid - line.rk_kohm * line.current_at(bias)) < 1e-9
        assert not offered(h.mode, STR.MENU_OPERATING_SELECT) and not offered(h.mode, STR.MENU_OPERATING_BY_PARAMETERS) and not offered(h.mode, STR.MENU_OPERATING_REMOVE)
        h.mode._select_operating_point()
        assert not h.mode._load_lines.picking, "nothing to pick"
        asked.clear()
        with patched(llt, ask_one_of=lambda **k: asked.append(k)):
            h.mode._set_operating_point_by_parameters()
            assert not asked, "no popup"
            tool._set_operating_point(150.0)
            assert line.operating_point_plate_V is None and line.operating_V() == bias, "a chosen point is refused"
            assert h.mode.can_drag_operating((0.0, 0.0)) is False
            assert STR.MENU_OPERATING_SET not in [e.text for e in h.mode.context_menu_entries(h.view.viewport_point(
                    cal.to_image(DataPoint(x=200.0, y=line.current_at(200.0))))) if e]
            assert h.mode.operating_preview() is None
            line.tangents.points[0] = GridTangent(grid_V=-3.0, plate_V=100.0, slope_mA_per_V=0.1)
            assert line.operating_V() != bias, "the point follows the tangents"

            # the same line without Rk keeps the chosen point
            plain = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
            plain.operating_point_plate_V = 150.0
            assert plain.operating_V() == 150.0

            # one load line: drawing while there is one asks nothing and changes nothing
            h = make_host(load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
            tool = llt.LoadLineTool(h)
            asked.clear()
            llt.ask_numbers = lambda **k: asked.append(k) or [200.0, 1.0]
            tool.draw_resistor()
            assert asked == [] and h.doc.load_line.ra_kohm == 2.0, "refused"
            tool.clear()
            tool.draw_resistor()
            assert h.doc.load_line.ra_kohm == 1.0, "removed, then drawn again"
            print("cathode resistor: ok")


test_drawing_and_clearing()
test_commands_through_the_mode()
test_operating_point_menus_and_locking()
test_operating_point_by_parameters()
test_notice_when_outside_the_tangents()
test_cathode_resistor()
test_cathode_resistor_dialog()
print("ALL OK")
