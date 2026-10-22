"""Tests of the DC load line commands (pcg/load_line_tool.py) with a fake host window."""
import types

from qt_stubs import FakeImage, QMessageBox

import pcg.load_line_tool as llt
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.state import State

S = State
Btn = QMessageBox.StandardButton
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)


def make_host(state=S.TEMPLATE_EDIT, axes=cal, **doc_kw):
    h = types.SimpleNamespace(state=state, doc=Document(axes=axes, **doc_kw), status=[], calls=[])
    h.image = None if state == S.EMPTY else FakeImage(450, 450)
    h.save = lambda: h.calls.append("save")
    h.set_state = lambda st: setattr(h, "state", st)
    h.set_modified = lambda m: setattr(h.doc, "modified", m)

    def commit(message=None):
        h.doc.modified = True
        h.status.append(message)

    h.commit = commit
    h.tool = llt.LoadLineTool(h)
    return h


def entering(modified, answer, save_ok=True):
    h = make_host(modified=modified, title_name="g.png", base_template="/t.pcg_tmpl")
    asked = []
    QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a[1]) or answer)

    def save():
        h.calls.append("save")
        if save_ok:
            h.doc.modified = False

    h.save = save
    return h, h.tool.enter_load_line_edit(), asked


# ---------------------------------------------------------------- leaving the template state
h, ok, asked = entering(True, Btn.Save)
assert ok and asked and h.state == S.LOAD_LINE_EDIT and h.doc.title_name == llt.UNTITLED_GRAPH and not h.doc.modified
h, ok, asked = entering(True, Btn.Save, save_ok=False)
assert not ok and h.state == S.TEMPLATE_EDIT and h.doc.title_name == "g.png"
h, ok, asked = entering(True, Btn.Discard)  # the unsaved template changes are carried into the graph
assert ok and h.state == S.LOAD_LINE_EDIT and h.doc.modified and h.doc.base_template is None
h, ok, asked = entering(True, Btn.Cancel)
assert not ok and h.state == S.TEMPLATE_EDIT and h.doc.modified
h, ok, asked = entering(False, Btn.Cancel)  # nothing to save: no question
assert ok and not asked and h.state == S.LOAD_LINE_EDIT and not h.doc.modified
assert make_host(axes=None).tool.enter_load_line_edit() is False  # drawing needs axes
assert make_host(S.EMPTY, axes=None).tool.enter_load_line_edit() is False
print("entering load line edit: ok")

# ---------------------------------------------------------------- the commands
h = make_host()
llt.ask_numbers = lambda **k: [2.0, 300.0]
h.tool.draw_resistor()
assert h.state == S.LOAD_LINE_EDIT and h.doc.load_line == {"kind": "resistor", "ra_kohm": 2.0, "b_plus_v": 300.0}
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
