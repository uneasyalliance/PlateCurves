"""Tests of the modes (pcg/modes.py) with a fake host window: what each mode allows, the
right-click menu entries, the pointer, Esc, and moving from the Template mode to the Load Line mode."""
import types
from dataclasses import replace

from qt_stubs import FakeImage, PF, QMessageBox

from helpers import limits, limit_text

import pcg.modes as modes
from pcg import text
from pcg.axis_calibration import AXIS_POINT_NAMES, AxisCalibration as AC
from pcg.display import Background, Visibility
from pcg.document import Document
from pcg.electrical_limits import CURRENT, ELECTRICAL_LIMITS, POWER, VOLTAGE
from pcg.filekinds import GRAPH_FILE, TEMPLATE_FILE
from pcg.labels import DATA_LABEL, LOAD_LINE_LABEL, X_TITLE_LABEL, limit_label
from pcg.load_line_model import LoadLine
from pcg.modes import MenuState, mode_for
from pcg.mode_id import ModeId

S = ModeId
Btn = QMessageBox.StandardButton
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
calls = []


def make_host(mode_id=S.TEMPLATE, axes=cal, axes_visible=True, **doc_kw):
    h = types.SimpleNamespace(
        doc=Document(axes=None if axes is None else replace(axes, visible=axes_visible), **doc_kw),
        calls=calls, committed=[], scene=None,
        view=types.SimpleNamespace(
            set_picking=lambda on, small_cursor=False: None, viewport_point=lambda x, y: (x, y),
            focus_view=lambda: None,
            viewport_point_of_global=lambda pos: pos,
            scene_point_of_global=lambda pos: pos))  # the screen is the image, unzoomed
    h.redraws = []
    h.label_under = None  # the label the pointer is on
    h.overlay = types.SimpleNamespace(label_at=lambda pt: h.label_under)
    h.redraw_overlays = lambda: h.redraws.append(h.mode.load_line_highlighted())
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
assert make_host(S.EMPTY).mode.start_load_line() is False
assert make_host(S.LOAD_LINE).mode.start_load_line() is True
try:  # Load Line mode is never entered without axes (opening a file without them is refused by validation)
    make_host(S.LOAD_LINE, axes=None)
    raise SystemExit("Load Line mode without axes was accepted")
except AssertionError:
    pass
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
NO_LOAD_LINE = ("file", "graph", "view", "help")  # Template mode without axes: nothing to draw on yet
assert make_host(S.EMPTY).mode.menu_state() == MenuState(menus=("file", "help"))
assert make_host(S.TEMPLATE, axes=None).mode.menu_state() == MenuState(menus=NO_LOAD_LINE, close=True)
assert make_host(S.TEMPLATE).mode.menu_state() == MenuState(menus=ALL, can_draw=True, close=True)
assert make_host(S.LOAD_LINE).mode.menu_state() == MenuState(menus=ALL, can_draw=True, close=True)
assert make_host(S.LOAD_LINE, load_line=LoadLine.constant_current(current_ma=1.0)).mode.menu_state() == MenuState(
    menus=ALL, can_draw=True, clear_load_line=True, select_operating_point=True, mark_grid=True, close=True)
res = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
assert make_host(S.LOAD_LINE, load_line=res).mode.menu_state() == MenuState(
    menus=ALL, can_draw=True, clear_load_line=True, select_operating_point=True, set_operating_by_current=True,
    mark_grid=True, close=True)
res.operating_point_plate_V = res.volts_at_ma(plate_mA=40.0)
assert make_host(S.LOAD_LINE, load_line=res).mode.menu_state() == MenuState(
    menus=ALL, can_draw=True, clear_load_line=True, select_operating_point=True, set_operating_by_current=True,
    remove_operating_point=True, mark_grid=True, close=True)
off_plot = LoadLine.constant_current(current_ma=500.0)  # no part of it in the plot: nothing to put a point on
assert make_host(S.LOAD_LINE, load_line=off_plot).mode.menu_state() == MenuState(
    menus=ALL, can_draw=True, clear_load_line=True, mark_grid=True, close=True)


def graph(mode_id, **kw):
    entries = make_host(mode_id, **kw).mode.graph_menu_entries()
    return [e if e is None else (e.text, e.enabled, e.checked) for e in entries]


assert make_host(S.EMPTY).mode.graph_menu_entries() == []
assert graph(S.TEMPLATE, axes=None) == [
    (text.AXES_DEFINE, True, None), None, (limit_text("define", "power"), False, None),
            (limit_text("show", "power"), False, True), None,
    (limit_text("define", "voltage"), False, None), (limit_text("show", "voltage"), False, True), None,
    (limit_text("define", "current"), False, None), (limit_text("show", "current"), False, True)]
assert graph(S.TEMPLATE) == [
    (text.AXES_SHOW, True, True), None, (limit_text("define", "power"), True, None),
            (limit_text("show", "power"), False, True), None,
    (limit_text("define", "voltage"), True, None), (limit_text("show", "voltage"), False, True), None,
    (limit_text("define", "current"), True, None), (limit_text("show", "current"), False, True), None,
    (text.LABELS_ALL_BACKGROUNDS, True, None)]
assert graph(S.LOAD_LINE, limits=limits(power=2.0, hidden=("power",)), axes_visible=False) == [
    (text.AXES_SHOW, True, False), None, (limit_text("remove", "power"), True, None),
            (limit_text("show", "power"), True, False), None,
    (limit_text("define", "voltage"), True, None), (limit_text("show", "voltage"), False, True), None,
    (limit_text("define", "current"), True, None), (limit_text("show", "current"), False, True), None,
    (text.GRAPH_DATA_SHOW, False, True), (text.LABELS_ALL_BACKGROUNDS, True, None)]
print("menu states: ok")

# Graph > Change all labels background: a submenu with the three backgrounds
entry = [e for e in make_host(S.LOAD_LINE).mode.graph_menu_entries() if e and e.items][0]
assert entry.text == text.LABELS_ALL_BACKGROUNDS and entry.slot is None and entry.enabled
assert [e.text for e in entry.items] == [text.BACKGROUND_OPAQUE, text.BACKGROUND_TRANSLUCENT,
        text.BACKGROUND_TRANSPARENT]
h = make_host(S.LOAD_LINE, limits=limits(power=2.0))
h.show_message = lambda text: None
sub_entries = [e for e in h.mode.graph_menu_entries() if e and e.items][0].items
sub_entries[0].slot()
assert POWER.defined(h.doc).display.label.background.value == "opaque"
assert h.doc.axes.x_title.background.value == "opaque"
assert h.committed == [text.LABELS_MSG_BACKGROUNDS_SET.format(background="opaque")], h.committed
sub_entries[0].slot()  # nothing to change: no edit
assert len(h.committed) == 1
h = make_host(S.TEMPLATE)
h.shown = []
h.show_message = h.shown.append
h.mode.set_all_label_backgrounds(modes.Background.TRANSPARENT)  # (they are transparent already)
assert h.shown == [text.LABELS_MSG_BACKGROUNDS_ALREADY.format(background="transparent")] and h.committed == []
h = make_host(S.TEMPLATE, axes=None)
h.mode.set_all_label_backgrounds(modes.Background.OPAQUE)  # no axes: no labels
assert h.committed == []
assert not any(e and e.items for e in make_host(S.TEMPLATE, axes=None).mode.graph_menu_entries())  # (no submenu)

# ---------------------------------------------------------------- the title of a changed fresh image
h = make_host(title_name="g.png")
h.mode.document_modified()
assert h.doc.title_name == text.TITLE_UNTITLED_TEMPLATE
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
assert h.mode.hover(PF(50, 40)) == text.POINT_READING.format(volts=text.volts("200.0"),
        ma=text.milliamps("46.2")) and calls == ["near"]  # the hover circle, then the readout
assert h.mode.hover(PF(300, 300)) is None
h.mode.axis_tool.picking = True
calls.clear()
assert h.mode.hover(PF(50, 40)) is None and calls == ["near", "pick_hover"]  # picking: no readout
assert make_host(S.LOAD_LINE).mode.hover(PF(50, 40)) == text.POINT_READING.format(volts=text.volts("200.0"),
        ma=text.milliamps("46.2")) and calls == []
assert make_host(S.EMPTY).mode.hover(PF(50, 40)) is None
assert make_host(S.TEMPLATE, axes=None).mode.hover(PF(50, 40)) is None  # no axes yet
print("pointer: ok")


# ---------------------------------------------------------------- the right-click menu entries
FAR = (400.0, 400.0)  # a screen position away from everything on the graph


def texts(entries):
    return ["--" if e is None else e[0] for e in entries]


assert make_host(S.EMPTY).mode.context_menu_entries(FAR) == []
for mode_id in (S.TEMPLATE, S.LOAD_LINE):  # the general menu is exactly the Graph menu: same items, same state
    for kw in ({}, {"limits": limits(power=1.0, current=5.0, hidden=("current",)), "axes_visible": False},
               {"axes": None}):
        if mode_id is S.LOAD_LINE and kw.get("axes", True) is None:
            continue  # (Load Line mode always has axes)
        h = make_host(mode_id, **kw)
        general = [e and (e.text, e.enabled, e.checked) for e in h.mode.context_menu_entries(FAR)]
        assert general == [e and (e.text, e.enabled, e.checked) for e in h.mode.graph_menu_entries()], (mode_id, kw)
assert texts(make_host(S.TEMPLATE, axes=None).mode.context_menu_entries(FAR))[0] == text.AXES_DEFINE
GENERAL = texts(make_host(S.LOAD_LINE).mode.graph_menu_entries())
# on an axis point (Template mode): only the commands for that point, none of the general ones
h = make_host(limits=limits(power=1.0))
h.mode.axis_tool.axis_point_near = lambda pos: "x"
name = AXIS_POINT_NAMES["x"]
assert texts(h.mode.context_menu_entries(FAR)) == [f"Edit {name}", f"Select new {name}"]
h = make_host()
h.mode.axis_tool.picking = True
assert h.mode.context_menu_entries(FAR) == []
# on the load line (Load Line mode): set the operating point there, delete the line
line = LoadLine.constant_current(current_ma=50.0)
on_line = cal.to_image(volts=200, ma=50)
h = make_host(S.LOAD_LINE, load_line=line)
ON_LINE_MENU = [text.MENU_OPERATING_SET, text.MENU_GRID_MARK, text.MENU_LOAD_LINE_LABEL, text.MENU_DELETE_LOAD_LINE]
assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] + 3))) == ON_LINE_MENU
assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] + 30))) == GENERAL
assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] - 5))) == ON_LINE_MENU
assert len(h.mode.context_menu_entries((cal.ox - 20, on_line[1]))) > 1  # beyond the end of the drawn line
entries = h.mode.context_menu_entries((on_line[0], on_line[1] + 3))
entries[-1][1]()
assert h.doc.load_line is None and h.committed == [text.LOAD_LINE_MSG_DELETED]
assert texts(make_host(S.LOAD_LINE).mode.context_menu_entries((on_line[0], on_line[1]))) == GENERAL  # no line

# the load line is brighter while the pointer is on it (the same distance as for its right-click menu)
h = make_host(S.LOAD_LINE, load_line=line)
assert h.mode.load_line_highlighted() is False
h.mode.hover(PF(on_line[0], on_line[1] + 3))
assert h.mode.load_line_highlighted() is True and h.redraws == [True]
h.mode.hover(PF(on_line[0] + 10, on_line[1] + 4))  # still on it: no more redraws
assert h.redraws == [True]
h.mode.hover(PF(on_line[0], on_line[1] + 30))
assert h.mode.load_line_highlighted() is False and h.redraws == [True, False]
h.mode.hover(PF(on_line[0], on_line[1] - 2))
h.mode.pointer_left_viewport()  # leaving the view (not for a menu) puts it back
assert h.mode.load_line_highlighted() is False and h.redraws[-2:] == [True, False]
h.mode.hover(PF(on_line[0], on_line[1] + 3))
h.mode.clear_load_line()  # (the highlight goes with the line)
assert h.mode.load_line_highlighted() is False
h = make_host(S.LOAD_LINE)
h.mode.hover(PF(on_line[0], on_line[1]))  # no load line: nothing to highlight
assert h.redraws == [] and make_host(S.TEMPLATE).mode.load_line_highlighted() is False
print("context menu: ok")


# ---------------------------------------------------------------- label menus, limit menus, graph data
def labeled(mode_id=S.LOAD_LINE, **kw):
    h = make_host(mode_id, **kw)
    h.show_message = lambda text: None
    return h


# a label: hide it (not an axis title) and choose its background; the checked one is the current background
h = labeled(limits=limits(power=2.0))
h.label_under = limit_label("power")
entries = h.mode.context_menu_entries(FAR)  # the label wins over everything else under the pointer
assert texts(entries) == [text.LABEL_HIDE, text.LABEL_BACKGROUND]
background = entries[1]
assert background.slot is None and [(e.text, e.checked) for e in background.items] == [
    (text.BACKGROUND_OPAQUE, False), (text.BACKGROUND_TRANSLUCENT, False), (text.BACKGROUND_TRANSPARENT, True)]
background.items[0].slot()
assert POWER.defined(h.doc).display.label.background is Background.OPAQUE
assert h.committed == [text.LABEL_MSG_BACKGROUND.format(label="Max power curve label", background="opaque")], \
    h.committed
background.items[0].slot()  # already: nothing changes
assert len(h.committed) == 1
assert [(e.text, e.checked) for e in h.mode.context_menu_entries(FAR)[1].items][0] == (text.BACKGROUND_OPAQUE, True)
entries[0].slot()
assert POWER.visibility(h.doc) is Visibility.LABEL_HIDDEN and POWER.visible(h.doc)  # the curve stays
assert h.committed[-1] == "Max power curve label hidden."
h.mode.set_label_shown(ref=limit_label("power"), shown=False)  # already hidden: nothing
assert len(h.committed) == 2
h.label_under = X_TITLE_LABEL  # an axis title: background only (it is shown with the axes)
assert texts(h.mode.context_menu_entries(FAR)) == [text.LABEL_BACKGROUND]
h.mode.context_menu_entries(FAR)[0].items[1].slot()
assert h.doc.axes.x_title.background is Background.TRANSLUCENT
assert h.committed[-1] == text.LABEL_MSG_BACKGROUND.format(label=text.LABEL_NAME_X_TITLE, background="translucent")
h.mode.set_label_shown(ref=X_TITLE_LABEL, shown=False)
assert len(h.committed) == 3  # (it can't be hidden)
for mode_id in (S.TEMPLATE, S.LOAD_LINE):  # a label wins over an axis point too, and the menu is there in both modes
    h = labeled(mode_id)
    h.label_under = X_TITLE_LABEL
    if mode_id is S.TEMPLATE:
        h.mode.axis_tool.axis_point_near = lambda pos: "x"
    assert texts(h.mode.context_menu_entries(FAR)) == [text.LABEL_BACKGROUND]
h = labeled(S.TEMPLATE)
h.label_under = X_TITLE_LABEL
h.mode.axis_tool.picking = True
assert h.mode.context_menu_entries(FAR) == []  # not while picking
assert not h.mode.can_edit_labels()  # nor can a label be dragged then
h.mode.axis_tool.picking = False
assert h.mode.can_edit_labels()
assert not make_host(S.EMPTY).mode.can_edit_labels()

# the load line's label: shown / hidden with the load line's menu (and back); the label's own menu hides it
line = LoadLine.constant_current(current_ma=50.0)
h = labeled(load_line=line)
show_label = h.mode.context_menu_entries((on_line[0], on_line[1] + 3))[2]
assert (show_label.text, show_label.checked) == (text.MENU_LOAD_LINE_LABEL, True)
show_label.slot()
assert h.doc.load_line.label.shown is False and h.committed == ["Load line label hidden."]
assert h.mode.context_menu_entries((on_line[0], on_line[1] + 3))[2].checked is False
h.mode.context_menu_entries((on_line[0], on_line[1] + 3))[2].slot()
assert h.doc.load_line.label.shown is True and h.committed[-1] == "Load line label shown."
h.label_under = LOAD_LINE_LABEL
h.mode.context_menu_entries(FAR)[0].slot()
assert h.doc.load_line.label.shown is False
h.mode.context_menu_entries(FAR)[1].items[2].slot()  # (transparent already: nothing)
assert h.committed[-1] == "Load line label hidden." and len(h.committed) == 3

# limit curves and lines: the pointer on one gets its menu, after the labels, axis points and the load line
volts_line = cal.to_image(volts=200, ma=0)  # the max voltage line is vertical here
h = labeled(limits=limits(voltage=200.0, current=50.0))
on_voltage = (volts_line[0] + 2, 20.0)  # near the voltage line, away from the current line
entries = h.mode.context_menu_entries(on_voltage)
assert texts(entries) == [limit_text("hide", "voltage"), limit_text("show_label", "voltage"),
        limit_text("remove", "voltage")]
assert entries[1].checked is True
far_menu = h.mode.context_menu_entries((volts_line[0] + 12, 20.0))  # too far from the line: the general menu
assert [e.text if e else None for e in far_menu][:2] == [text.AXES_SHOW, None]
on_current = (30.0, cal.to_image(volts=0, ma=50)[1] - 2)
assert texts(h.mode.context_menu_entries(on_current)) == [
    limit_text("hide", "current"), limit_text("show_label", "current"), limit_text("remove", "current")]
entries[1].slot()  # hide the label only
assert VOLTAGE.visibility(h.doc) is Visibility.LABEL_HIDDEN and VOLTAGE.visible(h.doc)
assert h.committed == ["Max voltage line label hidden."], h.committed
assert h.mode.context_menu_entries(on_voltage)[1].checked is False
h.mode.context_menu_entries(on_voltage)[1].slot()
assert VOLTAGE.visibility(h.doc) is Visibility.SHOWN
h.mode.context_menu_entries(on_voltage)[0].slot()  # hide the line (and with it the label)
assert VOLTAGE.visibility(h.doc) is Visibility.HIDDEN and h.committed[-1] == "Max voltage line hidden."
assert texts(h.mode.context_menu_entries(on_voltage))[0] == text.AXES_SHOW  # a hidden line isn't there to click
h.mode.toggle_limit_visible(VOLTAGE)  # shown again with its label
assert VOLTAGE.visibility(h.doc) is Visibility.SHOWN
h.mode.context_menu_entries(on_current)[2].slot()
assert CURRENT.value(h.doc) is None and h.committed[-1] == "Max current line removed."
# the load line wins over a limit line under the same pointer; limits in Template mode work too
h = labeled(load_line=LoadLine.constant_current(current_ma=50.0), limits=limits(voltage=200.0))
assert texts(h.mode.context_menu_entries((volts_line[0], on_line[1] + 1))) == ON_LINE_MENU
h = labeled(S.TEMPLATE, limits=limits(voltage=200.0))
assert texts(h.mode.context_menu_entries(on_voltage))[0] == limit_text("hide", "voltage")
h.mode.axis_tool.axis_point_near = lambda pos: "x"  # an axis point wins over a limit line
assert texts(h.mode.context_menu_entries(on_voltage)) == [f"Edit {name}", f"Select new {name}"]
power_curve = cal.to_image(volts=200, ma=1000.0 * 5.0 / 200)  # the max power curve passes here
h = labeled(limits=limits(power=5.0))
assert texts(h.mode.context_menu_entries((power_curve[0], power_curve[1] + 2)))[0] == limit_text("hide", "power")

# the graph data label: Show graph data in the Graph menu (and so in the general menu), only in Load Line mode
h = labeled(load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0))
item = [e for e in h.mode.graph_menu_entries() if e and e.text == text.GRAPH_DATA_SHOW][0]
assert (item.enabled, item.checked) == (False, True)  # nothing to show yet
h.doc.load_line.operating_point_plate_V = h.doc.load_line.volts_at_ma(plate_mA=40.0)
item = [e for e in h.mode.context_menu_entries(FAR) if e and e.text == text.GRAPH_DATA_SHOW][0]
assert (item.enabled, item.checked) == (True, True)
item.slot()
assert h.doc.data_label.shown is False and h.committed == ["Graph data label hidden."]
item = [e for e in h.mode.graph_menu_entries() if e and e.text == text.GRAPH_DATA_SHOW][0]
assert (item.enabled, item.checked) == (True, False)
item.slot()
assert h.doc.data_label.shown is True and h.committed[-1] == "Graph data label shown."
h.label_under = DATA_LABEL
h.mode.context_menu_entries(FAR)[0].slot()  # its own menu hides it too
assert h.doc.data_label.shown is False
assert not [e for e in labeled(S.TEMPLATE).mode.graph_menu_entries() if e and e.text == text.GRAPH_DATA_SHOW]
print("label menus: ok")


# ---------------------------------------------------------------- moving to the Load Line mode
def entering(modified, answer, save_ok=True):
    h = make_host(modified=modified, title_name="g.png", base_template="/t.pcg_tmpl")
    asked = []
    modes.ask_save_template_first = lambda parent, name: asked.append(name) or answer

    def save():
        calls.append("save")
        if save_ok:
            h.doc.modified = False

    h.save = save
    return h, h.mode.start_load_line(), asked


h, ok, asked = entering(True, Btn.Save)
assert ok and asked and h.mode.mode_id == S.LOAD_LINE and h.doc.title_name == text.TITLE_UNTITLED and not h.doc.modified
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
assert POWER.value(h.doc) == 12.5 and POWER.visible(h.doc)
assert h.committed == [text.LIMIT_MSG_SET.format(description="Max power curve", value=text.watts(12.5))]
assert shown[0]["title"] == limit_text("define", "power") and shown[0]["positive"] is True
assert shown[0]["fields"] == [(text.LIMIT_POWER_FIELD, "")]
check = shown[0]["check"]  # the popup refuses values that would be completely off the graph
assert check([12.5]) is None and check([40.0]) is None and "off the graph" in check([41.0])
h, shown = define(S.LOAD_LINE, VOLTAGE, [250.0])  # the limits can be defined in Load Line mode too
assert VOLTAGE.value(h.doc) == 250.0 and h.committed == [text.LIMIT_MSG_SET.format(description="Max voltage line",
        value=text.volts(250))]
assert shown[0]["check"]([400.0]) is None and f"0 to 400 {text.UNIT_VOLT}" in shown[0]["check"]([401.0])
h, shown = define(S.LOAD_LINE, CURRENT, [60.0], limits=limits(current=10.0, hidden=("current",)))  # shows again
assert CURRENT.value(h.doc) == 60.0 and CURRENT.visible(h.doc)
assert h.committed == [text.LIMIT_MSG_SET.format(description="Max current line", value=text.milliamps(60))]
assert shown[0]["check"]([100.0]) is None and shown[0]["check"]([-1.0]) is not None
h, shown = define(S.TEMPLATE, POWER, None)  # cancelled
assert POWER.value(h.doc) is None and h.committed == []
h, shown = define(S.TEMPLATE, POWER, [1.0], axes=None)  # no axes: no popup
assert shown == [] and POWER.value(h.doc) is None
h, shown = define(S.EMPTY, POWER, [1.0])
assert shown == [] and POWER.value(h.doc) is None and h.committed == []

h = make_host(S.LOAD_LINE, limits=limits(power=2.0, voltage=100.0))
h.mode.toggle_limit_visible(POWER)
assert not POWER.visible(h.doc) and h.committed[-1] == "Max power curve hidden."
h.mode.toggle_limit_visible(POWER)
assert POWER.visible(h.doc) and h.committed[-1] == "Max power curve shown."
h.mode.toggle_limit_visible(CURRENT)  # not defined: nothing
assert CURRENT.visible(h.doc) and len(h.committed) == 2
VOLTAGE.toggle_visible(h.doc)
h.mode.remove_limit(VOLTAGE)
assert VOLTAGE.value(h.doc) is None and VOLTAGE.visible(h.doc) and h.committed[-1] == "Max voltage line removed."
h.mode.remove_limit(CURRENT)  # not defined: nothing
assert len(h.committed) == 3
h.mode.toggle_axes_visible()
assert not h.doc.axes.visible
h = make_host(S.LOAD_LINE)  # the axes can't be defined once the template is opened
h.mode.start_define_axes()
assert h.committed == [] and calls == []
for limit in ELECTRICAL_LIMITS:  # the Empty mode ignores every command
    e = make_host(S.EMPTY).mode
    e.remove_limit(limit)
    e.toggle_limit_visible(limit)
print("commands: ok")
print("ALL OK")
