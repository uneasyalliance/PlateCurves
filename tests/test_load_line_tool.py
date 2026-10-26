"""Tests of the DC load line commands: the tool itself (pcg/load_line_tool.py) with a fake host, and
drawing through the modes, which move from the Template mode to the Load Line mode first."""
import types

from qt_stubs import FakeImage, PF

import pcg.load_line_tool as llt
from pcg import STR
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.load_line_model import LoadLine
from pcg.modes import mode_for
from pcg.mode_id import ModeId

S = ModeId
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)


def make_host(mode_id=S.LOAD_LINE, axes=cal, **doc_kw):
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
    return h


# ---------------------------------------------------------------- the tool
h = make_host()
tool = llt.LoadLineTool(h)
llt.ask_numbers = lambda **k: [2.0, 300.0]
tool.draw_resistor()
assert h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0) and h.doc.modified
assert h.status[-1] == STR.LOAD_LINE_RESISTOR_DRAWN.format(ra=STR.kilohms(2), b_plus=STR.volts(300))
llt.ask_numbers = lambda **k: [5.0]
tool.draw_constant_current()
assert h.doc.load_line == LoadLine.constant_current(current_ma=5.0)
assert h.status[-1] == STR.LOAD_LINE_CONSTANT_DRAWN.format(current=STR.milliamps(5))
tool.clear()
assert h.doc.load_line is None and h.status[-1] == STR.LOAD_LINE_MSG_DELETED
# the popups refuse a line that would not show on the graph (here 0-400 V, 0-100 mA)
asked = []
llt.ask_numbers = lambda **k: asked.append(k) or None
tool.draw_resistor()
check = asked[-1]["check"]
assert check([2.0, 300.0]) is None and "No part" in check([0.1, 1000.0])
tool.draw_constant_current()
check = asked[-1]["check"]
assert check([50.0]) is None and check([0.0]) is not None and check([100.0]) is not None
assert f"above 0 and below 100 {STR.UNIT_MILLIAMP}" in check([150.0])
llt.ask_numbers = lambda **k: None  # cancelled: nothing is drawn
tool.draw_constant_current()
assert h.doc.load_line is None
print("load line tool: ok")

# ---------------------------------------------------------------- through the modes
h = make_host(S.TEMPLATE)  # drawing moves the template to the Load Line mode
llt.ask_numbers = lambda **k: [2.0, 300.0]
h.mode.draw_resistor_load_line()
assert h.mode.mode_id == S.LOAD_LINE and h.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
llt.ask_numbers = lambda **k: [5.0]
h.mode.draw_constant_current_load_line()
assert h.doc.load_line == LoadLine.constant_current(current_ma=5.0)
h.mode.clear_load_line()
assert h.doc.load_line is None and h.status[-1] == STR.LOAD_LINE_MSG_DELETED
n = len(h.status)
h.mode.clear_load_line()  # nothing to clear
assert len(h.status) == n

h = make_host(S.TEMPLATE)  # cancelling the values still leaves the Template mode moved
llt.ask_numbers = lambda **k: None
h.mode.draw_constant_current_load_line()
assert h.mode.mode_id == S.LOAD_LINE and h.doc.load_line is None

for h in (make_host(S.TEMPLATE, axes=None), make_host(S.EMPTY, axes=None)):  # drawing needs axes
    llt.ask_numbers = lambda **k: [1.0]
    h.mode.draw_constant_current_load_line()
    assert h.doc.load_line is None and h.mode.mode_id != S.LOAD_LINE
h = make_host(S.TEMPLATE)
h.mode.clear_load_line()  # only in the Load Line mode
assert h.status == []
print("load lines through the modes: ok")


# ---------------------------------------------------------------- the operating point
def operating_host(line):
    """A Load Line mode host with a load line. On this graph (0-400 V, 0-100 mA, drawn from (10, 70) to (90, 5) on
    the image) the resistor line below is visible from (100 V, 100 mA) at image (30, 5) to (300 V, 0 mA) at (70, 70)."""
    return make_host(S.LOAD_LINE, load_line=line)


def pointer(h, x, y):
    """The pointer at image (x, y) (the screen is the image): the tooltip the mode answers."""
    return h.mode.hover(PF(x, y))


res = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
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
readout = "Operating point: " + res.text(cal, point)
assert pointer(h, dot[0] + 2, dot[1]) == readout
assert pointer(h, dot[0] + 20, dot[1] + 20) != readout

# right-click on the line: set the point there (replacing the old one); remove it only on the dot; deleting the line
# takes it along
ends = ((30, 5), (70, 70))
far_end = max(ends, key=lambda e: abs(e[0] - dot[0]) + abs(e[1] - dot[1]))
away = [e.text for e in mode.context_menu_entries(far_end)]
# (not on the dot)
assert away == [STR.MENU_OPERATING_SET, STR.MENU_GRID_MARK, STR.MENU_LOAD_LINE_LABEL, STR.MENU_DELETE_LOAD_LINE], \
    away
entries = mode.context_menu_entries((dot[0] + 2, dot[1]))
assert [e.text for e in entries] == [
    STR.MENU_OPERATING_SET, STR.MENU_OPERATING_REMOVE, STR.MENU_GRID_MARK, STR.MENU_LOAD_LINE_LABEL,
    STR.MENU_DELETE_LOAD_LINE]
mode.context_menu_entries(far_end)[0].slot()
assert h.doc.load_line.operating_point_plate_V is not None and h.doc.load_line.operating_point_plate_V != point
entries[1].slot()
assert h.doc.load_line.operating_point_plate_V is None and h.status[-1] == STR.OPERATING_MSG_REMOVED
n = len(h.status)
mode.remove_operating_point()  # none to remove
assert len(h.status) == n

# by plate current: only on a resistor line, only for currents the visible line has
asked = []
llt.ask_numbers = lambda **k: asked.append(k) or [40.0]
mode.set_operating_point_by_current()
assert h.doc.load_line.operating_point_plate_V == 220.0
check = asked[0]["check"]
assert check([40.0]) is None and check([100.0]) is None and check([0.0]) is None
assert f"0 to 100 {STR.UNIT_MILLIAMP}" in check([150.0]) and check([-1.0]) is not None
h2 = operating_host(LoadLine.constant_current(current_ma=5.0))
h2.mode.set_operating_point_by_current()  # a constant current line has one current: no popup
assert len(asked) == 1 and h2.doc.load_line.operating_point_plate_V is None
llt.ask_numbers = lambda **k: None  # cancelled
mode.set_operating_point_by_current()
assert h.doc.load_line.operating_point_plate_V == 220.0

# a constant current line: the point slides along it in volts
h2.mode.select_operating_point()
pointer(h2, 40, 30)
h2.mode.on_click(PF(40, 30))
assert h2.doc.load_line.current_at(5.0) == 5.0 and 0 <= h2.doc.load_line.operating_point_plate_V <= 400

# deleting the line, or drawing a new one, ends picking and takes the point away
mode.select_operating_point()
mode.clear_load_line()
assert not tool.picking and h.doc.load_line is None and h.picking_calls[-1] == (False, False)
mode.select_operating_point()  # no line: nothing to pick on
assert not tool.picking
h = operating_host(res)
h.mode.select_operating_point()
llt.ask_numbers = lambda **k: [5.0]
h.mode.draw_constant_current_load_line()
assert not h.mode.load_lines.picking and h.doc.load_line == LoadLine.constant_current(current_ma=5.0)
h = operating_host(off_plot := LoadLine.constant_current(current_ma=500.0))  # none of it in the plot
h.mode.select_operating_point()
assert not h.mode.load_lines.picking
h = operating_host(res)
h.mode.select_operating_point()
h.mode.reset()  # leaving the mode or clearing the scene while picking
assert not h.mode.load_lines.picking and h.picking_calls[-1] == (False, False)
print("operating point: ok")
print("ALL OK")
