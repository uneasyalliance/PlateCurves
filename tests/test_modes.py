"""Tests of the modes (pcg/modes.py) with a fake host window: what each mode allows, the
right-click menu entries, the pointer, Esc, and moving from the Template mode to the Load Line mode."""
import types

from qt_stubs import FakeImage, PF, QMessageBox

import pcg.modes as modes
from pcg.axis_calibration import AXIS_POINT_NAMES, AxisCalibration as AC
from pcg.document import Document
from pcg.electrical_limits import CURRENT, ELECTRICAL_LIMITS, POWER, VOLTAGE
from pcg.filekinds import GRAPH_FILE, TEMPLATE_FILE
from pcg.modes import UNTITLED_GRAPH, UNTITLED_TEMPLATE, LimitMenuState, MenuState, mode_for
from pcg.mode_id import ModeId

S = ModeId
Btn = QMessageBox.StandardButton
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
calls = []


def make_host(mode_id=S.TEMPLATE, axes=cal, **doc_kw):
    h = types.SimpleNamespace(
        doc=Document(axes=axes, **doc_kw), calls=calls, committed=[], scene=None,
        view=types.SimpleNamespace(
            set_picking=lambda on: None, viewport_point=lambda x, y: (x, y),
            viewport_point_of_global=lambda pos: pos))  # the screen is the image, unzoomed
    calls.clear()
    h.image = None if mode_id == S.EMPTY else FakeImage(450, 450)
    h.save = lambda: calls.append("save")
    h.set_mode = lambda st: (h.mode.leave(), setattr(h, "mode", mode_for(st, h)))
    h.set_modified = lambda m: setattr(h.doc, "modified", m)
    h.commit = lambda message=None: h.committed.append(message)
    fake_tool = types.SimpleNamespace(
        picking=False,
        cancel=lambda message: calls.append(("cancel", message)),
        handle_escape=lambda: calls.append("escape") or True,
        update_near=lambda pt: calls.append("near"),
        on_pick_hover=lambda pt: calls.append("pick_hover"),
        start_define=lambda: calls.append("define"),
        axis_point_near=lambda pos: None,
        near_point=None,
    )
    h.mode = mode_for(mode_id, h)
    if hasattr(h.mode, "axis_tool"):
        h.mode.axis_tool = fake_tool  # the template mode's own tool, replaced by a fake
    return h


# ---------------------------------------------------------------- what each mode allows
assert [type(mode_for(s, make_host(s))).__name__ for s in S] == ["EmptyMode", "TemplateMode", "LoadLineMode"]
for mode_id, can_save_as, kind in [
    (S.EMPTY, False, None), (S.TEMPLATE, True, TEMPLATE_FILE), (S.LOAD_LINE, True, GRAPH_FILE)]:
    m = make_host(mode_id).mode
    assert (m.mode_id, m.can_save_as(), m.save_kind()) == (mode_id, can_save_as, kind), mode_id
assert make_host(S.TEMPLATE, axes=None).mode.can_save_as() is False  # a template needs its axes
assert make_host(S.LOAD_LINE, axes=None).mode.can_save_as() is True
assert make_host(S.EMPTY).mode.start_load_line() is False
assert make_host(S.LOAD_LINE).mode.start_load_line() is True
assert make_host(S.LOAD_LINE, axes=None).mode.start_load_line() is False
print("capabilities: ok")

# ---------------------------------------------------------------- the tools each mode owns
assert hasattr(make_host(S.TEMPLATE).mode, "axis_tool")
assert hasattr(make_host(S.LOAD_LINE).mode, "load_lines")
for mode_id, absent in [
    (S.EMPTY, ("axis_tool", "load_lines")), (S.TEMPLATE, ("load_lines",)), (S.LOAD_LINE, ("axis_tool",))]:
    assert not any(hasattr(make_host(mode_id).mode, name) for name in absent), mode_id
print("tools: ok")

# ---------------------------------------------------------------- the menu bar
ALL = ("file", "graph", "load_line", "view", "help")
NONE_DEFINED = (LimitMenuState(),) * 3
CAN_DEFINE = (LimitMenuState(can_define=True),) * 3
assert make_host(S.EMPTY).mode.menu_state() == MenuState(menus=("file", "help"))
assert make_host(S.TEMPLATE, axes=None).mode.menu_state() == MenuState(
    menus=ALL, define_axes_item=True, define_axes=True, limits=NONE_DEFINED, close=True)
assert make_host(S.TEMPLATE).mode.menu_state() == MenuState(
    menus=ALL, define_axes_item=True, show_axes=True, limits=CAN_DEFINE, can_draw=True, close=True)
power_defined = (LimitMenuState(can_define=True, defined=True, visible=False),) + CAN_DEFINE[1:]
assert make_host(S.TEMPLATE, power_watts=2.0, power_visible=False, axes_visible=False).mode.menu_state() == MenuState(
    menus=ALL, define_axes_item=True, show_axes=True, axes_visible=False, limits=power_defined, can_draw=True,
    close=True)
assert make_host(S.LOAD_LINE).mode.menu_state() == MenuState(  # the same Graph menu, without "Define axes"
    menus=ALL, show_axes=True, limits=CAN_DEFINE, can_draw=True, close=True)
assert make_host(S.LOAD_LINE, load_line={"kind": "current", "current_ma": 1.0}).mode.menu_state() == MenuState(
    menus=ALL, show_axes=True, limits=CAN_DEFINE, can_draw=True, clear_load_line=True, close=True)
assert make_host(S.LOAD_LINE, axes=None).mode.menu_state().can_draw is False
print("menu states: ok")

# ---------------------------------------------------------------- the title of a changed fresh image
h = make_host(title_name="g.png")
h.mode.document_modified()
assert h.doc.title_name == UNTITLED_TEMPLATE
h = make_host(title_name="t.pcg_tmpl", file_paths={"template": "/t.pcg_tmpl"})  # a saved template keeps its name
h.mode.document_modified()
assert h.doc.title_name == "t.pcg_tmpl"
h = make_host(S.LOAD_LINE, title_name="g.pcg")
h.mode.document_modified()
assert h.doc.title_name == "g.pcg"
print("titles: ok")

# ---------------------------------------------------------------- Esc, leaving, and the pointer
h = make_host()
assert h.mode.axes_forced() is False
h.mode.axis_tool.near_point = "origin"  # the pointer is near an axis point: hidden axes are drawn
assert h.mode.axes_forced() is True and make_host(S.LOAD_LINE).mode.axes_forced() is False
calls.clear()
h.mode.axis_tool.on_click = lambda pt: calls.append(("click", pt.x()))
h.mode.axis_tool.set_near = lambda which: calls.append(("near", which))
h.mode.on_click(PF(5, 6))
h.mode.pointer_left_viewport()
assert calls == [("click", 5), ("near", None)]
make_host(S.LOAD_LINE).mode.on_click(PF(5, 6))  # clicks and pointer moves mean nothing here
make_host(S.LOAD_LINE).mode.pointer_left_viewport()
make_host(S.EMPTY).mode.on_click(PF(5, 6))
h = make_host()
assert h.mode.handle_escape() is True and calls == ["escape"]
assert make_host(S.LOAD_LINE).mode.handle_escape() is False and make_host(S.EMPTY).mode.handle_escape() is False
h = make_host()
h.mode.leave()
assert calls == [("cancel", None)]  # leaving the Template mode drops a point being picked
make_host(S.LOAD_LINE).mode.leave()
assert calls == []

h = make_host()
assert h.mode.hover(PF(50, 40)) == "200.0 V,  46.2 mA" and calls == ["near"]  # the hover circle, then the readout
assert h.mode.hover(PF(300, 300)) is None
h.mode.axis_tool.picking = True
calls.clear()
assert h.mode.hover(PF(50, 40)) is None and calls == ["near", "pick_hover"]  # picking: no readout
assert make_host(S.LOAD_LINE).mode.hover(PF(50, 40)) == "200.0 V,  46.2 mA" and calls == []
assert make_host(S.EMPTY).mode.hover(PF(50, 40)) is None
assert make_host(S.TEMPLATE, axes=None).mode.hover(PF(50, 40)) is None  # no axes yet
print("pointer: ok")

# ---------------------------------------------------------------- the right-click menu entries
def texts(entries):
    return ["--" if e is None else e[0] for e in entries]


assert make_host(S.EMPTY).mode.context_menu_entries("pos") == []
assert texts(make_host(S.TEMPLATE, axes=None).mode.context_menu_entries("pos")) == ["Define Axes"]
GENERAL = ["Hide axes", "--", "Define max power", "Define max voltage", "Define max current"]
assert texts(make_host(S.TEMPLATE).mode.context_menu_entries("pos")) == GENERAL
assert texts(make_host(S.LOAD_LINE).mode.context_menu_entries("pos")) == GENERAL
assert texts(make_host(S.LOAD_LINE, power_watts=1.0, max_current=5.0, current_visible=False, axes_visible=False)
             .mode.context_menu_entries("pos")) == [
    "Show axes", "Hide max power curve", "Show max current line", "--",
    "Remove max power", "Define max voltage", "Remove max current"]
# near an axis point (Template mode): only the commands for that point, none of the general ones
h = make_host(power_watts=1.0)
h.mode.axis_tool.axis_point_near = lambda pos: "x"
name = AXIS_POINT_NAMES["x"]
assert texts(h.mode.context_menu_entries("pos")) == [f"Edit {name}", f"Select new {name}"]
h = make_host()
h.mode.axis_tool.picking = True
assert h.mode.context_menu_entries("pos") == []
# near the load line (Load Line mode): only deleting it
line = {"kind": "current", "current_ma": 50.0}
on_line = cal.to_image(volts=200, ma=50)
h = make_host(S.LOAD_LINE, load_line=line)
assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] + 3))) == ["Delete DC load line"]
assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] + 30))) == GENERAL[:1] + ["--"] + GENERAL[2:]
assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] - 5))) == ["Delete DC load line"]
assert len(h.mode.context_menu_entries((cal.ox - 20, on_line[1]))) > 1  # beyond the end of the drawn line
entries = h.mode.context_menu_entries((on_line[0], on_line[1] + 3))
entries[0][1]()
assert h.doc.load_line is None and h.committed == ["DC load line cleared."]
assert texts(make_host(S.LOAD_LINE).mode.context_menu_entries((on_line[0], on_line[1]))) == GENERAL  # no line
print("context menu: ok")

# ---------------------------------------------------------------- moving to the Load Line mode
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
assert ok and asked and h.mode.mode_id == S.LOAD_LINE and h.doc.title_name == UNTITLED_GRAPH and not h.doc.modified
h, ok, asked = entering(True, Btn.Save, save_ok=False)
assert not ok and h.mode.mode_id == S.TEMPLATE and h.doc.title_name == "g.png"
h, ok, asked = entering(True, Btn.Discard)  # the unsaved template changes are carried into the graph
assert ok and h.mode.mode_id == S.LOAD_LINE and h.doc.modified and h.doc.base_template is None
h, ok, asked = entering(True, Btn.Cancel)
assert not ok and h.mode.mode_id == S.TEMPLATE and h.doc.modified
h, ok, asked = entering(False, Btn.Cancel)  # nothing to save: no question
assert ok and not asked and h.mode.mode_id == S.LOAD_LINE and not h.doc.modified
h, ok, asked = entering(True, Btn.Discard)
assert ("cancel", None) in calls  # the template mode was left
assert make_host(axes=None).mode.start_load_line() is False  # drawing needs axes
print("entering load line edit: ok")

# ---------------------------------------------------------------- commands
def define(mode_id, limit, reply, **kw):
    """Run Define for `limit` with the popup answered by `reply`; returns the host and the popup's arguments."""
    h = make_host(mode_id, **kw)
    shown = []
    modes.ask_numbers = lambda **k: shown.append(k) or reply
    h.mode.define_limit(limit)
    return h, shown


h, shown = define(S.TEMPLATE, POWER, [12.5])
assert h.doc.power_watts == 12.5 and h.doc.power_visible and h.committed == ["Max power curve set to 12.5 W."]
assert shown[0]["title"] == "Define max power" and shown[0]["positive"] is True
assert shown[0]["fields"] == [("Max plate dissipation (watts):", "")]
check = shown[0]["check"]  # the popup refuses values that would be completely off the graph
assert check([12.5]) is None and check([40.0]) is None and "off the graph" in check([41.0])
h, shown = define(S.LOAD_LINE, VOLTAGE, [250.0])  # the limits can be defined in Load Line mode too
assert h.doc.max_voltage == 250.0 and h.committed == ["Max voltage line set to 250 V."]
assert shown[0]["check"]([400.0]) is None and "0 to 400 V" in shown[0]["check"]([401.0])
h, shown = define(S.LOAD_LINE, CURRENT, [60.0], max_current=10.0, current_visible=False)  # replaces, shows again
assert h.doc.max_current == 60.0 and h.doc.current_visible and h.committed == ["Max current line set to 60 mA."]
assert shown[0]["check"]([100.0]) is None and shown[0]["check"]([-1.0]) is not None
h, shown = define(S.TEMPLATE, POWER, None)  # cancelled
assert h.doc.power_watts is None and h.committed == []
h, shown = define(S.TEMPLATE, POWER, [1.0], axes=None)  # no axes: no popup
assert shown == [] and h.doc.power_watts is None
h, shown = define(S.EMPTY, POWER, [1.0])
assert shown == [] and h.doc.power_watts is None and h.committed == []

h = make_host(S.LOAD_LINE, power_watts=2.0, max_voltage=100.0)
h.mode.toggle_limit_visible(POWER)
assert not h.doc.power_visible and h.committed[-1] == "Max power curve hidden."
h.mode.toggle_limit_visible(POWER)
assert h.doc.power_visible and h.committed[-1] == "Max power curve shown."
h.mode.toggle_limit_visible(CURRENT)  # not defined: nothing
assert h.doc.current_visible and len(h.committed) == 2
h.doc.voltage_visible = False
h.mode.remove_limit(VOLTAGE)
assert h.doc.max_voltage is None and h.doc.voltage_visible and h.committed[-1] == "Max voltage line removed."
h.mode.remove_limit(CURRENT)  # not defined: nothing
assert len(h.committed) == 3
h.mode.toggle_axes_visible()
assert not h.doc.axes_visible
h = make_host(S.LOAD_LINE)  # the axes can't be defined once the template is opened
h.mode.start_define_axes()
assert h.committed == [] and calls == []
for limit in ELECTRICAL_LIMITS:  # the Empty mode ignores every command
    e = make_host(S.EMPTY).mode
    e.remove_limit(limit)
    e.toggle_limit_visible(limit)
print("commands: ok")
print("ALL OK")
