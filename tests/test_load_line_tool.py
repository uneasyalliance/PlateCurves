"""Tests of the DC load line commands (pcg/load_line_tool.py) with a fake host window. (Moving from
the template state to the load line state is tested with the modes, in test_modes.py.)"""
import types

from qt_stubs import FakeImage

import pcg.load_line_tool as llt
from pcg.modes import mode_for
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.state import State

S = State
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)


def make_host(state=S.TEMPLATE_EDIT, axes=cal, **doc_kw):
    h = types.SimpleNamespace(doc=Document(axes=axes, **doc_kw), status=[], calls=[])
    h.image = None if state == S.EMPTY else FakeImage(450, 450)
    h.save = lambda: h.calls.append("save")
    h.set_state = lambda st: setattr(h, "mode", mode_for(st, h))
    h.mode = mode_for(state, h)
    h.axis_tool = types.SimpleNamespace(cancel=lambda message: None)
    h.set_modified = lambda m: setattr(h.doc, "modified", m)

    def commit(message=None):
        h.doc.modified = True
        h.status.append(message)

    h.commit = commit
    h.tool = llt.LoadLineTool(h)
    return h


# ---------------------------------------------------------------- the commands
h = make_host()
llt.ask_numbers = lambda **k: [2.0, 300.0]
h.tool.draw_resistor()
assert h.mode.state == S.LOAD_LINE_EDIT and h.doc.load_line == {"kind": "resistor", "ra_kohm": 2.0, "b_plus_v": 300.0}
assert h.status[-1] == "DC load line drawn: Ra = 2 kΩ, B+ = 300 V." and h.doc.modified
llt.ask_numbers = lambda **k: [5.0]
h.tool.draw_constant_current()
assert h.doc.load_line == {"kind": "current", "current_ma": 5.0}
assert h.status[-1] == "Constant current load line drawn at 5 mA."
h.tool.clear()
assert h.doc.load_line is None and h.status[-1] == "DC load line cleared."
llt.ask_numbers = lambda **k: None  # cancelled: nothing is drawn
h.tool.draw_constant_current()
assert h.doc.load_line is None
h = make_host()
h.tool.clear()  # only in LoadLineEdit
assert h.status == []
print("load lines: ok")
print("ALL OK")
