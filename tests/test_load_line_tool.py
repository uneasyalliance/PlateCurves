"""Tests of the DC load line commands: the tool itself (pcg/load_line_tool.py) with a fake host, and
drawing through the modes, which move from the template state to the load line state first."""
import types

from qt_stubs import FakeImage

import pcg.load_line_tool as llt
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.modes import mode_for
from pcg.state import State

S = State
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)


def make_host(state=S.LOAD_LINE_EDIT, axes=cal, **doc_kw):
    h = types.SimpleNamespace(doc=Document(axes=axes, **doc_kw), status=[], scene=None,
                            view=types.SimpleNamespace(set_picking=lambda on: None))
    h.image = None if state == S.EMPTY else FakeImage(450, 450)
    h.save = lambda: None
    h.set_state = lambda st: (h.mode.leave(), setattr(h, "mode", mode_for(st, h)))
    h.set_modified = lambda m: setattr(h.doc, "modified", m)

    def commit(message=None):
        h.doc.modified = True
        h.status.append(message)

    h.commit = commit
    h.mode = mode_for(state, h)
    return h


# ---------------------------------------------------------------- the tool
h = make_host()
tool = llt.LoadLineTool(h)
llt.ask_numbers = lambda **k: [2.0, 300.0]
tool.draw_resistor()
assert h.doc.load_line == {"kind": "resistor", "ra_kohm": 2.0, "b_plus_v": 300.0} and h.doc.modified
assert h.status[-1] == "DC load line drawn: Ra = 2 kΩ, B+ = 300 V."
llt.ask_numbers = lambda **k: [5.0]
tool.draw_constant_current()
assert h.doc.load_line == {"kind": "current", "current_ma": 5.0}
assert h.status[-1] == "Constant current load line drawn at 5 mA."
tool.clear()
assert h.doc.load_line is None and h.status[-1] == "DC load line cleared."
llt.ask_numbers = lambda **k: None  # cancelled: nothing is drawn
tool.draw_constant_current()
assert h.doc.load_line is None
print("load line tool: ok")

# ---------------------------------------------------------------- through the modes
h = make_host(S.TEMPLATE_EDIT)  # drawing moves the template to the load line state
llt.ask_numbers = lambda **k: [2.0, 300.0]
h.mode.draw_resistor_load_line()
assert h.mode.state == S.LOAD_LINE_EDIT and h.doc.load_line == {"kind": "resistor", "ra_kohm": 2.0, "b_plus_v": 300.0}
llt.ask_numbers = lambda **k: [5.0]
h.mode.draw_constant_current_load_line()
assert h.doc.load_line == {"kind": "current", "current_ma": 5.0}
h.mode.clear_load_line()
assert h.doc.load_line is None and h.status[-1] == "DC load line cleared."
n = len(h.status)
h.mode.clear_load_line()  # nothing to clear
assert len(h.status) == n

h = make_host(S.TEMPLATE_EDIT)  # cancelling the values still leaves the template state moved
llt.ask_numbers = lambda **k: None
h.mode.draw_constant_current_load_line()
assert h.mode.state == S.LOAD_LINE_EDIT and h.doc.load_line is None

for h in (make_host(S.TEMPLATE_EDIT, axes=None), make_host(S.EMPTY, axes=None)):  # drawing needs axes
    llt.ask_numbers = lambda **k: [1.0]
    h.mode.draw_constant_current_load_line()
    assert h.doc.load_line is None and h.mode.state != S.LOAD_LINE_EDIT
h = make_host(S.TEMPLATE_EDIT)
h.mode.clear_load_line()  # only in the load line state
assert h.status == []
print("load lines through the modes: ok")
print("ALL OK")
