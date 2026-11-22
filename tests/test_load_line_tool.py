"""Tests of the DC load line commands: the tool itself (pcg/ui/tools/load_line_tool.py) with a fake host, and
drawing through the graph mode."""
import types

from qt_stubs import FakeImage, PF

import pcg.ui.tools.load_line_tool as llt
from pcg.ui.dialogs import OneOfAnswer
from pcg import strings as STR
from pcg.core.ac_load import AcLoad
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.core.load_line_model import GridTangent, LoadLine
from pcg.ui.tools.modes import mode_for
from pcg.core.mode_id import ModeId

S = ModeId
cal = AC(origin_x_px=10, origin_y_px=70, angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


def make_host(mode_id=S.GRAPH, axes=cal, **doc_kw):
    h = types.SimpleNamespace(doc=Document(axes=axes, **doc_kw), status=[], scene=None, picking_calls=[], redraws=0)
    h.view = types.SimpleNamespace(
        set_picking=lambda on, small_cursor=False: h.picking_calls.append((on, small_cursor)),
        viewport_point=lambda x, y: (x, y), viewport_point_of_global=lambda pos: pos,
        focus_view=lambda: None,
        scene_point_of_global=lambda pos: pos)  # the screen is the image
    h.label_under = None  # the label the pointer is on
    h.overlay = types.SimpleNamespace(label_at=lambda pt: h.label_under)
    h.prompts = []  # what the instructions section shows over time ("" = nothing)
    h.show_status_message = h.status.append
    h.show_prompt = h.prompts.append
    h.clear_prompt = lambda: h.prompts.append("")
    h.update_menus = lambda: None
    h.redraw_overlays = lambda: setattr(h, "redraws", h.redraws + 1)
    h.image = None if mode_id == S.EMPTY else FakeImage(450, 450)
    h.save = lambda: None
    h.set_mode = lambda st: (h.mode.leave(), setattr(h, "mode", mode_for(st, h)))
    h.set_modified = lambda m: setattr(h.doc, "modified", m)

    def commit(message=None):
        h.doc.modified = True
        h.status.append(message)

    h.commit = commit
    h.mode = mode_for(mode_id, h)
    if hasattr(h.mode, "axis_tool"):  # the axis tool is not under test here: nothing is near an axis point
        h.mode.axis_tool = types.SimpleNamespace(
            picking=False, near_point=None, update_near=lambda pt: None, set_near=lambda which: None,
            cancel=lambda message: None, handle_escape=lambda: False, axis_point_near=lambda pos: None,
            on_click=lambda pt: None)
    return h


# ---------------------------------------------------------------- the tool
h = make_host()
tool = llt.LoadLineTool(h)
llt.ask_numbers = lambda **k: [300.0, 2.0]
tool.draw_resistor()
assert h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0) and h.doc.modified
assert h.status[-1] == STR.LOAD_LINE_RESISTOR_DRAWN.format(ra=STR.kilohms(2), b_plus=STR.volts(300))
llt.ask_numbers = lambda **k: [5.0]
tool.draw_constant_current()
assert h.doc.load_line == LoadLine.constant_current(current_mA=5.0)
assert h.status[-1] == STR.LOAD_LINE_CONSTANT_DRAWN.format(current=STR.milliamps(5))
tool.clear()
assert h.doc.load_line is None and h.status[-1] == STR.LOAD_LINE_MSG_DELETED
# the popups refuse a line that would not show on the graph (here 0-400 V, 0-100 mA)
asked = []
llt.ask_numbers = lambda **k: asked.append(k) or None
tool.draw_resistor()
check = asked[-1]["check"]
assert check([300.0, 2.0]) is None and "No part" in check([1000.0, 0.1])
tool.draw_constant_current()
check = asked[-1]["check"]
assert check([50.0]) is None and check([0.0]) is not None and check([100.0]) is not None
assert f"above {STR.milliamps(0)} and below {STR.milliamps(100)}" in check([150.0])
llt.ask_numbers = lambda **k: None  # cancelled: nothing is drawn
tool.draw_constant_current()
assert h.doc.load_line is None
print("load line tool: ok")

# ---------------------------------------------------------------- through the modes
h = make_host(S.GRAPH)  # drawing needs only axes
llt.ask_numbers = lambda **k: [300.0, 2.0]
h.mode.draw_resistor_load_line()
assert h.mode.mode_id == S.GRAPH and h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
llt.ask_numbers = lambda **k: [5.0]
h.mode.draw_constant_current_load_line()
assert h.doc.load_line == LoadLine.constant_current(current_mA=5.0)
h.mode.clear_load_line()
assert h.doc.load_line is None and h.status[-1] == STR.LOAD_LINE_MSG_DELETED
n = len(h.status)
h.mode.clear_load_line()  # nothing to clear
assert len(h.status) == n

h = make_host(S.GRAPH)  # cancelling the values draws nothing
llt.ask_numbers = lambda **k: None
h.mode.draw_constant_current_load_line()
assert h.doc.load_line is None

for h in (make_host(S.GRAPH, axes=None), make_host(S.EMPTY, axes=None)):  # drawing needs axes
    llt.ask_numbers = lambda **k: [1.0]
    h.mode.draw_constant_current_load_line()
    assert h.doc.load_line is None
h = make_host(S.GRAPH)
h.mode.clear_load_line()  # nothing to clear
assert h.status == []
print("load lines through the modes: ok")


# ---------------------------------------------------------------- the operating point
def operating_host(line):
    """A graph mode host with a load line. On this graph (0-400 V, 0-100 mA, drawn from (10, 70) to (90, 5) on
    the image) the resistor line below is visible from (100 V, 100 mA) at image (30, 5) to (300 V, 0 mA) at (70, 70)."""
    return make_host(S.GRAPH, load_line=line)


def pointer(h, x, y):
    """The pointer at image (x, y) (the screen is the image): the tooltip the mode answers."""
    return h.mode.hover(PF(x, y))


res = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
h = operating_host(res)
mode, tool = h.mode, h.mode.load_lines
mode.select_operating_point()  # the cross-hair pointer, a prompt, and the next click is a pick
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
mode.pointer_left_viewport()  # the preview goes with the pointer
assert mode.operating_preview() is None
assert mode.context_menu_entries((50, 40)) == []  # no right-click menu while picking
mode.handle_escape()  # Esc cancels: nothing changes
assert not tool.picking and h.picking_calls[-1] == (False, False) and h.doc.load_line.operating_point_plate_V is None
assert h.status[-1] == STR.OPERATING_MSG_NOT_CHANGED and mode.handle_escape() is False and not h.doc.modified
assert h.prompts[-1] == ""  # the prompt goes when picking ends

mode.select_operating_point()
pointer(h, 50, 40)
mode.on_click(PF(50, 40))  # a click sets it, ends picking, and marks the document modified
point = h.doc.load_line.operating_point_plate_V
assert point == preview and not tool.picking and h.picking_calls[-1] == (False, False) and h.doc.modified
assert mode.operating_preview() is None and h.status[-1].startswith("Operating point set: ")
assert h.prompts[-1] == ""
mode.on_click(PF(60, 60))  # not picking: a click does nothing
assert h.doc.load_line.operating_point_plate_V == point

# the readout while the pointer is on the dot; the dot is on the line, so the line is highlighted too
dot = h.view.viewport_point(*cal.to_image(volts=point, ma=res.current_at(point)))
readout = "Operating point:\n" + res.text(point)
assert pointer(h, dot[0] + 2, dot[1]) == readout
assert pointer(h, dot[0] + 20, dot[1] + 20) != readout
assert "Grid:" not in readout  # no grid tangents: the grid voltage is not known

# with two grid tangents around the point, the third line gives the interpolated grid voltage
h.doc.load_line.grid_tangents = [GridTangent(grid_V=-2.0, plate_V=point - 50, slope_mA_per_V=0.1),
                                 GridTangent(grid_V=-6.0, plate_V=point + 50, slope_mA_per_V=0.1)]
assert pointer(h, dot[0] + 2, dot[1]) == readout + "\nGrid: " + STR.volts(-4.0)
h.doc.load_line.grid_tangents.clear()

ends = ((30, 5), (70, 70))
far_end = max(ends, key=lambda e: abs(e[0] - dot[0]) + abs(e[1] - dot[1]))

# with an AC load line the point is locked: no drag, a right-click menu that says so; the tooltip still works
h.doc.load_line.ac_load = AcLoad(rl_kohm=20.0)
assert mode.can_drag_operating((dot[0] + 2, dot[1])) is False
assert pointer(h, dot[0] + 2, dot[1]) == readout
locked = [e.text for e in mode.context_menu_entries((dot[0] + 2, dot[1])) if e is not None]
assert STR.MENU_OPERATING_LOCKED in locked and STR.MENU_OPERATING_SET not in locked, locked
assert STR.MENU_OPERATING_EDIT not in locked and STR.MENU_OPERATING_REMOVE not in locked, locked
locked_entries = mode.context_menu_entries((dot[0] + 2, dot[1]))
assert [e.enabled for e in locked_entries if e and e.text == STR.MENU_OPERATING_LOCKED] == [False]
# the DC line can't be deleted while the AC load line is there: the menu item is off, the right-click one is
# disabled (the AC load line's removal is in its own right-click menu and the Load Line menu, not here)
assert not mode.menu_state().clear_load_line and mode.menu_state().remove_ac_load
on_line = {e.text: e for e in mode.context_menu_entries(far_end) if e is not None}
assert not on_line[STR.MENU_DELETE_LOAD_LINE].enabled and STR.MENU_AC_LOAD_REMOVE not in on_line, on_line.keys()
mode.clear_load_line()
assert h.doc.load_line is not None, "not deleted"
h.doc.load_line.ac_load = None
assert mode.menu_state().clear_load_line and mode.can_drag_operating((dot[0] + 2, dot[1])) is True
assert STR.MENU_AC_LOAD_REMOVE not in [e.text for e in mode.context_menu_entries(far_end) if e is not None]

# right-click on the line: set the point there (replacing the old one); remove it only on the dot; deleting the line
# takes it along
away = [e.text for e in mode.context_menu_entries(far_end)]
# (not on the dot)
assert away == [
    STR.MENU_OPERATING_SET, STR.MENU_GRID_MARK, STR.MENU_GRID_ADD, STR.MENU_LOAD_LINE_LABEL,
    STR.MENU_DELETE_LOAD_LINE], away
entries = mode.context_menu_entries((dot[0] + 2, dot[1]))
assert [e.text for e in entries] == [
    STR.MENU_OPERATING_SET, STR.MENU_OPERATING_EDIT, STR.MENU_OPERATING_REMOVE, STR.MENU_GRID_MARK,
    STR.MENU_GRID_ADD,
    STR.MENU_LOAD_LINE_LABEL, STR.MENU_DELETE_LOAD_LINE]
mode.context_menu_entries(far_end)[0].slot()
assert h.doc.load_line.operating_point_plate_V is not None and h.doc.load_line.operating_point_plate_V != point
entries[2].slot()
assert h.doc.load_line.operating_point_plate_V is None and h.status[-1] == STR.OPERATING_MSG_REMOVED
n = len(h.status)
mode.remove_operating_point()  # none to remove
assert len(h.status) == n

# by parameters: needs 2 grid tangents; one of Rk, Ib, Ec
asked = []
llt.ask_one_of = lambda **k: asked.append(k) or OneOfAnswer(box=1, value=40.0)
mode.set_operating_point_by_parameters()  # no grid tangents: nothing is asked
assert not asked and h.doc.load_line.operating_point_plate_V is None
h.doc.load_line.grid_tangents = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1)]
mode.set_operating_point_by_parameters()  # one tangent is not enough
assert not asked
h.doc.load_line.grid_tangents.append(GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1))
assert h.mode.menu_state().set_operating_by_parameters
mode.set_operating_point_by_parameters()
fields, outside = asked[0]["fields"], asked[0]["check"]
assert [f[2] for f in fields] == [True, True, True] and "-2" in fields[2][1] and "-6" in fields[2][1], fields
assert outside(2, -4.0) is None and outside(2, -7.0) is not None and outside(1, 150.0) is not None
assert h.doc.load_line.operating_point_plate_V == 220.0  # (Ib 40 mA is at 220 V)
llt.ask_one_of = lambda **k: OneOfAnswer(box=2, value=-4.0)  # Ec -4 V: halfway between the tangents
mode.set_operating_point_by_parameters()
assert h.doc.load_line.operating_point_plate_V == 180.0 and h.status[-1].startswith("Operating point set")
llt.ask_one_of = lambda **k: asked.append(k)  # cancelled (None)
mode.set_operating_point_by_parameters()
assert h.doc.load_line.operating_point_plate_V == 180.0
fields, follow = asked[-1]["fields"], asked[-1]["others"]
assert [f[3] for f in fields] == ["0.0667", "60", "-4"], fields  # the present values: Rk, Ib, Ec
assert follow(2, -3.0) == ["0.0375", "80", "-3"]  # Ec -3 V is at 140 V: Ib 80 mA, Rk 3 V / 80 mA
assert follow(1, 70.0) == ["0.05", "70", "-3.5"], follow(1, 70.0)
assert follow(2, -9.0) == ["0.0667", "60", "-4"]  # a value out of range: the starting texts
h.doc.load_line.grid_tangents.clear()
h2 = operating_host(LoadLine.constant_current(current_mA=5.0))
h2.doc.load_line.grid_tangents = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1),
                                  GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1)]
asked.clear()
llt.ask_one_of = lambda **k: asked.append(k) or None
h2.mode.set_operating_point_by_parameters()  # a constant current line has one current: that box is unusable
assert [f[2] for f in asked[0]["fields"]] == [True, False, True]
llt.ask_one_of = lambda **k: None

# a constant current line: the point slides along it in volts
h2.mode.select_operating_point()
pointer(h2, 40, 30)
h2.mode.on_click(PF(40, 30))
assert h2.doc.load_line.current_at(5.0) == 5.0 and 0 <= h2.doc.load_line.operating_point_plate_V <= 400

# deleting the line ends picking and takes the point away
mode.select_operating_point()
mode.clear_load_line()
assert not tool.picking and h.doc.load_line is None and h.picking_calls[-1] == (False, False)
mode.select_operating_point()  # no line: nothing to pick on
assert not tool.picking
h = operating_host(res)
h.mode.select_operating_point()
llt.ask_numbers = lambda **k: [5.0]
h.mode.draw_constant_current_load_line()  # (refused: choosing the operating point is under way)
assert h.mode.load_lines.picking and h.doc.load_line == res
h.mode.load_lines.reset()
llt.ask_anyway = lambda **k: True  # (replacing a line that holds an operating point asks first)
h.mode.draw_constant_current_load_line()
assert h.doc.load_line == LoadLine.constant_current(current_mA=5.0)
h = operating_host(off_plot := LoadLine.constant_current(current_mA=500.0))  # none of it in the plot
h.mode.select_operating_point()
assert not h.mode.load_lines.picking
h = operating_host(res)
h.mode.select_operating_point()
h.mode.reset()  # leaving the mode or clearing the scene while picking
assert not h.mode.load_lines.picking and h.picking_calls[-1] == (False, False)
print("operating point: ok")

# placing the operating point where it is not between two grid voltage tangents: a notice (the point is placed)
notices = []
llt.show_notice = lambda **k: notices.append(k)
line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
h = operating_host(line)
h.mode.load_lines.set_operating_point(150.0)
assert notices == [] and line.operating_point_plate_V == 150.0  # no tangents: nothing to be between
line.grid_tangents = [GridTangent(grid_V=-1.0, plate_V=120.0, slope_mA_per_V=0.2),
                      GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.2)]
h.mode.load_lines.set_operating_point(160.0)
assert notices == [] and line.operating_point_plate_V == 160.0  # between
h.mode.load_lines.set_operating_point(250.0)
assert line.operating_point_plate_V == 250.0  # (placed all the same)
assert notices == [{"parent": h, "title": STR.GRID_POPUP_TITLE, "message": STR.GRID_OPERATING_BETWEEN}]
print("operating point between tangents: ok")

# the grid voltage of the operating point has to be negative: grid tangents running up to 0 V make the plate voltages
# up to the 0 V place refused (a notice for a click, the dot stops there when dragged)
notices.clear()
line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
line.grid_tangents = [GridTangent(grid_V=0.0, plate_V=120.0, slope_mA_per_V=0.2),
                      GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.2)]
h = operating_host(line)
tool = h.mode.load_lines
tool.snapped = lambda here: float(here[0])  # (the pointer's x is the plate voltage)
tool.set_operating_here((100.0, 0.0))
assert line.operating_point_plate_V is None and notices[-1]["message"] == STR.OPERATING_GRID_NEGATIVE
tool.set_operating_here((150.0, 0.0))
assert line.operating_point_plate_V == 150.0
h.mode.select_operating_point()
tool.on_pick_click((110.0, 0.0))  # refused: still choosing
assert tool.picking and line.operating_point_plate_V == 150.0 and len(notices) == 2
tool.on_pick_click((180.0, 0.0))
assert not tool.picking and line.operating_point_plate_V == 180.0

assert h.mode.can_drag_operating(h.view.viewport_point(*h.doc.axes.to_image(volts=180.0, ma=60.0)))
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

# ---------------------------------------------------------------- a cathode resistor
# the geometry: the line runs from (0 V, B+/(Ra + Rk)) to (B+, 0 mA)
rk_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=0.5)
assert rk_line.has_cathode_resistor() and rk_line.dc_kohm() == 2.5
assert rk_line.data_ends(cal) == ((0.0, 120.0), (300.0, 0.0)), rk_line.data_ends(cal)
assert rk_line.current_at(100.0) == 80.0 and rk_line.volts_at_ma(80.0) == 100.0
assert not LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0).has_cathode_resistor()
assert LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0).current_at(100.0) == 100.0, "no Rk: as before"

# the dialog's third value (Rk; 0 for an empty box) and the message
h = make_host()
tool = llt.LoadLineTool(h)
asked = []
llt.ask_numbers = lambda **k: asked.append(k) or [300.0, 2.0, 0.1]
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
tool.draw_resistor()  # the plain resistor line asks for Ra and B+ only, and never has Rk
assert len(asked[-1]["fields"]) == 2 and asked[-1].get("note") is None
assert asked[-1]["fields"][0].label == STR.LOAD_LINE_RESISTOR_B_PLUS.format(unit=STR.UNIT_VOLT), "B+ first"
assert asked[-1]["title"] == STR.LOAD_LINE_RESISTOR_TITLE
assert h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0) and not h.doc.load_line.has_cathode_resistor()
llt.ask_numbers = lambda **k: asked.append(k) or [5.0]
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
line.grid_tangents = list(tangents)
bias = line.operating_V()
# -Ec = Rk * Ib with Ec = -2 - 0.025 (Eb - 100) and Ib = (300 - Eb) / (Ra + Rk)
expected = (0.1 / 2.1 * 300 + 0.5) / (0.025 + 0.1 / 2.1)
assert bias is not None and abs(bias - expected) < 1e-6, bias
grid = -2.0 + (bias - 100.0) * (-4.0 / 160.0)
assert abs(-grid - line.rk_kohm * line.current_at(bias)) < 1e-9
state = h.mode.menu_state()
assert not state.select_operating_point and not state.set_operating_by_parameters and not state.remove_operating_point
h.mode.select_operating_point()
assert not h.mode.load_lines.picking, "nothing to pick"
asked.clear()
llt.ask_one_of = lambda **k: asked.append(k)
h.mode.set_operating_point_by_parameters()
assert not asked, "no popup"
tool.set_operating_point(150.0)
assert line.operating_point_plate_V is None and line.operating_V() == bias, "a chosen point is refused"
assert h.mode.can_drag_operating((0.0, 0.0)) is False
assert STR.MENU_OPERATING_SET not in [e.text for e in h.mode.context_menu_entries(h.view.viewport_point(
        *cal.to_image(volts=200.0, ma=line.current_at(200.0))))]
assert h.mode.operating_preview() is None
line.grid_tangents[0] = GridTangent(grid_V=-3.0, plate_V=100.0, slope_mA_per_V=0.1)
assert line.operating_V() != bias, "the point follows the tangents"

# the same line without Rk keeps the chosen point
plain = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
plain.operating_point_plate_V = 150.0
assert plain.operating_V() == 150.0

# drawing over a line that holds an operating point or tangents asks first; over an empty one it does not
questions = []


def answer(yes):
    return lambda parent, title, message, anyway, keep: (questions.append((title, message, anyway, keep)) or yes)


h = make_host(load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
tool = llt.LoadLineTool(h)
llt.ask_anyway = answer(False)
llt.ask_numbers = lambda **k: [200.0, 1.0]
tool.draw_resistor()
assert questions == [] and h.doc.load_line.ra_kohm == 1.0, "nothing on the line: no question"
h.doc.load_line.operating_point_plate_V = 100.0
tool.draw_resistor()
assert [q[1] for q in questions] == [STR.LOAD_LINE_REPLACE_MESSAGE.format(what=STR.LOAD_LINE_REPLACE_OPERATING)]
assert questions[0][2:] == (STR.LOAD_LINE_REPLACE, STR.LOAD_LINE_KEEP)
assert h.doc.load_line.operating_point_plate_V == 100.0, "Keep line: nothing changes"
h.doc.load_line.grid_tangents = list(tangents)
questions.clear()
llt.ask_anyway = answer(True)
tool.draw_resistor()
what = STR.LOAD_LINE_REPLACE_AND.join([STR.LOAD_LINE_REPLACE_OPERATING, STR.LOAD_LINE_REPLACE_TANGENTS])
assert [q[1] for q in questions] == [STR.LOAD_LINE_REPLACE_MESSAGE.format(what=what)]
assert h.doc.load_line.operating_point_plate_V is None and h.doc.load_line.grid_tangents == [], "replaced"
h.doc.load_line.grid_tangents = list(tangents)
questions.clear()
llt.ask_anyway = answer(False)
llt.ask_numbers = lambda **k: None  # cancelled in the values popup: no question at all
tool.draw_resistor()
assert questions == [] and h.doc.load_line.grid_tangents == tangents
print("cathode resistor: ok")
print("ALL OK")
