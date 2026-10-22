"""Tests of MainWindow's own logic (pcg/main_window.py) with the Qt parts faked: states, saving and
opening, the window title, the load line commands, the right-click menu and the pointer readout."""
import json
import os
import tempfile
import types

from qt_stubs import MSGS, FakeImage, PF, QFileDialog, QMessageBox

import pcg.main_window as mw
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.filekinds import GRAPH_FILE, IMAGE_FILE, TEMPLATE_FILE
from pcg.state import State

S = State
Btn = QMessageBox.StandardButton
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
tmp = tempfile.mkdtemp()


class Fakes:
    """What the window's collaborators were asked to do."""


def make_window(state=S.TEMPLATE_EDIT, axes=cal, **doc_kw):
    w = mw.MainWindow.__new__(mw.MainWindow)
    f = w.f = Fakes()
    f.status, f.titles, f.menu_updates, f.recent, f.redraws, f.calls = [], [], [], [], [], []
    w.doc = Document(axes=axes, **doc_kw)
    w.state = state
    w.image = None if state == S.EMPTY else FakeImage(450, 450)
    w.image_item = None
    w._menu_open = False
    w.statusBar = lambda: types.SimpleNamespace(showMessage=f.status.append)
    w.setWindowTitle = f.titles.append
    w.menus = types.SimpleNamespace(
        update=lambda **k: f.menu_updates.append(k), rebuild_recent=lambda paths: None
    )
    w.recent = types.SimpleNamespace(add=f.recent.append, remove=lambda p: f.calls.append(("forget", p)), clear=lambda: None)
    w.axis_tool = types.SimpleNamespace(
        picking=False, near_point=None,
        cancel=lambda message: f.calls.append(("cancel", message)),
        set_near=lambda which: f.calls.append(("near", which)),
        update_near=lambda pt: None,
    )
    w.overlay = types.SimpleNamespace(
        forget=lambda: f.calls.append("forget"), redraw=lambda **k: f.redraws.append(k)
    )
    w.scene = types.SimpleNamespace(clear=lambda: None, setSceneRect=lambda r: None)
    w.view = types.SimpleNamespace(hide_tip=lambda: f.calls.append("hide_tip"), show_tip=lambda **k: f.calls.append(("tip", k["text"])))
    w._set_image = lambda img: f.calls.append(("set_image", w.doc.title_name))
    return w


# ================================================================ title and modified flag
w = make_window(S.EMPTY, axes=None)
w._update_title()
assert w.f.titles[-1] == "Plate Curve Grapher"
w = make_window(axes=None, title_name="g.png")
w._update_title()
assert w.f.titles[-1] == "Plate Curve Grapher — g.png"
w._set_modified(True)  # a change to a freshly imported image: from now on an unsaved template
assert w.f.titles[-1] == "Plate Curve Grapher — (Untitled template) (modified)", w.f.titles
assert w.f.menu_updates and w.f.menu_updates[-1]["state"] == S.TEMPLATE_EDIT
w.doc.file_paths["template"] = "/x.pcg_tmpl"
w.doc.title_name = "x.pcg_tmpl"
w._set_modified(True)
assert w.doc.title_name == "x.pcg_tmpl"  # a saved template keeps its name
w.commit(message="hello")
assert w.f.redraws and w.f.status[-1] == "hello" and w.doc.modified
print("title: ok")

# ================================================================ what can be saved
for state, axes, modified, can_as, can in [
    (S.EMPTY, None, True, False, False), (S.TEMPLATE_EDIT, None, True, False, False),
    (S.TEMPLATE_EDIT, cal, False, True, False), (S.TEMPLATE_EDIT, cal, True, True, True),
    (S.LOAD_LINE_EDIT, cal, False, True, False), (S.LOAD_LINE_EDIT, cal, True, True, True),
]:
    w = make_window(state, axes, modified=modified)
    assert (w._can_save_as(), w._can_save()) == (can_as, can), (state, axes, modified)
assert make_window(S.TEMPLATE_EDIT)._save_kind() is TEMPLATE_FILE
assert make_window(S.LOAD_LINE_EDIT)._save_kind() is GRAPH_FILE

# ================================================================ opening an image
img = os.path.join(tmp, "g.png")
open(img, "wb").write(b"fakeimage")
w = make_window(S.EMPTY, axes=None)
w._maybe_save = lambda: True
w.open_file(IMAGE_FILE, img)
assert w.state == S.TEMPLATE_EDIT and w.doc.title_name == "g.png" and w.doc.image_path == img
assert len(w.doc.image_sha256) == 64 and not w.doc.modified and w.doc.axes is None
assert w.f.recent == [img] and ("set_image", "g.png") in w.f.calls and w.f.status[-1].startswith("Image imported")
w = make_window(S.EMPTY, axes=None)  # an unreadable file: told so, nothing changes
MSGS.clear()
w.open_file(IMAGE_FILE, os.path.join(tmp, "missing.png"))
assert w.state == S.EMPTY and MSGS and MSGS[0][0] == "Import failed" and w.f.recent == []
w = make_window(S.EMPTY, axes=None)  # cancelling the offer to save the file being replaced
w._maybe_save = lambda: False
w.open_file(IMAGE_FILE, img)
assert w.state == S.EMPTY and w.doc.image_path == "" and w.f.recent == []
w = make_window(S.EMPTY, axes=None)  # no file name chosen in the dialog
QFileDialog.result = ""
w.open_file(IMAGE_FILE)
assert w.state == S.EMPTY
w = make_window(S.TEMPLATE_EDIT)  # a recent file that is gone
MSGS.clear()
w.open_recent(os.path.join(tmp, "gone.pcg"))
assert MSGS[0][0] == "Open Recent" and w.f.calls[-1] == ("forget", os.path.join(tmp, "gone.pcg"))
print("open image: ok")

# ================================================================ opening saved files: titles
real_load = mw.load_saved_document
for kind, name, expected in [
    (TEMPLATE_FILE, "t.pcg_tmpl", mw.UNTITLED_GRAPH),  # a template starts an untitled load line graph
    (GRAPH_FILE, "g.pcg", "g.pcg"),  # a load line graph keeps its own name
]:
    w = make_window(S.EMPTY, axes=None)
    w._maybe_save = lambda: True
    mw.load_saved_document = lambda parent, kind, path, name=name: (
        Document(axes=cal, title_name=name, file_paths={kind.key: path}), FakeImage(450, 450))
    w._open_saved(kind, os.path.join(tmp, name))
    assert w.state == S.LOAD_LINE_EDIT and w.doc.title_name == expected, (kind, w.doc.title_name)
    assert ("set_image", expected) in w.f.calls and not w.doc.modified
    w._update_title()
    assert w.f.titles[-1] == f"Plate Curve Grapher — {expected}"
    if kind is TEMPLATE_FILE:  # Save asks for a .pcg name instead of overwriting the template
        assert w._save_kind() is GRAPH_FILE and GRAPH_FILE.key not in w.doc.file_paths
mw.load_saved_document = real_load
print("open saved: ok")

# ================================================================ saving
w = make_window(S.TEMPLATE_EDIT, title_name="g.png", image_path="/x", image_sha256="a", modified=True)
dialog = {"path": None, "asked": []}
mw.ask_save_path = lambda parent, kind, default: dialog["asked"].append((kind.key, default)) or dialog["path"]
w.save()  # an untitled document asks for a name; cancelled
assert dialog["asked"] == [("template", "")] and w.doc.modified and not os.path.exists(os.path.join(tmp, "t1.pcg_tmpl"))
dialog["path"] = os.path.join(tmp, "t1.pcg_tmpl")
w.save()
data = json.load(open(dialog["path"]))
assert data["format"] == TEMPLATE_FILE.format and data["image_path"] == "/x"
assert (w.doc.title_name, w.doc.modified, w.doc.file_paths["template"]) == ("t1.pcg_tmpl", False, dialog["path"])
assert w.doc.base_template == dialog["path"] and w.f.recent[-1] == dialog["path"] and w.f.status[-1] == "Saved: " + dialog["path"]
w.doc.modified = True
n = len(dialog["asked"])
w.save()  # it has a name now: no dialog
assert len(dialog["asked"]) == n and not w.doc.modified
w.save()  # unmodified: nothing to do
w.save_as()  # Save As offers the name it has
assert dialog["asked"][-1] == ("template", dialog["path"])
dialog["path"] = os.path.join(tmp, "t2.pcg_tmpl")
w.save_as()
assert w.doc.file_paths["template"] == dialog["path"] and os.path.exists(dialog["path"])
dialog["path"] = None
before = len(dialog["asked"])
w.save_as()  # cancelled: nothing changes
assert w.doc.file_paths["template"].endswith("t2.pcg_tmpl")
w2 = make_window(S.TEMPLATE_EDIT, axes=None, modified=True)  # a template needs its axes
w2.save_as()
assert len(dialog["asked"]) == before + 1  # only the cancelled one above; none for w2
w3 = make_window(S.LOAD_LINE_EDIT, modified=True, image_path="/x", image_sha256="a", load_line={"kind": "current", "current_ma": 3.0})
dialog["path"] = os.path.join(tmp, "g1.pcg")
w3.save()
assert json.load(open(dialog["path"]))["format"] == GRAPH_FILE.format and "graph" in w3.doc.file_paths
mw.write_document = lambda parent, doc, kind, path: False  # a failed write changes nothing
w4 = make_window(S.TEMPLATE_EDIT, modified=True)
dialog["path"] = os.path.join(tmp, "nope.pcg_tmpl")
w4.save()
assert w4.doc.modified and w4.doc.file_paths == {} and w4.f.recent == []
print("save: ok")

# ================================================================ unsaved changes
w = make_window(S.TEMPLATE_EDIT, modified=False)
assert w._maybe_save() is True
w = make_window(S.TEMPLATE_EDIT, axes=None, modified=True)  # can't be saved: discard or cancel only
for answer, result in ((Btn.Discard, True), (Btn.Cancel, False)):
    QMessageBox.question = staticmethod(lambda *a, **k: answer)
    assert w._maybe_save() is result
w = make_window(S.TEMPLATE_EDIT, modified=True)
QMessageBox.question = staticmethod(lambda *a, **k: Btn.Cancel)
assert w._maybe_save() is False
QMessageBox.question = staticmethod(lambda *a, **k: Btn.Discard)
assert w._maybe_save() is True
QMessageBox.question = staticmethod(lambda *a, **k: Btn.Save)
w.save = lambda: setattr(w.doc, "modified", False)
assert w._maybe_save() is True  # saved
w.doc.modified = True
w.save = lambda: None
assert w._maybe_save() is False  # the save was cancelled or failed
print("unsaved changes: ok")

# ================================================================ close
w = make_window(S.TEMPLATE_EDIT, modified=False, title_name="g.png")
w._maybe_save = lambda: True
w.close_file()
assert w.state == S.EMPTY and w.doc == Document() and w.image is None and w.f.status[-1] == mw.EMPTY_MESSAGE
assert ("cancel", None) in w.f.calls and "forget" in w.f.calls
w = make_window(S.EMPTY, axes=None)
w.close_file()  # nothing open: nothing happens
assert w.f.status == []
w = make_window(S.TEMPLATE_EDIT)
w._maybe_save = lambda: False
w.close_file()
assert w.state == S.TEMPLATE_EDIT
print("close: ok")

# ================================================================ load lines
def entering(modified, answer, save_ok=True):
    w = make_window(S.TEMPLATE_EDIT, modified=modified, title_name="g.png", base_template="/t.pcg_tmpl")
    asked = []
    QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a[1]) or answer)

    def save():
        w.f.calls.append("save")
        if save_ok:
            w.doc.modified = False

    w.save = save
    return w, w._enter_load_line_edit(), asked


w, ok, asked = entering(True, Btn.Save)
assert ok and asked and w.state == S.LOAD_LINE_EDIT and w.doc.title_name == mw.UNTITLED_GRAPH and not w.doc.modified
w, ok, asked = entering(True, Btn.Save, save_ok=False)
assert not ok and w.state == S.TEMPLATE_EDIT and w.doc.title_name == "g.png"
w, ok, asked = entering(True, Btn.Discard)  # the unsaved template changes are carried into the graph
assert ok and w.state == S.LOAD_LINE_EDIT and w.doc.modified and w.doc.base_template is None
w, ok, asked = entering(True, Btn.Cancel)
assert not ok and w.state == S.TEMPLATE_EDIT and w.doc.modified
w, ok, asked = entering(False, Btn.Cancel)  # nothing to save: no question
assert ok and not asked and w.state == S.LOAD_LINE_EDIT and not w.doc.modified
w = make_window(S.TEMPLATE_EDIT, axes=None)
assert w._enter_load_line_edit() is False  # drawing needs axes
assert make_window(S.EMPTY, axes=None)._enter_load_line_edit() is False

w = make_window(S.TEMPLATE_EDIT)
w.save = lambda: None
mw.ask_numbers = lambda **k: [2.0, 300.0]
w.draw_resistor_load_line()
assert w.state == S.LOAD_LINE_EDIT and w.doc.load_line == {"kind": "resistor", "ra_kohm": 2.0, "b_plus_v": 300.0}
assert w.f.status[-1] == "DC load line drawn: Ra = 2 kΩ, B+ = 300 V." and w.doc.modified
mw.ask_numbers = lambda **k: [5.0]
w.draw_constant_current_load_line()
assert w.doc.load_line == {"kind": "current", "current_ma": 5.0} and w.f.status[-1] == "Constant current load line drawn at 5 mA."
w.clear_load_line()
assert w.doc.load_line is None and w.f.status[-1] == "DC load line cleared."
mw.ask_numbers = lambda **k: None  # cancelled: nothing is drawn
w.draw_constant_current_load_line()
assert w.doc.load_line is None
w = make_window(S.TEMPLATE_EDIT)
w.clear_load_line()  # only in LoadLineEdit
assert w.f.status == []
print("load lines: ok")

# ================================================================ max power curve and visibility
mw.ask_numbers = lambda **k: [12.5]
w = make_window(S.TEMPLATE_EDIT)
w.graph_max_power_curve()
assert w.doc.power_watts == 12.5 and w.f.status[-1] == "Max power curve set to 12.5 W."
w.toggle_power_visible()
assert not w.doc.power_visible and w.f.status[-1] == "Max power curve hidden."
w.toggle_axes_visible()
assert not w.doc.axes_visible and w.f.status[-1] == "Axes hidden."
w.clear_power_curves()
assert w.doc.power_watts is None and w.doc.power_visible
w = make_window(S.LOAD_LINE_EDIT)
w.graph_max_power_curve()
w.clear_power_curves()
assert w.doc.power_watts is None and w.f.status == []  # only in TemplateEdit
print("power curve: ok")

# ================================================================ right-click menu
class Menu:
    last = None

    def __init__(self, parent=None): self.items = []; Menu.last = self
    def addSeparator(self): self.items.append("--")
    def isEmpty(self): return not self.items
    def exec(self, pos): pass


mw.QMenu = Menu
mw.add_action = lambda parent, menu, text, slot, shortcut=None: menu.items.append(text)
clicked = [(0.0, 0.0)]
tool_calls = []


def menu(state, axes, pw=False, at=(200, 200), axes_visible=True, power_visible=True, picking=False):
    w = make_window(state, axes)
    w.doc.power_watts = 1.0 if pw else None
    w.doc.axes_visible, w.doc.power_visible = axes_visible, power_visible
    w.axis_tool.picking = picking
    near = None
    if axes is not None:
        from pcg.axis_calibration import nearest_axis_point
        near = nearest_axis_point(axes=axes, x=at[0], y=at[1], width=450, height=450)
    w.axis_tool.axis_point_near = lambda pos: near
    Menu.last = None
    w._show_context_menu("pos")
    return Menu.last.items if Menu.last else None


level = AC(ox=50, oy=400, angle=0, x_len=300, y_len=350, x0=0, y0=0, x1=300, y1=50)
assert menu(S.TEMPLATE_EDIT, None) == ["Define Axes"]
assert menu(S.TEMPLATE_EDIT, level) == ["Hide axes", "--", "--", "Graph max power curve"]
assert menu(S.TEMPLATE_EDIT, level, pw=True) == ["Hide axes", "Hide max power curve", "--", "--", "Remove max power curve"]
assert menu(S.TEMPLATE_EDIT, level, axes_visible=False, power_visible=False, pw=True)[:2] == ["Show axes", "Show max power curve"]
assert menu(S.TEMPLATE_EDIT, level, at=(60, 395)) == [
    "Hide axes", "--", "Edit origin", "Select new origin", "--", "Graph max power curve"]
assert menu(S.TEMPLATE_EDIT, level, at=(340, 420), axes_visible=False)[2:4] == [
    "Edit X axis reference point", "Select new X axis reference point"]
assert menu(S.TEMPLATE_EDIT, level, at=(45, 60))[2:4] == ["Edit Y axis reference point", "Select new Y axis reference point"]
assert menu(S.LOAD_LINE_EDIT, level, pw=True, at=(60, 395)) == ["Hide axes", "Hide max power curve"]  # not in load line editing
assert menu(S.LOAD_LINE_EDIT, None) == []  # nothing to offer: no menu is shown
assert menu(S.EMPTY, level) is None
assert menu(S.TEMPLATE_EDIT, level, picking=True) is None  # not while picking
for st in (S.TEMPLATE_EDIT, S.LOAD_LINE_EDIT):  # nothing ever offers to remove the axes
    for at in ((200, 200), (60, 395)):
        items = menu(st, level, pw=True, at=at) or []
        assert not any("emove axes" in i or "elete" in i for i in items), items
print("context menu: ok")

# ================================================================ pointer
w = make_window(S.TEMPLATE_EDIT, cal)
w._menu_open = True  # the pointer "leaves" the view while a context menu is open: keep the circle
w._on_left_viewport()
assert ("near", None) not in w.f.calls
w._menu_open = False
w._on_left_viewport()
assert ("near", None) in w.f.calls
w.axis_tool.picking = True  # while picking: the tool handles it, no readout
picked = []
w.axis_tool.on_pick_hover = lambda pt: picked.append(pt)
w._on_hover(PF(100, 200), None)
assert picked and "hide_tip" in w.f.calls
w.axis_tool.picking = False
w.f.calls.clear()
w._on_hover(PF(50, 40), "vp")  # inside the plot: V / I readout
assert w.f.calls == [("tip", "200.0 V,  46.2 mA")], w.f.calls
w.f.calls.clear()
w._on_hover(PF(300, 300), "vp")  # outside the plot
assert w.f.calls == ["hide_tip"]
print("pointer: ok")
print("ALL OK")
