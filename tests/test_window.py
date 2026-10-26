"""Tests of MainWindow's own logic (pcg/main_window.py) with the Qt parts faked: modes, saving and
opening, the window title, the load line commands, the right-click menu and the pointer readout."""
import json
import os
import tempfile
import types
from dataclasses import replace

from helpers import limits, limit_text
from qt_stubs import MSGS, FakeImage, PF, QFileDialog, QMessageBox

import pcg.main_window as mw
from pcg import STR
from pcg.axis_calibration import AxisCalibration as AC
from pcg.load_line_model import LoadLine
from pcg.document import Document
from pcg.filekinds import GRAPH_FILE, IMAGE_FILE, TEMPLATE_FILE
import pcg.modes as modes
from pcg.electrical_limits import CURRENT, POWER, VOLTAGE
from pcg.modes import mode_for
from pcg.mode_id import ModeId

S = ModeId
Btn = QMessageBox.StandardButton
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
tmp = tempfile.mkdtemp()


class Fakes:
    """What the window's collaborators were asked to do."""


def make_window(mode_id=S.TEMPLATE, axes=cal, **doc_kw):
    w = mw.MainWindow.__new__(mw.MainWindow)
    f = w.f = Fakes()
    f.status, f.titles, f.menu_updates, f.recent, f.redraws, f.calls = [], [], [], [], [], []
    w.doc = Document(axes=axes, **doc_kw)
    w.image = None if mode_id == S.EMPTY else FakeImage(450, 450)
    w.image_item = None
    w._menu_open = False
    w.statusBar = lambda: types.SimpleNamespace(showMessage=f.status.append)
    w.setWindowTitle = f.titles.append
    w.menus = types.SimpleNamespace(
        update=lambda **k: f.menu_updates.append(k), rebuild_recent=lambda paths: None)
    w.recent = types.SimpleNamespace(
        add=f.recent.append, remove=lambda p: f.calls.append(("forget", p)), clear=lambda: None)
    f.axis_tool = types.SimpleNamespace(
        picking=False, near_point=None,
        cancel=lambda message: f.calls.append(("cancel", message)),
        set_near=lambda which: f.calls.append(("near", which)),
        update_near=lambda pt: None)
    w.overlay = types.SimpleNamespace(
        forget=lambda: f.calls.append("forget"), redraw=lambda **k: f.redraws.append(k), label_at=lambda pt: None)
    f.readouts, f.prompts = [], []  # what the side panel was asked to show (readout; instructions, "" = nothing)
    w.side_panel = types.SimpleNamespace(
        set_readout=f.readouts.append, show_prompt=f.prompts.append, clear_prompt=lambda: f.prompts.append(""))
    w.scene = types.SimpleNamespace(clear=lambda: None, setSceneRect=lambda r: None)
    w.view = types.SimpleNamespace(
        hide_tip=lambda: f.calls.append("hide_tip"),
        show_tip=lambda **k: f.calls.append(("tip", k["text"])),
        viewport_point=lambda x, y: (x, y), viewport_point_of_global=lambda pos: (-1000, -1000),
        scene_point_of_global=lambda pos: (-1000, -1000))
    w._set_image = lambda img: f.calls.append(("set_image", w.doc.title_name))
    w.mode = mode_for(mode_id, w)
    if hasattr(w.mode, "axis_tool"):
        w.mode.axis_tool = f.axis_tool  # the template mode's tool, replaced by a fake
    return w


# ================================================================ title and modified flag
w = make_window(S.EMPTY, axes=None)
w._update_title()
assert w.f.titles[-1] == STR.APP_NAME
w = make_window(axes=None, title_name="g.png")
w._update_title()
assert w.f.titles[-1] == "Plate Curve Grapher — g.png"
w.set_modified(True)  # a change to a freshly imported image: from now on an unsaved template
assert w.f.titles[-1] == "Plate Curve Grapher — (Untitled template) (modified)", w.f.titles
assert w.f.menu_updates and "graph" in w.f.menu_updates[-1]["menu_state"].menus
w.doc.file_paths["template"] = "/x.pcg_tmpl"
w.doc.title_name = "x.pcg_tmpl"
w.set_modified(True)
assert w.doc.title_name == "x.pcg_tmpl"  # a saved template keeps its name
w.commit(message="hello")
assert w.f.redraws and w.f.status[-1] == "hello" and w.doc.modified
print("title: ok")

# ================================================================ what can be saved
for mode_id, axes, modified, can_as, can in [
    (S.EMPTY, None, True, False, False), (S.TEMPLATE, None, True, False, False),
    (S.TEMPLATE, cal, False, True, False), (S.TEMPLATE, cal, True, True, True),
    (S.LOAD_LINE, cal, False, True, False), (S.LOAD_LINE, cal, True, True, True)]:
    w = make_window(mode_id, axes, modified=modified)
    assert (w._can_save_as(), w._can_save()) == (can_as, can), (mode_id, axes, modified)
assert make_window(S.TEMPLATE)._save_kind() is TEMPLATE_FILE
assert make_window(S.LOAD_LINE)._save_kind() is GRAPH_FILE

# ================================================================ opening an image
img = os.path.join(tmp, "g.png")
open(img, "wb").write(b"fakeimage")
w = make_window(S.EMPTY, axes=None)
w._maybe_save = lambda: True
w.open_file(IMAGE_FILE, img)
assert w.mode_id == S.TEMPLATE and w.doc.title_name == "g.png" and w.doc.image_path == img
assert len(w.doc.image_sha256) == 64 and not w.doc.modified and w.doc.axes is None
assert w.f.recent == [img] and ("set_image", "g.png") in w.f.calls and w.f.status[-1].startswith("Image imported")
w = make_window(S.EMPTY, axes=None)  # an unreadable file: told so, nothing changes
MSGS.clear()
w.open_file(IMAGE_FILE, os.path.join(tmp, "missing.png"))
assert w.mode_id == S.EMPTY and MSGS and MSGS[0][0] == STR.IMPORT_FAILED_TITLE and w.f.recent == []
w = make_window(S.EMPTY, axes=None)  # cancelling the offer to save the file being replaced
w._maybe_save = lambda: False
w.open_file(IMAGE_FILE, img)
assert w.mode_id == S.EMPTY and w.doc.image_path == "" and w.f.recent == []
w = make_window(S.EMPTY, axes=None)  # no file name chosen in the dialog
QFileDialog.result = ""
w.open_file(IMAGE_FILE)
assert w.mode_id == S.EMPTY
w = make_window(S.TEMPLATE)  # a recent file that is gone
MSGS.clear()
w.open_recent(os.path.join(tmp, "gone.pcg"))
assert MSGS[0][0] == STR.MENU_OPEN_RECENT and w.f.calls[-1] == ("forget", os.path.join(tmp, "gone.pcg"))
print("open image: ok")

# ================================================================ opening saved files: titles
real_load = mw.load_saved_document
# a template starts an untitled load line graph; a load line graph keeps its own name
for kind, name, expected in [(TEMPLATE_FILE, "t.pcg_tmpl", STR.TITLE_UNTITLED), (GRAPH_FILE, "g.pcg", "g.pcg")]:
    w = make_window(S.EMPTY, axes=None)
    w._maybe_save = lambda: True
    mw.load_saved_document = lambda parent, kind, path, name=name: (
        Document(axes=cal, title_name=name, file_paths={kind.key: path}), FakeImage(450, 450))
    w._open_saved(kind, os.path.join(tmp, name))
    assert w.mode_id == S.LOAD_LINE and w.doc.title_name == expected, (kind, w.doc.title_name)
    assert ("set_image", expected) in w.f.calls and not w.doc.modified
    w._update_title()
    assert w.f.titles[-1] == f"Plate Curve Grapher — {expected}"
    if kind is TEMPLATE_FILE:  # Save asks for a .pcg name instead of overwriting the template
        assert w._save_kind() is GRAPH_FILE and GRAPH_FILE.key not in w.doc.file_paths
mw.load_saved_document = real_load
print("open saved: ok")

# ================================================================ saving
w = make_window(S.TEMPLATE, title_name="g.png", image_path="/x", image_sha256="a", modified=True)
dialog = {"path": None, "asked": []}
mw.ask_save_path = lambda parent, kind, default: dialog["asked"].append((kind.key, default)) or dialog["path"]
w.save()  # an untitled document asks for a name; cancelled
assert dialog["asked"] == [("template", "")] and w.doc.modified and not os.path.exists(os.path.join(tmp, "t1.pcg_tmpl"))
dialog["path"] = os.path.join(tmp, "t1.pcg_tmpl")
w.save()
data = json.load(open(dialog["path"]))
assert data["format"] == TEMPLATE_FILE.format and data["image_path"] == "/x"
assert (w.doc.title_name, w.doc.modified, w.doc.file_paths["template"]) == ("t1.pcg_tmpl", False, dialog["path"])
assert w.doc.base_template == dialog["path"] and w.f.recent[-1] == dialog["path"]
assert w.f.status[-1] == "Saved: " + dialog["path"]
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
w2 = make_window(S.TEMPLATE, axes=None, modified=True)  # a template needs its axes
w2.save_as()
assert len(dialog["asked"]) == before + 1  # only the cancelled one above; none for w2
w3 = make_window(S.LOAD_LINE, modified=True, image_path="/x", image_sha256="a",
                 load_line=LoadLine.constant_current(current_ma=3.0))
dialog["path"] = os.path.join(tmp, "g1.pcg")
w3.save()
assert json.load(open(dialog["path"]))["format"] == GRAPH_FILE.format and "graph" in w3.doc.file_paths
real_write_document = mw.write_document
mw.write_document = lambda parent, doc, kind, path: False  # a failed write changes nothing
w4 = make_window(S.TEMPLATE, modified=True)
dialog["path"] = os.path.join(tmp, "nope.pcg_tmpl")
w4.save()
assert w4.doc.modified and w4.doc.file_paths == {} and w4.f.recent == []
print("save: ok")

# ================================================================ unsaved changes
w = make_window(S.TEMPLATE, modified=False)
assert w._maybe_save() is True
w = make_window(S.TEMPLATE, modified=True)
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

# a load line graph without a load line is not saved: the user is told, nothing is written or asked
MSGS.clear()
w5 = make_window(S.LOAD_LINE, modified=True, image_path="/x", image_sha256="a")
dialog["asked"].clear()
dialog["path"] = os.path.join(tmp, "noline.pcg")
mw.write_document = real_write_document
for command in (w5.save, w5.save_as):
    command()
    assert MSGS[-1][0] == STR.CANNOT_SAVE_TITLE and "DC load line" in MSGS[-1][1], MSGS
assert len(MSGS) == 2 and dialog["asked"] == [] and not os.path.exists(dialog["path"])
assert w5.doc.modified and w5.doc.file_paths == {}
w5.doc.file_paths["graph"] = dialog["path"]  # (a name already chosen makes no difference)
w5.save()
assert len(MSGS) == 3 and not os.path.exists(dialog["path"])
w5.doc.load_line = LoadLine.constant_current(current_ma=3.0)  # with a line it saves
w5.save()
assert len(MSGS) == 3 and os.path.exists(dialog["path"]) and not w5.doc.modified
# closing with unsaved changes offers only discard / cancel, without the extra popup
w6 = make_window(S.LOAD_LINE, modified=True)
asked_texts = []
QMessageBox.question = staticmethod(lambda parent, title, text, *a, **k: asked_texts.append(text) or Btn.Cancel)
assert w6._maybe_save() is False
assert asked_texts[-1].endswith("can't be saved without a DC load line.\nDiscard your changes?"), asked_texts
QMessageBox.question = staticmethod(lambda *a, **k: Btn.Discard)
assert w6._maybe_save() is True
print("unsaved changes: ok")

# ================================================================ close
w = make_window(S.TEMPLATE, modified=False, title_name="g.png")
w._maybe_save = lambda: True
w.close_file()
assert w.mode_id == S.EMPTY and w.doc == Document() and w.image is None and w.f.status[-1] == STR.MSG_EMPTY
assert ("cancel", None) in w.f.calls and "forget" in w.f.calls
w = make_window(S.EMPTY, axes=None)
w.close_file()  # nothing open: nothing happens
assert w.f.status == []
w = make_window(S.TEMPLATE)
w._maybe_save = lambda: False
w.close_file()
assert w.mode_id == S.TEMPLATE
print("close: ok")

# ================================================================ electrical limits and visibility
answers = [[12.5]]
modes.ask_numbers = lambda **k: answers[0]
w = make_window(S.TEMPLATE)
w.define_limit(POWER)
assert POWER.value(w.doc) == 12.5 and w.f.status[-1] == STR.LIMIT_MSG_SET.format(description="Max power curve",
        value=STR.watts(12.5))
w.toggle_limit_visible(POWER)
assert not POWER.visible(w.doc) and w.f.status[-1] == "Max power curve hidden."
w.toggle_axes_visible()
assert not w.doc.axes.visible and w.f.status[-1] == STR.AXES_MSG_HIDDEN
w.remove_limit(POWER)
assert POWER.value(w.doc) is None and POWER.visible(w.doc)
w = make_window(S.LOAD_LINE)  # the same commands in Load Line mode
answers[0] = [150.0]
w.define_limit(VOLTAGE)
assert VOLTAGE.value(w.doc) == 150.0 and w.f.status[-1] == STR.LIMIT_MSG_SET.format(description="Max voltage line",
        value=STR.volts(150))
answers[0] = [20.0]
w.define_limit(CURRENT)
assert CURRENT.value(w.doc) == 20.0 and w.doc.modified
w.remove_limit(VOLTAGE)
assert VOLTAGE.value(w.doc) is None and CURRENT.value(w.doc) == 20.0
w = make_window(S.EMPTY, axes=None)
w.define_limit(POWER)
w.remove_limit(POWER)
assert POWER.value(w.doc) is None and w.f.status == []
print("electrical limits: ok")


# ================================================================ right-click menu
class Menu:
    last = None

    def __init__(self, parent=None): self.items = []; Menu.last = self
    def addSeparator(self): self.items.append("--")
    def isEmpty(self): return not self.items
    def exec(self, pos): pass


mw.QMenu = Menu
mw.add_entries = lambda parent, menu, entries: menu.items.extend("--" if e is None else e.text for e in entries)
clicked = [(0.0, 0.0)]
tool_calls = []


def menu(mode_id, axes, pw=False, at=(200, 200), axes_visible=True, power_visible=True, picking=False):
    w = make_window(mode_id, axes)
    w.doc.limits = limits(power=1.0 if pw else None, hidden=() if power_visible else ("power",))
    if axes is not None:
        w.doc.axes = replace(axes, visible=axes_visible)
    w.f.axis_tool.picking = picking
    near = None
    if axes is not None:
        from pcg.axis_calibration import nearest_axis_point
        near = nearest_axis_point(points=axes.axis_points(), x=at[0], y=at[1], radius=24.5)
    w.f.axis_tool.axis_point_near = lambda pos: near
    Menu.last = None
    w._show_context_menu("pos")
    return Menu.last.items if Menu.last else None


level = AC(ox=50, oy=400, angle=0, x_len=300, y_len=350, x0=0, y0=0, x1=300, y1=50)
GENERAL = [
    STR.AXES_SHOW, "--", limit_text("define", "power"), limit_text("show", "power"), "--",
            limit_text("define", "voltage"), limit_text("show", "voltage"),
    "--", limit_text("define", "current"), limit_text("show", "current"), "--", STR.LABELS_ALL_BACKGROUNDS]
# (without axes there is nothing to label)
assert menu(S.TEMPLATE, None)[0] == STR.AXES_DEFINE and len(menu(S.TEMPLATE, None)) == len(GENERAL) - 2
assert menu(S.TEMPLATE, level) == GENERAL
assert menu(S.TEMPLATE, level, pw=True)[:4] == [STR.AXES_SHOW, "--", limit_text("remove", "power"),
        limit_text("show", "power")]
assert menu(S.TEMPLATE, level, axes_visible=False, power_visible=False,
        pw=True)[0] == STR.AXES_SHOW  # (checked or not)
# on an axis point: only the commands for that point
assert menu(S.TEMPLATE, level, at=(60, 395)) == [STR.AXIS_EDIT.format(name=STR.AXIS_POINT_ORIGIN),
        STR.AXIS_SELECT_NEW.format(name=STR.AXIS_POINT_ORIGIN)]
assert menu(S.TEMPLATE, level, at=(340, 420), axes_visible=False) == [
    STR.AXIS_EDIT.format(name=STR.AXIS_POINT_X), STR.AXIS_SELECT_NEW.format(name=STR.AXIS_POINT_X)]
assert menu(S.TEMPLATE, level, at=(45, 60)) == [STR.AXIS_EDIT.format(name=STR.AXIS_POINT_Y),
        STR.AXIS_SELECT_NEW.format(name=STR.AXIS_POINT_Y)]
assert menu(S.TEMPLATE, level, at=(100, 395)) == GENERAL  # beyond the circle's radius
# Load Line mode has no axis point menu: on a point it is the general menu
assert menu(S.LOAD_LINE, level, pw=True, at=(60, 395))[:4] == [
    STR.AXES_SHOW, "--", limit_text("remove", "power"), limit_text("show", "power")]
assert menu(S.EMPTY, level) is None
assert menu(S.TEMPLATE, level, picking=True) is None  # not while picking
for st in (S.TEMPLATE, S.LOAD_LINE):  # nothing ever offers to remove the axes
    for at in ((200, 200), (60, 395)):
        items = menu(st, level, pw=True, at=at) or []
        assert not any("emove axes" in i or "elete" in i for i in items), items
print("context menu: ok")

# ================================================================ pointer
w = make_window(S.TEMPLATE, cal)
w._menu_open = True  # the pointer "leaves" the view while a context menu is open: keep the circle
w._on_left_viewport()
assert ("near", None) not in w.f.calls
w._menu_open = False
w._on_left_viewport()
assert ("near", None) in w.f.calls
w.f.axis_tool.picking = True  # while picking: the tool handles it, no readout
picked = []
w.f.axis_tool.on_pick_hover = lambda pt: picked.append(pt)
w._on_hover(PF(100, 200), None)
assert picked and "hide_tip" in w.f.calls
w.f.axis_tool.picking = False
w.f.calls.clear()
w._on_hover(PF(50, 40), "vp")  # inside the plot: V / I readout
reading = STR.POINT_READING.format(volts=STR.volts("200.0"), ma=STR.milliamps("46.2"))
assert w.f.calls == [("tip", reading)], w.f.calls
w.f.calls.clear()
w._on_hover(PF(300, 300), "vp")  # outside the plot
assert w.f.calls == ["hide_tip"]
assert w.mode._voltage_current_tooltip_text(PF(50, 40)) == STR.POINT_READING.format(volts=STR.volts("200.0"),
        ma=STR.milliamps("46.2"))
assert w.mode._voltage_current_tooltip_text(PF(300, 300)) is None
assert make_window(S.TEMPLATE, axes=None).mode._voltage_current_tooltip_text(PF(50, 40)) is None  # no axes yet
print("pointer: ok")

# ================================================================ the side panel: data readout and instructions
line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
w = make_window(S.LOAD_LINE, cal, load_line=line)
w.redraw_overlays()
load_line_lines = "\n".join([STR.READOUT_RESISTOR_RA.format(ra=STR.kilohms(2)),
                             STR.READOUT_RESISTOR_B_PLUS.format(b_plus=STR.volts(300))])
assert w.f.readouts[-1] == load_line_lines  # no operating point yet: the line's values only
line.operating_point_plate_V = 200.0
w.redraw_overlays()
assert w.f.readouts[-1] == load_line_lines + "\n\n" + line.readout_text(cal, 200.0)
w.doc.load_line = None
w.redraw_overlays()
assert w.f.readouts[-1] is None  # the line is gone, so is everything about it
w.show_prompt(STR.OPERATING_PICK_PROMPT)  # a prompt goes to the instructions, never to the status line
assert w.f.prompts[-1] == STR.OPERATING_PICK_PROMPT and STR.OPERATING_PICK_PROMPT not in w.f.status
w.show_status_message(STR.NO_CHANGE)  # a message goes to the status line, and leaves the prompt alone
assert w.f.status[-1] == STR.NO_CHANGE and w.f.prompts[-1] == STR.OPERATING_PICK_PROMPT
w.commit(message=STR.NO_CHANGE)  # an edit ends whatever was being asked
assert w.f.prompts[-1] == "" and w.f.status[-1] == STR.NO_CHANGE
w.show_prompt(STR.OPERATING_PICK_PROMPT)
w.set_mode(S.TEMPLATE)  # leaving a mode ends it too
assert w.f.prompts[-1] == ""
print("side panel: ok")
print("ALL OK")
