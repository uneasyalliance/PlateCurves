"""Tests of the modes (pcg/modes.py) with a fake host window: what each state allows, the
right-click menu entries, the pointer, Esc, and moving from the template state to the load line state."""
import types

from qt_stubs import FakeImage, PF, QMessageBox

import pcg.modes as modes
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.filekinds import GRAPH_FILE, TEMPLATE_FILE
from pcg.modes import UNTITLED_GRAPH, UNTITLED_TEMPLATE, mode_for
from pcg.state import State

S = State
Btn = QMessageBox.StandardButton
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
calls = []


def make_host(state=S.TEMPLATE_EDIT, axes=cal, **doc_kw):
    h = types.SimpleNamespace(doc=Document(axes=axes, **doc_kw), calls=calls, committed=[])
    calls.clear()
    h.image = None if state == S.EMPTY else FakeImage(450, 450)
    h.save = lambda: calls.append("save")
    h.set_state = lambda st: (h.mode.leave(), setattr(h, "mode", mode_for(st, h)))
    h.set_modified = lambda m: setattr(h.doc, "modified", m)
    h.commit = lambda message=None: h.committed.append(message)
    h.axis_tool = types.SimpleNamespace(
        picking=False,
        cancel=lambda message: calls.append(("cancel", message)),
        handle_escape=lambda: calls.append("escape") or True,
        update_near=lambda pt: calls.append("near"),
        on_pick_hover=lambda pt: calls.append("pick_hover"),
        start_define=lambda: calls.append("define"),
        axis_point_near=lambda pos: None,
    )
    h.mode = mode_for(state, h)
    return h


# ---------------------------------------------------------------- what each mode allows
assert [type(mode_for(s, make_host(s))).__name__ for s in S] == ["EmptyMode", "TemplateMode", "LoadLineMode"]
for state, can_save_as, kind, edits in [
    (S.EMPTY, False, None, False), (S.TEMPLATE_EDIT, True, TEMPLATE_FILE, True),
    (S.LOAD_LINE_EDIT, True, GRAPH_FILE, False)]:
    m = make_host(state).mode
    assert (m.state, m.can_save_as(), m.save_kind(), m.edits_axes) == (state, can_save_as, kind, edits), state
assert make_host(S.TEMPLATE_EDIT, axes=None).mode.can_save_as() is False  # a template needs its axes
assert make_host(S.LOAD_LINE_EDIT, axes=None).mode.can_save_as() is True
assert make_host(S.EMPTY).mode.start_load_line() is False
assert make_host(S.LOAD_LINE_EDIT).mode.start_load_line() is True
assert make_host(S.LOAD_LINE_EDIT, axes=None).mode.start_load_line() is False
h = make_host(S.LOAD_LINE_EDIT)
assert h.mode.can_clear_load_line() is False
h.doc.load_line = {"kind": "current", "current_ma": 1.0}
assert h.mode.can_clear_load_line() is True and make_host(S.TEMPLATE_EDIT).mode.can_clear_load_line() is False
print("capabilities: ok")

# ---------------------------------------------------------------- the title of a changed fresh image
h = make_host(title_name="g.png")
h.mode.document_modified()
assert h.doc.title_name == UNTITLED_TEMPLATE
h = make_host(title_name="t.pcg_tmpl", file_paths={"template": "/t.pcg_tmpl"})  # a saved template keeps its name
h.mode.document_modified()
assert h.doc.title_name == "t.pcg_tmpl"
h = make_host(S.LOAD_LINE_EDIT, title_name="g.pcg")
h.mode.document_modified()
assert h.doc.title_name == "g.pcg"
print("titles: ok")

# ---------------------------------------------------------------- Esc, leaving, and the pointer
h = make_host()
assert h.mode.handle_escape() is True and calls == ["escape"]
assert make_host(S.LOAD_LINE_EDIT).mode.handle_escape() is False and make_host(S.EMPTY).mode.handle_escape() is False
h = make_host()
h.mode.leave()
assert calls == [("cancel", None)]  # leaving the template state drops a point being picked
make_host(S.LOAD_LINE_EDIT).mode.leave()
assert calls == []

h = make_host()
assert h.mode.hover(PF(50, 40)) == "200.0 V,  46.2 mA" and calls == ["near"]  # the hover circle, then the readout
assert h.mode.hover(PF(300, 300)) is None
h.axis_tool.picking = True
calls.clear()
assert h.mode.hover(PF(50, 40)) is None and calls == ["near", "pick_hover"]  # picking: no readout
assert make_host(S.LOAD_LINE_EDIT).mode.hover(PF(50, 40)) == "200.0 V,  46.2 mA" and calls == []
assert make_host(S.EMPTY).mode.hover(PF(50, 40)) is None
assert make_host(S.TEMPLATE_EDIT, axes=None).mode.hover(PF(50, 40)) is None  # no axes yet
print("pointer: ok")

# ---------------------------------------------------------------- the right-click menu entries
def texts(entries):
    return ["--" if e is None else e[0] for e in entries]


assert make_host(S.EMPTY).mode.context_menu_entries("pos") == []
assert texts(make_host(S.TEMPLATE_EDIT, axes=None).mode.context_menu_entries("pos")) == ["Define Axes"]
assert texts(make_host(S.TEMPLATE_EDIT).mode.context_menu_entries("pos")) == [
    "Hide axes", "--", "--", "Graph max power curve"]
assert texts(make_host(S.LOAD_LINE_EDIT, power_watts=1.0).mode.context_menu_entries("pos")) == [
    "Hide axes", "Hide max power curve"]
h = make_host()
h.axis_tool.picking = True
assert h.mode.context_menu_entries("pos") == []
print("context menu: ok")

# ---------------------------------------------------------------- moving to the load line state
def entering(modified, answer, save_ok=True):
    h = make_host(modified=modified, title_name="g.png", base_template="/t.pcg_tmpl")
    asked = []
    QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a[1]) or answer)

    def save():
        calls.append("save")
        if save_ok:
            h.doc.modified = False

    h.save = save
    return h, h.mode.start_load_line(), asked


h, ok, asked = entering(True, Btn.Save)
assert ok and asked and h.mode.state == S.LOAD_LINE_EDIT and h.doc.title_name == UNTITLED_GRAPH and not h.doc.modified
h, ok, asked = entering(True, Btn.Save, save_ok=False)
assert not ok and h.mode.state == S.TEMPLATE_EDIT and h.doc.title_name == "g.png"
h, ok, asked = entering(True, Btn.Discard)  # the unsaved template changes are carried into the graph
assert ok and h.mode.state == S.LOAD_LINE_EDIT and h.doc.modified and h.doc.base_template is None
h, ok, asked = entering(True, Btn.Cancel)
assert not ok and h.mode.state == S.TEMPLATE_EDIT and h.doc.modified
h, ok, asked = entering(False, Btn.Cancel)  # nothing to save: no question
assert ok and not asked and h.mode.state == S.LOAD_LINE_EDIT and not h.doc.modified
h, ok, asked = entering(True, Btn.Discard)
assert ("cancel", None) in calls  # the template mode was left
assert make_host(axes=None).mode.start_load_line() is False  # drawing needs axes
print("entering load line edit: ok")

# ---------------------------------------------------------------- commands
h = make_host()
modes.ask_numbers = lambda **k: [12.5]
h.mode.graph_max_power_curve()
assert h.doc.power_watts == 12.5 and h.doc.power_visible and h.committed == ["Max power curve set to 12.5 W."]
h.mode.toggle_power_visible()
assert not h.doc.power_visible
h.mode.toggle_axes_visible()
assert not h.doc.axes_visible
h.mode.clear_power_curves()
assert h.doc.power_watts is None
h = make_host(S.LOAD_LINE_EDIT)  # no power curve commands once the template is opened
h.mode.graph_max_power_curve()
h.mode.clear_power_curves()
h.mode.start_define_axes()
assert h.doc.power_watts is None and h.committed == [] and calls == []
print("commands: ok")
print("ALL OK")
