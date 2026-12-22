#
#  test_files.py
#  Copyright (C) John Fetkovich 2026
#
#  This file is part of Plate Curve Grapher.
#
#  Plate Curve Grapher is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  Plate Curve Grapher is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with Plate Curve Grapher. If not, see <http://www.gnu.org/licenses/>.
#

"""Tests of the file functions (pcg/ui/files.py), the recent files list (pcg/ui/recent.py) and the menu
rules (pcg/ui/menus.py), with real files in a temporary folder and fake Qt."""
import json
import os
import tempfile
import types
from dataclasses import replace

from qt_stubs import MSGS, FakeImage, QFileDialog, QMessageBox

from helpers import limits

from pcg.ui.graph_labels import GraphLabels
from pcg.core.graph_type import GraphType
from pcg import strings as STR
import pcg.ui.files as files
import pcg.ui.menus as menus
import pcg.ui.recent as recent
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document, file_sha256
from pcg.core.electrical_limits import POWER
from pcg.core.filekinds import GRAPH_FILE, TEMPLATE_FILE
from pcg.core.load_line_model import GridTangent, LoadLine
from pcg.ui.menu_entry import MenuEntry
from pcg.ui.tools.modes import MenuState, mode_for
from pcg.core.mode_id import ModeId

Btn = QMessageBox.StandardButton
tmp = tempfile.mkdtemp()
import pcg.core.data_paths as data_paths  # noqa: E402

data_paths.APP_DIR = tmp  # (the default folders are made under the temporary folder, not in the project)
cal = AC(origin_x_px=10, origin_y_px=70, angle_deg=2.5, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)
png = os.path.join(tmp, "g.png")
open(png, "wb").write(b"fakeimage")


def last_msg():
    return MSGS[-1] if MSGS else None


# ================================================================ images
assert files.read_image_file(png).width() == 100  # (the fake reader gives a 100 x 80 image)


class NullImage(FakeImage):
    def isNull(self): return True


class BadReader:
    def __init__(self, path): pass
    def setAutoTransform(self, on): pass
    def read(self): return NullImage()
    def errorString(self): return "unsupported format"


good_reader = files.QImageReader
files.QImageReader = BadReader
try:
    files.read_image_file(png)
    raise AssertionError("an unreadable image was accepted")
except ValueError as exc:
    assert str(exc) == "unsupported format"
MSGS.clear()
assert files.load_image_document(parent=None, path=png) is None and last_msg()[0] == STR.IMPORT_FAILED_TITLE
files.QImageReader = good_reader
doc, img = files.load_image_document(parent=None, path=png)
assert (doc.image_path, doc.title_name, doc.image_sha256) == (png, "g.png", file_sha256(png)) and doc.axes is None
MSGS.clear()
assert files.load_image_document(parent=None, path=os.path.join(tmp, "none.png")) is None
assert last_msg()[0] == STR.IMPORT_FAILED_TITLE
print("images: ok")

# ================================================================ writing and the save dialog
d = Document(image_path=png, image_sha256=file_sha256(png), graph_type=GraphType.TRIODE,
    axes=cal, electrical_limits=limits(power=3.0))
out = os.path.join(tmp, "a.pcg_tmpl")
assert files.write_document(parent=None, doc=d, kind=TEMPLATE_FILE, path=out) is True
assert json.load(open(out)) == d.to_dict(TEMPLATE_FILE)
MSGS.clear()
assert files.write_document(parent=None, doc=d, kind=TEMPLATE_FILE, path=tmp) is False  # a folder
assert last_msg()[0] == STR.SAVE_FAILED_TITLE and "template" in last_msg()[1]
# RI#4: the save goes through a temporary file that replaces the file at the end; nothing of it is left, the file
# keeps its permissions, and a failed save leaves the old file as it was
assert not os.path.exists(out + files.TEMPORARY_SUFFIX)
os.chmod(out, 0o640)
assert files.write_document(parent=None, doc=d, kind=TEMPLATE_FILE, path=out) is True
assert os.stat(out).st_mode & 0o777 == 0o640
before = open(out).read()
broken = Document(image_path=png, image_sha256=file_sha256(png), axes=cal, electrical_limits=limits(power=float("inf")))
MSGS.clear()
assert files.write_document(parent=None, doc=broken, kind=TEMPLATE_FILE, path=out) is False  # RI#1: no Infinity
assert last_msg()[0] == STR.SAVE_FAILED_TITLE and open(out).read() == before
assert not os.path.exists(out + files.TEMPORARY_SUFFIX)

asked = []
QFileDialog.getSaveFileName = staticmethod(
    lambda parent, title, default, filt: asked.append((title, default, filt)) or (QFileDialog.result, ""))
QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a[2]) or QMessageBox.answer)
QFileDialog.result = ""
assert files.ask_save_path(parent=None, kind=TEMPLATE_FILE, default="d.pcg_tmpl") is None  # cancelled
assert asked == [(STR.DIALOG_SAVE_TEMPLATE, "d.pcg_tmpl", STR.KIND_TEMPLATE_FILTER)]
QFileDialog.result = os.path.join(tmp, "new")  # the extension is added; a new name needs no question
asked.clear()
assert files.ask_save_path(parent=None, kind=GRAPH_FILE, default="") == os.path.join(tmp, "new.pcg") and len(asked) == 1
assert asked[0][1] == data_paths.data_folder("graph") and os.path.isdir(asked[0][1]), "starts in data/graphs, made"
QFileDialog.result = os.path.join(tmp, "a")  # a.pcg_tmpl exists: asked before replacing
for answer, expected in ((Btn.No, None), (Btn.Yes, os.path.join(tmp, "a.pcg_tmpl"))):
    QMessageBox.answer = answer
    asked.clear()
    assert files.ask_save_path(parent=None, kind=TEMPLATE_FILE, default="") == expected and len(asked) == 2
QFileDialog.result = out  # entered with the extension: the dialog already asked about replacing
asked.clear()
assert files.ask_save_path(parent=None, kind=TEMPLATE_FILE, default="") == out and len(asked) == 1
print("write and save dialog: ok")


# ================================================================ reading templates and graphs
def load(kind, data=None, path=None, text=None):
    path = path or os.path.join(tmp, "x" + kind.ext)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text if text is not None else json.dumps(data))
    MSGS.clear()
    return files.load_saved_document(parent=None, kind=kind, path=path)


good = d.to_dict(TEMPLATE_FILE)
result = load(TEMPLATE_FILE, good)
assert result is not None and not MSGS
# RI#1: JSON has no Infinity or NaN: a file with one is not JSON
for constant in ("Infinity", "-Infinity", "NaN"):
    text = json.dumps(good).replace('"x1_V": 400', '"x1_V": ' + constant)
    assert constant in text
    assert load(TEMPLATE_FILE, text=text) is None and STR.FILE_NOT_JSON.split("{")[0] in last_msg()[1], constant
doc, img = result
assert doc.axes == cal and POWER.value(doc) == 3.0 and doc.image_sha256 == file_sha256(png)
assert doc.title_name == "x.pcg_tmpl"
template_file = os.path.join(tmp, "x.pcg_tmpl")
assert doc.file_paths == {"template": template_file}
assert load(TEMPLATE_FILE, text="not json{") is None
assert "not valid JSON" in last_msg()[1] and last_msg()[0] == STR.OPEN_FAILED_TITLE
assert load(TEMPLATE_FILE, {"format": "plate-template"}) is None and "The file is invalid" in last_msg()[1]
assert load(GRAPH_FILE, good) is None and "expected" in last_msg()[1]  # a template opened as a graph
old = dict(good, axes=dict(ox=10, oy=70, x0=0, y0=0, x1_px=90, x1=400, y1_px=5, y1=100))
assert load(TEMPLATE_FILE, old) is None  # old files are refused
assert "angle" in last_msg()[1] and "x1_px" in last_msg()[1]
assert files.load_saved_document(parent=None, kind=TEMPLATE_FILE, path=os.path.join(tmp, "missing")) is None
assert "could not be read" in last_msg()[1]
assert load(TEMPLATE_FILE, dict(good, image_path=os.path.join(tmp, "gone.png"))) is None
assert last_msg()[0] == STR.IMAGE_NOT_FOUND_TITLE
open(os.path.join(tmp, "h.png"), "wb").write(b"another image")
assert load(TEMPLATE_FILE, dict(good, image_path=os.path.join(tmp, "h.png"))) is None
assert last_msg()[0] == STR.CHECKSUM_FAILURE_TITLE and file_sha256(png) in last_msg()[1]
# the case of the checksum doesn't matter
upper = load(TEMPLATE_FILE, dict(good, image_sha256=file_sha256(png).upper()))
assert upper is not None and upper[0].image_sha256 == file_sha256(png)
graph = Document(image_path=png, image_sha256=file_sha256(png), graph_type=GraphType.TRIODE, axes=cal,
                 load_line=LoadLine.constant_current(current_mA=4.0))
g, _ = load(GRAPH_FILE, graph.to_dict(GRAPH_FILE))
assert g.load_line == LoadLine.constant_current(current_mA=4.0)
MSGS.clear()
try:
    raise RuntimeError("boom")
except RuntimeError as exc:
    files.report_display_error(parent=None, kind=TEMPLATE_FILE, path="/p/x.pcg_tmpl", exc=exc)
assert last_msg()[0] == STR.OPEN_FAILED_TITLE and "RuntimeError: boom" in last_msg()[1]
assert "/p/x.pcg_tmpl" in last_msg()[1]
print("reading files: ok")


# ================================================================ recent files
class Settings:
    store = {}

    def __init__(self, org, app): pass
    def value(self, key, default=None): return Settings.store.get(key, default)
    def setValue(self, key, value): Settings.store[key] = list(value)


recent.QSettings = Settings
changes = []
r = recent.RecentFiles(lambda: changes.append(1))
assert r.paths == [] and changes == []
r.add("rel.png")
assert r.paths == [os.path.abspath("rel.png")] and Settings.store["recentFiles"] == r.paths and changes == [1]
for i in range(12):
    r.add(os.path.join(tmp, f"f{i}.png"))
assert len(r.paths) == recent.MAX_RECENT and r.paths[0].endswith("f11.png")
r.add(os.path.join(tmp, "f5.png"))  # a repeat moves to the top, without a duplicate
assert r.paths[0].endswith("f5.png") and len(set(r.paths)) == len(r.paths)
r.remove(r.paths[0])
assert not any(p.endswith("f5.png") for p in r.paths)
r.add("rel2.png")
r.remove("rel2.png")  # RI#16: a path is removed in the form it was added in (absolute)
assert os.path.abspath("rel2.png") not in r.paths
Settings.store = {"recentFiles": "only.png"}  # a single string (how some platforms store one entry)
assert recent.RecentFiles(lambda: None).paths == ["only.png"]
Settings.store = {"recentFiles": [str(i) for i in range(20)]}
assert len(recent.RecentFiles(lambda: None).paths) == recent.MAX_RECENT
n = len(changes)
r.clear()
assert r.paths == [] and Settings.store["recentFiles"] == [] and len(changes) == n + 1
print("recent files: ok")


# ================================================================ which menus are present, which items enabled
class Act:
    def __init__(self): self.enabled, self.visible, self.checked, self.checkable = None, None, None, False
    def setEnabled(self, on): self.enabled = on
    def setVisible(self, on): self.visible = on
    def setChecked(self, on): self.checked = on
    def setCheckable(self, on): self.checkable = on


class Menu:
    def __init__(self, name): self.name, self.act, self.entries = name, Act(), None
    def menuAction(self): return self.act
    def setEnabled(self, on): self.act.enabled = on
    def actions(self): return []
    def findChildren(self, kind): return []


class MenuBar:
    def __init__(self): self.menus = []
    def actions(self): return [m.act for m in self.menus]
    def removeAction(self, act): self.menus = [m for m in self.menus if m.act is not act]
    def addMenu(self, menu): self.menus.append(menu)


# add_entries: what the Graph menu and the right-click menu are filled by
real_add_entries = menus.add_entries
made = []


class EntryAct(Act):
    def __init__(self, text, slot): super().__init__(); self.text, self.slot = text, slot


class EntryMenu:
    def __init__(self, title=None): self.items, self.title, self.enabled = [], title, True
    def addSeparator(self): self.items.append("--")
    def setEnabled(self, on): self.enabled = on

    def addMenu(self, title):
        sub = EntryMenu(title)
        self.items.append(sub)
        return sub


def fake_add_action(parent, menu, text, slot, shortcut=None):
    act = EntryAct(text, slot)
    menu.items.append(act)
    return act


menus.add_action = fake_add_action
entry_menu = EntryMenu()
real_add_entries(parent=None, menu=entry_menu, entries=[
    MenuEntry("a", print), None, MenuEntry("b", print, enabled=False), MenuEntry("c", print, checked=False),
    MenuEntry("d", print, checked=True),
    MenuEntry("e", None, items=(MenuEntry("e1", print), None, MenuEntry("e2", print, enabled=False)))])
items = entry_menu.items
assert [i if i == "--" else getattr(i, "text", None) or i.title for i in items] == ["a", "--", "b", "c", "d", "e"]
assert [(i.enabled, i.checkable, i.checked) for i in items[:5] if i != "--"] == [
    (True, False, None), (False, False, None), (True, True, False), (True, True, True)]
assert items[0].slot is print
submenu = items[5]  # a submenu: its own items, filled the same way
assert isinstance(submenu, EntryMenu) and submenu.title == "e"
assert [i if i == "--" else (i.text, i.enabled) for i in submenu.items] == [("e1", True), "--", ("e2", False)]
menus.add_entries = lambda parent, menu, entries: setattr(menu, "entries", entries)

bar = MenuBar()
m = menus.AppMenus.__new__(menus.AppMenus)
windows = []  # (the open windows: the Window menu is on the menu bar when there are several)
m.window = types.SimpleNamespace(menuBar=lambda: bar, windows=windows)
m._top_menus = {}
for key, attr in (("file", "_file_menu"), ("graph", "_graph_menu"), ("load_line", "_load_line_top_menu"),
                  ("view", "_view_menu"), ("window", "_window_menu"), ("help", "_help_menu")):
    m._top_menus[key] = Menu(key)
    setattr(m, attr, m._top_menus[key])
m._load_line_menu = Menu("draw")
m._open_acts = [Act(), Act()]
filled = []
m._fill_window_menu = lambda: filled.append(1)
m._recent_menu = Menu("recent")
for name in ("save", "save_as", "save_template", "close", "draw_off", "clear_load_line", "select_operating",
             "operating_by_parameters", "operating_max_swing", "distortion_level", "remove_operating", "ac_load",
             "remove_ac_load", "remove_grid", "mark_grid", "done_grid", "cancel_grid", "mark_ac_grid",
             "remove_ac_grid"):
    setattr(m, f"_{name}_act", Act())


def present(mode_id, axes=None, can_save=True, axes_visible=True, **doc_kw):
    """Show the menus the mode of this mode asks for."""
    shown = dict(lines_visible=axes_visible, numbers_visible=axes_visible, titles_visible=axes_visible)
    doc = Document(axes=replace(cal, **shown) if axes else None, **doc_kw)
    host = types.SimpleNamespace(doc=doc, image=object(), view=None, scene=None)
    host.graph_labels = GraphLabels(scene=None, host=host)
    mode = mode_for(mode_id, host)
    m.update(menu_state=mode.menu_state(), graph_entries=mode.graph_menu_entries(), can_save=can_save, can_save_as=True)
    return [mm.name for mm in bar.menus]


def graph_texts():
    return ["--" if e is None else e.text for e in m._graph_menu.entries]


assert present(ModeId.EMPTY) == ["file", "help"] and m._graph_menu.entries == []
assert present(ModeId.GRAPH) == ["file", "graph", "view", "help"]  # the Load Line menu needs axes
assert present(ModeId.GRAPH, axes=True) == ["file", "graph", "load_line", "view", "help"]
windows.extend([object(), object()])  # several windows: the Window menu is between View and Help
assert present(ModeId.GRAPH, axes=True) == ["file", "graph", "load_line", "view", "window", "help"]
assert present(ModeId.EMPTY) == ["file", "window", "help"]
assert filled  # (the menu has its items when it goes on the bar: macOS does not show an empty menu)
windows.pop()  # one window: no Window menu
assert present(ModeId.GRAPH, axes=True) == ["file", "graph", "load_line", "view", "help"]
windows.clear()
present(ModeId.GRAPH)  # no axes yet: only "Define axes"; the limits are grayed out
assert graph_texts() == [STR.AXES_DEFINE, STR.LIMITS_EDIT]
assert [e.enabled for e in m._graph_menu.entries if e] == [True, False]
assert m._load_line_menu.act.enabled is False and m._load_line_menu.act.visible is False
assert m._draw_off_act.visible is True
present(ModeId.GRAPH, axes=True, electrical_limits=limits(power=2.0, hidden=("power",)))
assert graph_texts() == [STR.VISIBILITY_MENU, STR.LIMITS_EDIT, STR.LABELS_ALL_BACKGROUNDS]
assert m._graph_menu.entries[1].enabled is True  # Electrical limits...
assert m._load_line_menu.act.enabled and m._load_line_menu.act.visible and m._draw_off_act.visible is False
assert m._clear_load_line_act.enabled is False  # there is no load line to clear
present(ModeId.GRAPH, axes=True, load_line=LoadLine.constant_current(current_mA=1.0))
assert m._clear_load_line_act.enabled is True
operating_acts = (m._select_operating_act, m._operating_by_parameters_act, m._remove_operating_act)
assert tuple(a.enabled for a in operating_acts) == (True, False, False)
present(ModeId.GRAPH, axes=True, load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
assert tuple(a.enabled for a in operating_acts) == (True, False, False)  # (by parameters needs 2 grid tangents)
assert m._remove_grid_act.enabled is False  # no grid tangents
gridded = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
gridded.grid_tangents = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.25)]
present(ModeId.GRAPH, axes=True, load_line=gridded)
assert m._operating_by_parameters_act.enabled is False  # one tangent
gridded.grid_tangents.append(GridTangent(grid_V=-4.0, plate_V=150.0, slope_mA_per_V=0.25))
present(ModeId.GRAPH, axes=True, load_line=gridded)
assert m._operating_by_parameters_act.enabled is True
assert m._operating_max_swing_act.enabled is True  # two tangents give the swing's ends
del gridded.grid_tangents[1]
present(ModeId.GRAPH, axes=True, load_line=gridded)
assert m._operating_max_swing_act.enabled is False  # one is not enough
present(ModeId.GRAPH, axes=True, load_line=gridded)
assert m._remove_grid_act.enabled is True
assert STR.AXES_DEFINE not in graph_texts() and graph_texts()[0] == STR.VISIBILITY_MENU  # axes can't be defined here
assert m._graph_menu.entries[1].enabled is True  # the limits can be defined here too
present(ModeId.GRAPH, axes=True)
assert m._clear_load_line_act.enabled is False
assert not any(a.enabled for a in operating_acts)
# grid tangents being marked: only Quit is left in the File menu, the Graph menu is off, Done is shown
present(ModeId.GRAPH, axes=True, load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
assert not m._recent_menu.act.enabled  # RI#16: no recent files, so Open Recent is off (busy or not)
m._recent_menu.actions = lambda: ["a recent file"]
present(ModeId.GRAPH, axes=True, load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
assert (m._mark_grid_act.visible, m._done_grid_act.visible) == (True, False)
assert all(act.enabled for act in m._open_acts) and m._recent_menu.act.enabled and m._graph_menu.act.enabled
m.update(
    menu_state=MenuState(menus=("file", "graph", "load_line", "view", "help"), busy=True, marking_grid=True),
    graph_entries=[],
    can_save=False,
    can_save_as=False)
assert (m._mark_grid_act.visible, m._done_grid_act.visible, m._cancel_grid_act.visible) == (False, True, True)
assert (m._done_grid_act.enabled, m._cancel_grid_act.enabled) == (False, False)  # (neither is asked for here)
m.update(
    menu_state=MenuState(menus=("file", "graph", "load_line", "view", "help"), busy=True, marking_grid=True,
                         done_grid=True),
    graph_entries=[],
    can_save=False,
    can_save_as=False)
assert (m._done_grid_act.enabled, m._cancel_grid_act.enabled) == (True, False)  # enough points: Done only
m.update(
    menu_state=MenuState(menus=("file", "graph", "load_line", "view", "help"), busy=True, marking_grid=True,
                         cancel_grid=True),
    graph_entries=[],
    can_save=False,
    can_save_as=False)
assert (m._done_grid_act.enabled, m._cancel_grid_act.enabled) == (False, True)  # too few: Cancel only
assert not any(act.enabled for act in m._open_acts) and m._recent_menu.act.enabled is False
assert m._graph_menu.act.enabled is False and m._close_act.enabled is False and m._save_act.enabled is False
assert (m._select_operating_act.enabled, m._clear_load_line_act.enabled) == (False, False)
m.update(
    menu_state=MenuState(menus=("file", "graph", "load_line", "view", "help"), busy=True),  # moving a point
    graph_entries=[],
    can_save=False,
    can_save_as=False)
assert m._done_grid_act.visible is False and m._cancel_grid_act.visible is False
present(ModeId.GRAPH, axes=True, load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
assert all(act.enabled for act in m._open_acts) and m._graph_menu.act.enabled is True  # back to normal
present(ModeId.GRAPH, axes=True)
assert m._mark_grid_act.visible is False  # no load line: no Mark item
present(ModeId.EMPTY)
assert m._close_act.enabled is False and m._save_act.enabled is True  # (Save follows what the window says)
present(ModeId.GRAPH, can_save=False)
assert m._close_act.enabled is True and m._save_act.enabled is False
before = list(bar.menus)
present(ModeId.GRAPH)
assert bar.menus == before  # unchanged: the menu bar is left alone
print("menu rules: ok")
print("ALL OK")
