#
#  test_window.py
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

"""Tests of MainWindow's own logic (pcg/ui/main_window.py) with the Qt parts faked: modes, saving and
opening, the window title, the load line commands, the right-click menu and the pointer readout."""
import json
import os
import tempfile
import types
from dataclasses import replace

from helpers import patched, limits
from qt_stubs import MSGS, FakeImage, QFileDialog, QMessageBox

from pcg.ui.graph_labels import GraphLabels
import pcg.ui.main_window as mw
from pcg.core.aliases import GlobalPoint, ImagePoint, ViewportPoint, ViewportSize
from pcg.core.line_with_tangents import DcLineWithTangents
from pcg.ui.tools.grid_tool import MarkingSession, SavedGridTangents
from pcg import strings as STR
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.load_line_model import LoadLine
from pcg.ui.dialogs import ChoiceAnswer
from pcg.core.document import Document
from pcg.presentation.graph_data import Group
from pcg.core.graph_type import GraphType
from pcg.core.filekinds import GRAPH_FILE, IMAGE_FILE, TEMPLATE_FILE
import pcg.ui.tools.modes as modes
from pcg.core.electrical_limits import CURRENT, POWER, VOLTAGE
from pcg.ui.tools.modes import mode_for
from pcg.core.mode_id import ModeId

S = ModeId
Btn = QMessageBox.StandardButton
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)
tmp = tempfile.mkdtemp()


class Fakes:
    """What the window's collaborators were asked to do."""


def make_window(mode_id=S.GRAPH, axes=cal, **doc_kw):
    w = mw.MainWindow.__new__(mw.MainWindow)
    f = w.f = Fakes()
    f.status, f.titles, f.menu_updates, f._recent, f.redraws, f.calls = [], [], [], [], [], []
    w.doc = Document(axes=axes, **doc_kw)
    w.image = None if mode_id == S.EMPTY else FakeImage(450, 450)
    w.image_item = None
    w._menu_open = False
    w.statusBar = lambda: types.SimpleNamespace(showMessage=f.status.append)
    w.setWindowTitle = f.titles.append
    w._menus = types.SimpleNamespace(
        update=lambda **k: f.menu_updates.append(k), rebuild_recent=lambda paths: None)
    w._recent = types.SimpleNamespace(
        add=f._recent.append, remove=lambda p: f.calls.append(("forget", p)), clear=lambda: None)
    f.axis_tool = types.SimpleNamespace(
        picking=False, near_point=None,
        cancel=lambda message: f.calls.append(("cancel", message)),
        update_near_point=lambda pt: f.calls.append(("near", pt)) if pt is None else None)
    w._overlay = types.SimpleNamespace(
        clear=lambda: f.calls.append("overlay cleared"), redraw=lambda **k: f.redraws.append(k))
    w.graph_labels = GraphLabels(scene=None, host=w)
    w.graph_labels.label_at = lambda pt: None
    f.readouts, f.prompts, f.hints = [], [], []
    # (what the side panel was asked to show: readout; prompt; hint)
    w.side_panel = types.SimpleNamespace(
        set_readout=lambda groups, info, warned=frozenset(): f.readouts.append(groups), show_prompt=f.prompts.append,
        clear_prompt=lambda: f.prompts.append(""), set_hint=f.hints.append)
    f.warnings = []  # (the text of the red label in the status bar, each time it was set)
    w._warning_label = types.SimpleNamespace(setText=f.warnings.append, setToolTip=lambda text: None)
    w.scene = types.SimpleNamespace(clear=lambda: None, setSceneRect=lambda r: None)
    w.view = types.SimpleNamespace(
        hide_tip=lambda: f.calls.append("hide_tip"),
        stop_animation=lambda: f.calls.append("stop_animation"),
        show_tip=lambda **k: f.calls.append(("tip", k["text"])),
        zoom_scale=lambda: 1.0, viewport_point=lambda point: ViewportPoint(*point), viewport_extent=lambda: ViewportSize(900, 600),
        viewport_point_of_global=lambda pos: ViewportPoint(x=-1000, y=-1000),
        scene_point_of_global=lambda pos: ImagePoint(x=-1000, y=-1000))
    w._set_image = lambda img: f.calls.append(("set_image", w.doc.title_name))
    w.mode = mode_for(mode_id, w)
    if hasattr(w.mode, "_axis_tool"):
        w.mode._axis_tool = f.axis_tool  # the template mode's tool, replaced by a fake
    return w


# RI#12: closing the window drops a session in progress only on the way out: before saving and when it closes, not
# when the answer is Cancel
class Event:
    def __init__(self):
        self.result = None

    def accept(self):
        self.result = "accepted"

    def ignore(self):
        self.result = "ignored"


# grid voltage tangents out of order: a warning before any save; "Don't save" writes nothing
from pcg.core.grid_tangent import GridTangent  # noqa: E402


# ================================================================ right-click menu
class Menu:
    last = None

    def __init__(self, parent=None): self.items = []; Menu.last = self
    def addSeparator(self): self.items.append("--")
    def isEmpty(self): return not self.items
    def exec(self, pos): pass
    def deleteLater(self): self.deleted = True  # (RI#14)


def menu(mode_id, axes, pw=False, at=(200, 200), axes_visible=True, power_visible=True, picking=False):
    w = make_window(mode_id, axes)
    w.doc.electrical_limits = limits(power=1.0 if pw else None, hidden=() if power_visible else ("power",))
    if axes is not None:
        w.doc.axes = replace(axes, lines_visible=axes_visible, numbers_visible=axes_visible,
                titles_visible=axes_visible)
    w.f.axis_tool.picking = picking
    near = None
    if axes is not None:
        from pcg.core.axis_calibration import nearest_axis_point
        near = nearest_axis_point(points=axes.axis_points(), point=ImagePoint(x=at[0], y=at[1]), radius=24.5)
    w.f.axis_tool.axis_point_near = lambda pos: near
    w.view.viewport_point_of_global = lambda pos: ViewportPoint(*at)  # (where the click is, in the stub's one-to-one viewport)
    w.view.scene_point_of_global = lambda pos: ImagePoint(*at)
    Menu.last = None
    w._show_context_menu(GlobalPoint(0, 0))
    return Menu.last.items if Menu.last else None


level = AC(origin=ImagePoint(x=50, y=400), angle_deg=0, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)
GENERAL = [STR.VISIBILITY_MENU, STR.LIMITS_EDIT, STR.LABELS_ALL_BACKGROUNDS]
# on the axes (an axis line, or anywhere left of the Y axis or below the X axis, which run on without limit), shown or
# not: the axes' menu
AXES_MENU = [STR.VISIBILITY_MENU, STR.LABEL_ADD, STR.LABELS_ALL_BACKGROUNDS]


####################################################################################################
##  APPLICATION SHELL  >  Title, unsaved changes, close
####################################################################################################
def test_title_and_modified_flag():
    # ================================================================ title and modified flag
    w = make_window(S.EMPTY, axes=None)
    w._update_title()
    assert w.f.titles[-1] == STR.APP_NAME
    w = make_window(axes=None, title_name="g.png")
    w._update_title()
    assert w.f.titles[-1] == "Plate Curve Grapher — g.png"
    w._set_modified(True)  # a change to a freshly imported image: from now on an unsaved graph
    assert w.f.titles[-1] == "Plate Curve Grapher — (Untitled) (modified)", w.f.titles
    assert w.f.menu_updates and "graph" in w.f.menu_updates[-1]["menu_state"].menus
    w.doc.file_paths["graph"] = "/x.pcg"
    w.doc.title_name = "x.pcg"
    w._set_modified(True)
    assert w.doc.title_name == "x.pcg"  # a saved graph keeps its name
    w.commit(message="hello")
    assert w.f.redraws and w.f.status[-1] == "hello" and w.doc.modified
    print("title: ok")


def test_unsaved_changes():
    # ================================================================ unsaved changes
    w = make_window(S.GRAPH, modified=False)
    assert w._maybe_save() is True
    w = make_window(S.GRAPH, modified=True)
    with patched(QMessageBox, question=staticmethod(lambda *a, **k: Btn.Cancel)):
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


def test_close_file():
    # ================================================================ close
    w = make_window(S.GRAPH, modified=False, title_name="g.png")
    w._maybe_save = lambda: True
    w.close_file()
    assert w._mode_id == S.EMPTY and w.doc == Document() and w.image is None and w.f.status[-1] == STR.MSG_EMPTY
    assert ("cancel", None) in w.f.calls and "overlay cleared" in w.f.calls and "stop_animation" in w.f.calls  # (RI#15)
    w = make_window(S.EMPTY, axes=None)
    w.close_file()  # nothing open: nothing happens
    assert w.f.status == []
    w = make_window(S.GRAPH)
    w._maybe_save = lambda: False
    w.close_file()
    assert w._mode_id == S.GRAPH

    for answer, saved_ok, expected_resets, expected in (
            (Btn.Cancel, False, [], "ignored"),
            (Btn.Discard, False, ["reset"], "accepted"),
            (Btn.Save, True, ["reset", "save", "reset"], "accepted"),
            (Btn.Save, False, ["reset", "save"], "ignored")):  # (the save failed: the window stays, the session is gone)
        w = make_window(S.GRAPH, modified=True)
        happened = []
        w.mode.reset = lambda: happened.append("reset")
        w.save = lambda ok=saved_ok: happened.append("save") or setattr(w.doc, "modified", not ok)
        event = Event()
        with patched(QMessageBox, question=staticmethod(lambda *a, answer=answer, **k: answer)):
            w.closeEvent(event)
        assert (happened, event.result) == (expected_resets, expected), (answer, happened, event.result)
    w = make_window(S.GRAPH, modified=False)  # nothing to save: the session is dropped and the window closes
    happened = []
    w.mode.reset = lambda: happened.append("reset")
    event = Event()
    w.closeEvent(event)
    assert (happened, event.result) == (["reset"], "accepted")
    print("close: ok")


####################################################################################################
##  FILES AND DOCUMENTS  >  Writing: Save, Save As, template
####################################################################################################
def test_what_can_be_saved():
    # ================================================================ what can be saved
    for mode_id, axes, modified, can_as, can in [
        (S.EMPTY, None, True, False, False), (S.GRAPH, None, True, False, False),
        (S.GRAPH, cal, False, True, False), (S.GRAPH, cal, True, True, True)]:
        w = make_window(mode_id, axes, modified=modified)
        assert (w._can_save_as(), w._can_save()) == (can_as, can), (mode_id, axes, modified)  # (no load line needed)


def test_save_and_save_as():
    # ================================================================ saving
    w = make_window(S.GRAPH, title_name="g.png", image_path="/x", image_sha256="a", modified=True)
    dialog = {"path": None, "asked": []}
    with patched(mw, ask_save_path=lambda parent, kind, default: dialog["asked"].append((kind.key, default)) or dialog["path"]):
        w.save()  # an untitled document asks for a name; cancelled
        assert dialog["asked"] == [("graph", "")] and w.doc.modified and not os.path.exists(os.path.join(tmp, "g1.pcg"))
        dialog["path"] = os.path.join(tmp, "g1.pcg")
        w.save()  # (a graph without a load line is saved too)
        data = json.load(open(dialog["path"]))
        assert data["format"] == GRAPH_FILE.format and data["image_path"] == "/x" and data["load_line"] is None
        assert (w.doc.title_name, w.doc.modified, w.doc.file_paths["graph"]) == ("g1.pcg", False, dialog["path"])
        assert w.f._recent[-1] == dialog["path"]
        assert w.f.status[-1] == "Saved: " + dialog["path"]
        w.doc.modified = True
        n = len(dialog["asked"])
        w.save()  # it has a name now: no dialog
        assert len(dialog["asked"]) == n and not w.doc.modified
        w.save()  # unmodified: nothing to do
        w.save_as()  # Save As offers the name it has
        assert dialog["asked"][-1] == ("graph", dialog["path"])
        dialog["path"] = os.path.join(tmp, "g2.pcg")
        w.save_as()
        assert w.doc.file_paths["graph"] == dialog["path"] and os.path.exists(dialog["path"])
        dialog["path"] = None
        before = len(dialog["asked"])
        w.save_as()  # cancelled: nothing changes
        assert w.doc.file_paths["graph"].endswith("g2.pcg")
        w2 = make_window(S.GRAPH, axes=None, modified=True)  # a graph needs its axes
        w2.save_as()
        w2.save_as_template()
        assert len(dialog["asked"]) == before + 1  # only the cancelled one above; none for w2
        real_write_document = mw.write_document
        with patched(mw, write_document=lambda parent, doc, kind, path: False):  # a failed write changes nothing
            w4 = make_window(S.GRAPH, modified=True)
            dialog["path"] = os.path.join(tmp, "nope.pcg")
            w4.save()
            w4.save_as_template()
            assert w4.doc.modified and w4.doc.file_paths == {} and w4.f._recent == []
            mw.write_document = real_write_document
            bad = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
            bad.tangents.marked = [GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.2),
                                 GridTangent(grid_V=0.0, plate_V=150.0, slope_mA_per_V=0.2)]
            w6 = make_window(S.GRAPH, modified=True, image_path="/x", image_sha256="a", title_name="g.png", load_line=bad)
            asked_save = []
            answer_save = [False, True, False, True]
            with patched(mw, ask_anyway=lambda **k: asked_save.append(k) or answer_save.pop(0)):
                dialog["asked"].clear()
                dialog["path"] = os.path.join(tmp, "bad.pcg")
                w6.save()  # untitled: Save As asks first, before the file name
                assert len(asked_save) == 1 and not dialog["asked"]
                assert asked_save[0]["message"] == STR.GRID_UNORDERED.format(lines=STR.LINE_DC)
                assert asked_save[0]["anyway"] == STR.GRID_SAVE_ANYWAY and asked_save[0]["keep"] == STR.GRID_SAVE_CANCEL
                assert not os.path.exists(dialog["path"]) and w6.doc.modified
                w6.save()  # "Save anyway"
                assert os.path.exists(dialog["path"]) and not w6.doc.modified
                w6.doc.modified = True
                w6.save()  # it has a name: asks, "Don't save"
                assert len(asked_save) == 3 and w6.doc.modified
                dialog["path"] = os.path.join(tmp, "bad_t.pcg_tmpl")
                w6.save_as_template()  # asks, "Save anyway"
                assert len(asked_save) == 4 and os.path.exists(dialog["path"])
                mw.ask_anyway = lambda **k: asked_save.append(k) or False
                w6.doc.load_line.tangents.marked = [GridTangent(grid_V=0.0, plate_V=100.0, slope_mA_per_V=0.2),
                                                  GridTangent(grid_V=-1.0, plate_V=150.0, slope_mA_per_V=0.2)]
                w6.save()
                assert len(asked_save) == 4 and not w6.doc.modified, "in order: no question"
                print("save with tangents out of order: ok")

                # Save as Template: everything the graph has goes into the template; the graph itself stays as it was
                line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
                line.operating_point_plate_V = 200.0
                w3 = make_window(S.GRAPH, modified=True, image_path="/x", image_sha256="a", title_name="g.png", load_line=line,
                                 electrical_limits=limits(power=2.0))
                dialog["asked"].clear()
                dialog["path"] = os.path.join(tmp, "t1.pcg_tmpl")
                w3.save_as_template()
                assert dialog["asked"] == [("template", "")]
                data = json.load(open(dialog["path"]))
                assert data["format"] == TEMPLATE_FILE.format and data["load_line"] == line.to_dict() and data["axes"] is not None
                assert data["load_line"]["operating_point_plate_V"] == 200.0 and data["max_power"] is not None
                assert w3.doc.modified and w3.doc.title_name == "g.png" and GRAPH_FILE.key not in w3.doc.file_paths
                assert w3.doc.file_paths["template"] == dialog["path"]
                assert w3.f._recent[-1] == dialog["path"] and w3.f.status[-1] == STR.SAVED_TEMPLATE.format(path=dialog["path"])
                w3.save_as_template()  # offers the name it has
                assert dialog["asked"][-1] == ("template", dialog["path"])
                dialog["path"] = os.path.join(tmp, "g3.pcg")  # a graph saved afterwards
                w3.save()
                assert "template_path" not in json.load(open(dialog["path"]))
                assert w3.doc.file_paths["graph"] == dialog["path"] and not w3.doc.modified
                # Save and Save As never write a template: Save after Save as Template asks for a .pcg name
                w5 = make_window(S.GRAPH, modified=True, image_path="/x", image_sha256="a", title_name="g.png")
                dialog["asked"].clear()
                dialog["path"] = os.path.join(tmp, "t2.pcg_tmpl")
                w5.save_as_template()
                template_bytes = open(dialog["path"], "rb").read()
                dialog["asked"].clear()
                dialog["path"] = os.path.join(tmp, "g5.pcg")
                w5.save()
                assert dialog["asked"] == [("graph", "")]  # (no template name offered)
                assert w5.doc.file_paths["graph"] == dialog["path"]
                assert open(os.path.join(tmp, "t2.pcg_tmpl"), "rb").read() == template_bytes  # the template is never overwritten
                w5.save_as()
                assert dialog["asked"][-1][0] == "graph"
                dialog["path"] = None
                w3.save_as_template()  # cancelled: nothing changes
                assert w3.doc.file_paths["template"].endswith("t1.pcg_tmpl")
                print("save: ok")


####################################################################################################
##  FILES AND DOCUMENTS  >  Importing images
####################################################################################################
def test_opening_an_image():
    # ================================================================ opening an image
    img = os.path.join(tmp, "g.png")
    open(img, "wb").write(b"fakeimage")
    asked_type = []
    with patched(mw, ask_choice=lambda **k: asked_type.append(k) or ChoiceAnswer(option=1, number=250.0)):  # (pentode, 250 V)
        w = make_window(S.EMPTY, axes=None)
        w._maybe_save = lambda: True
        w.open_file(IMAGE_FILE, img)
        assert w.doc.graph_type is GraphType.PENTODE and w.doc.screen_grid_V == 250.0
        assert asked_type[-1]["number"].option == 1 and asked_type[-1]["number"].label == STR.SCREEN_GRID_PROMPT
        assert asked_type[-1]["options"] == [t.title for t in GraphType]
        assert asked_type[-1]["title"] == STR.GRAPH_TYPE_DIALOG_TITLE and asked_type[-1]["picture"] is not None
        assert w._mode_id == S.GRAPH and w.doc.title_name == "g.png" and w.doc.image_path == img
        assert len(w.doc.image_sha256) == 64 and not w.doc.modified and w.doc.axes is None
        assert w.f._recent == [img] and ("set_image", "g.png") in w.f.calls and w.f.status[-1].startswith("Image imported")
        w = make_window(S.EMPTY, axes=None)  # cancelling the graph type popup: the image is not imported
        saved_offers = []
        w._maybe_save = lambda: saved_offers.append(1) or True
        mw.ask_choice = lambda **k: None
        w.open_file(IMAGE_FILE, img)
        assert w._mode_id == S.EMPTY and w.doc.image_path == "" and w.f._recent == [] and saved_offers == []
        mw.ask_choice = lambda **k: ChoiceAnswer(option=0, number=None)
        w = make_window(S.EMPTY, axes=None)  # a triode: no screen grid voltage
        w._maybe_save = lambda: True
        w.open_file(IMAGE_FILE, img)
        assert w.doc.graph_type is GraphType.TRIODE and w.doc.screen_grid_V is None
        w = make_window(S.EMPTY, axes=None)  # an unreadable file: told so, nothing changes
        MSGS.clear()
        w.open_file(IMAGE_FILE, os.path.join(tmp, "missing.png"))
        assert w._mode_id == S.EMPTY and MSGS and MSGS[0][0] == STR.IMPORT_FAILED_TITLE and w.f._recent == []
        # a window that already has a graph opens the new one in a new window, without any offer to save
        mw.ask_choice = lambda **k: ChoiceAnswer(option=0, number=None)
        w = make_window(S.GRAPH, title_name="old", modified=True)
        fresh = make_window(S.EMPTY, axes=None)
        made = []
        w.new_window = lambda: made.append(1) or fresh
        w._maybe_save = lambda: made.append("asked") or True
        w.open_file(IMAGE_FILE, img)
        assert made == [1] and w.doc.title_name == "old" and w.doc.modified  # (this window is untouched)
        assert fresh._mode_id == S.GRAPH and fresh.doc.image_path == img and fresh.f.status[-1].startswith("Image imported")
        assert w.f._recent == [img]
        w = make_window(S.EMPTY, axes=None)  # an empty window is used itself
        made.clear()
        w.new_window = lambda: made.append(1) or fresh
        w.open_file(IMAGE_FILE, img)
        assert made == [] and w._mode_id == S.GRAPH
        w = make_window(S.EMPTY, axes=None)  # no file name chosen in the dialog
        with patched(QFileDialog, result=""):
            w.open_file(IMAGE_FILE)
            assert w._mode_id == S.EMPTY
            w = make_window(S.GRAPH)  # a recent file that is gone
            MSGS.clear()
            w.open_recent(os.path.join(tmp, "gone.pcg"))
            assert MSGS[0][0] == STR.MENU_OPEN_RECENT and w.f.calls[-1] == ("forget", os.path.join(tmp, "gone.pcg"))
            print("open image: ok")


####################################################################################################
##  FILES AND DOCUMENTS  >  Reading templates and graphs
####################################################################################################
def test_opening_saved_files():
    # ================================================================ opening saved files: titles
    real_load = mw.load_saved_document
    # a template starts an untitled graph; a graph file keeps its own name
    for kind, name, expected in [(TEMPLATE_FILE, "t.pcg_tmpl", STR.TITLE_UNTITLED), (GRAPH_FILE, "g.pcg", "g.pcg")]:
        w = make_window(S.EMPTY, axes=None)
        w._maybe_save = lambda: True
        load = lambda parent, kind, path, name=name: (
            Document(axes=cal, title_name=name, file_paths={kind.key: path}), FakeImage(450, 450))
        with patched(mw, load_saved_document=load):
            w._open_saved(kind, os.path.join(tmp, name))
        assert w._mode_id == S.GRAPH and w.doc.title_name == expected, (kind, w.doc.title_name)
        assert ("set_image", expected) in w.f.calls and not w.doc.modified
        w._update_title()
        assert w.f.titles[-1] == f"Plate Curve Grapher — {expected}"
        if kind is TEMPLATE_FILE:  # Save asks for a .pcg name instead of overwriting the template
            assert GRAPH_FILE.key not in w.doc.file_paths
    # a graph file that is open in one window is not opened again: that window is brought forward
    w = make_window(S.GRAPH, file_paths={GRAPH_FILE.key: os.path.join(tmp, "g.pcg")})
    other = make_window(S.GRAPH)
    shown = []
    w.show, w.raise_, w.activateWindow = (lambda: shown.append("show"), lambda: shown.append("raise"),
                                          lambda: shown.append("activate"))
    other.new_window = lambda: shown.append("NEW WINDOW")
    loads = []
    with patched(mw, load_saved_document=lambda parent, kind, path: loads.append(path)):
        mw.MainWindow.windows[:] = [w, other]
        other._open_saved(GRAPH_FILE, os.path.join(tmp, "g.pcg"))
        assert shown == ["show", "raise", "activate"] and loads == []
        assert other.f.calls.count("closed") == 0  # (a window with a graph stays)
        empty = make_window(S.EMPTY, axes=None)  # from an empty window the attempt closes that window
        empty.close = lambda: shown.append("closed")
        mw.MainWindow.windows[:] = [w, other, empty]
        empty._open_saved(GRAPH_FILE, os.path.join(tmp, "g.pcg"))
        assert shown[-4:] == ["show", "raise", "activate", "closed"] and loads == []
        # a template is opened as a new graph even if the same file is open; with a graph in the window, in a new one
        mw.load_saved_document = lambda parent, kind, path: (Document(axes=cal, title_name="t"), FakeImage(450, 450))
        fresh = make_window(S.EMPTY, axes=None)
        other.new_window = lambda: shown.append("NEW WINDOW") or fresh
        other._open_saved(TEMPLATE_FILE, os.path.join(tmp, "t.pcg_tmpl"))
        assert shown[-1] == "NEW WINDOW" and fresh._mode_id == S.GRAPH and fresh.doc.title_name == STR.TITLE_UNTITLED
        mw.MainWindow.windows.clear()
        mw.load_saved_document = real_load
        print("open saved: ok")


####################################################################################################
##  CALCULATED RESULTS  >  Next-step hint
####################################################################################################
def test_next_step_hint():
    # ================================================================ the hint for what to do next
    w = make_window(S.EMPTY, axes=None)
    w._update_side_panel()
    assert w.f.hints[-1] == STR.HINT_NO_FILE and w.f.readouts[-1] == []  # (no graph type yet: no type group)
    w.doc.graph_type = GraphType.TRIODE
    w._update_side_panel()
    assert w.f.readouts[-1] == [Group(heading="Triode Plate Curves", rows=[])]  # (the heading alone)
    w.doc.graph_type, w.doc.screen_grid_V = GraphType.PENTODE, 250.0
    w._update_side_panel()
    assert w.f.readouts[-1] == [Group(heading="Pentode Plate Curves", rows=[(STR.READOUT_Ec2, "250 V")])]
    w.doc.graph_type = w.doc.screen_grid_V = None
    w = make_window(S.GRAPH, axes=None)
    w.redraw_overlays()
    assert w.f.hints[-1] == STR.HINT_NO_AXES
    w.doc.axes = cal
    w.redraw_overlays()
    assert w.f.hints[-1] == STR.HINT_AXES
    w.doc.load_line = LoadLine.constant_current(current_mA=3.0)
    w.redraw_overlays()
    assert w.f.hints[-1] == STR.HINT_LOAD_LINE
    w.mode._grid_tool.session = MarkingSession(tool=w.mode._grid_tool, target=DcLineWithTangents(w.doc.load_line), saved=SavedGridTangents(tangents=[], labels_shown=True))  # the grid tangent panel carries the instructions
    w.redraw_overlays()
    assert w.f.hints[-1] == ""
    w.mode._grid_tool.session = None
    w.mode._axis_tool.picking = True  # nothing shows the hint while anything is under way
    w.redraw_overlays()
    assert w.f.hints[-1] == ""
    w.mode._axis_tool.picking = False
    w.mode._load_lines.picking = True
    w.redraw_overlays()
    assert w.f.hints[-1] == ""
    w.mode._load_lines.picking = False
    w.redraw_overlays()
    assert w.f.hints[-1] == STR.HINT_LOAD_LINE
    w = make_window(S.EMPTY, axes=None)
    w.doc = Document(axes=cal)
    w.image = FakeImage(450, 450)
    w._set_mode(S.GRAPH)  # entering the mode shows the hint (and the readout) of the new document
    assert w.f.hints[-1] == STR.HINT_AXES and w.f.readouts
    print("hint: ok")


####################################################################################################
##  ELECTRICAL LIMITS  >  Commands and popup
####################################################################################################
def test_electrical_limits_and_visibility():
    # ================================================================ electrical limits and visibility
    answers = [[12.5, None, None, None]]  # (power, voltage, current, grid current onset)
    with patched(modes, ask_optional_numbers=lambda **k: answers[0]):
        w = make_window(S.GRAPH)
        w.mode._edit_limits()
        assert POWER.value(w.doc) == 12.5 and w.f.status[-1] == STR.LIMIT_MSG_SET.format(
                description="Max plate dissipation curve", value=STR.watts(12.5))
        w.mode._remove_limit(POWER)
        assert POWER.value(w.doc) is None
        w = make_window(S.GRAPH)  # the same commands with a load line present
        answers[0] = [None, 150.0, None, None]
        w.mode._edit_limits()
        assert VOLTAGE.value(w.doc) == 150.0 and w.f.status[-1] == STR.LIMIT_MSG_SET.format(
                description="Max plate voltage line", value=STR.volts(150))
        answers[0] = [None, 150.0, 20.0, None]
        w.mode._edit_limits()
        assert CURRENT.value(w.doc) == 20.0 and w.doc.modified
        w.mode._remove_limit(VOLTAGE)
        assert VOLTAGE.value(w.doc) is None and CURRENT.value(w.doc) == 20.0
        w = make_window(S.EMPTY, axes=None)
        w.mode._edit_limits()
        w.mode._remove_limit(POWER)
        assert POWER.value(w.doc) is None and w.f.status == []
        print("electrical limits: ok")


####################################################################################################
##  APPLICATION SHELL  >  Right-click menu routing
####################################################################################################
def test_right_click_menu_routing():
    with patched(mw, QMenu=Menu):
        with patched(mw, add_entries=lambda parent, menu, entries: menu.items.extend("--" if e is None else e.text for e in entries)):
            # (without axes there is nothing to label)
            assert menu(S.GRAPH, None)[0] == STR.AXES_DEFINE and len(menu(S.GRAPH, None)) == len(GENERAL) - 1
            assert menu(S.GRAPH, level) == [*GENERAL[:-1], STR.LABEL_ADD, GENERAL[-1]]
            assert menu(S.GRAPH, level, pw=True)[:2] == [STR.VISIBILITY_MENU, STR.LIMITS_EDIT]
            assert menu(S.GRAPH, level, axes_visible=False, power_visible=False,
                    pw=True)[0] == STR.VISIBILITY_MENU
            # on an axis point: only the commands for that point
            assert menu(S.GRAPH, level, at=(60, 395)) == [STR.AXIS_EDIT.format(name=STR.AXIS_POINT_ORIGIN),
                    STR.AXIS_SELECT_NEW.format(name=STR.AXIS_POINT_ORIGIN), "--", STR.VISIBILITY_MENU]
            assert menu(S.GRAPH, level, at=(340, 420), axes_visible=False) == [
                STR.AXIS_EDIT.format(name=STR.AXIS_POINT_X), STR.AXIS_SELECT_NEW.format(name=STR.AXIS_POINT_X),
                "--", STR.VISIBILITY_MENU]
            assert menu(S.GRAPH, level, at=(45, 60)) == [STR.AXIS_EDIT.format(name=STR.AXIS_POINT_Y),
                    STR.AXIS_SELECT_NEW.format(name=STR.AXIS_POINT_Y), "--", STR.VISIBILITY_MENU]
            assert menu(S.GRAPH, level, at=(100, 395)) == AXES_MENU  # beyond the circle's radius, on the X axis line
            assert menu(S.GRAPH, level, at=(100, 395), axes_visible=False) == AXES_MENU
            assert menu(S.GRAPH, level, at=(100, 450)) == AXES_MENU  # below the plot rectangle
            assert menu(S.GRAPH, level, at=(30, 200), axes_visible=False) == AXES_MENU  # left of the Y axis
            assert menu(S.GRAPH, level, at=(500, 398), axes_visible=False) == AXES_MENU  # on the X axis line, past its end
            assert menu(S.GRAPH, level, at=(500, 200), axes_visible=False) == [*GENERAL[:-1], STR.LABEL_ADD, GENERAL[-1]]  # (past
            # the end of the X axis is still inside: the general menu)
            assert menu(S.EMPTY, level) is None
            assert menu(S.GRAPH, level, picking=True) is None  # not while picking
            for at in ((200, 200), (60, 395)):  # nothing ever offers to remove the axes
                items = menu(S.GRAPH, level, pw=True, at=at) or []
                assert not any("emove axes" in i or "elete" in i for i in items), items
            print("context menu: ok")


####################################################################################################
##  AXES  >  Hover circle near a point
####################################################################################################
def test_pointer_readout():
    # ================================================================ pointer
    w = make_window(S.GRAPH, cal)
    w._menu_open = True  # the pointer "leaves" the view while a context menu is open: keep the circle
    w._on_viewport_exited()
    assert ("near", None) not in w.f.calls
    w._menu_open = False
    w._on_viewport_exited()
    assert ("near", None) in w.f.calls
    w.f.axis_tool.picking = True  # while picking: the tool handles it, no readout
    picked = []
    w.f.axis_tool.on_pick_hover = lambda pt: picked.append(pt)
    w._on_hover(ImagePoint(100, 200), None)
    assert picked and "hide_tip" in w.f.calls
    w.f.axis_tool.picking = False
    w.f.calls.clear()
    w._on_hover(ImagePoint(50, 40), "vp")  # inside the plot: V / I readout
    reading = STR.POINT_READING.format(volts=STR.volts(200.0), ma=STR.milliamps(46.2))
    assert w.f.calls == [("tip", reading)], w.f.calls
    w.f.calls.clear()
    w._on_hover(ImagePoint(300, 300), "vp")  # outside the plot
    assert w.f.calls == ["hide_tip"]
    assert w.mode._voltage_current_tooltip_text(ImagePoint(50, 40)) == STR.POINT_READING.format(volts=STR.volts(200.0),
            ma=STR.milliamps(46.2))
    assert w.mode._voltage_current_tooltip_text(ImagePoint(300, 300)) is None
    assert make_window(S.GRAPH, axes=None).mode._voltage_current_tooltip_text(ImagePoint(50, 40)) is None  # no axes yet
    print("pointer: ok")


####################################################################################################
##  CALCULATED RESULTS  >  Warnings
####################################################################################################
def test_side_panel():
    # ================================================================ the side panel: data readout and instructions
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    w = make_window(S.GRAPH, cal, load_line=line)
    w.redraw_overlays()
    load_line_group = (STR.READOUT_HEADING_DC_LOAD_LINE,
                       [(STR.READOUT_Ra, STR.kilohms(2)), (STR.READOUT_B_PLUS, STR.volts(300))])
    assert w.f.readouts[-1] == [load_line_group]  # no operating point yet: the line's values only
    line.operating_point_plate_V = 200.0
    w.redraw_overlays()
    assert w.f.readouts[-1] == [load_line_group, (STR.READOUT_HEADING_OPERATING, line.readout_rows(200.0))]
    w.doc.load_line = None
    w.redraw_overlays()
    assert w.f.readouts[-1] == []  # the line is gone, so is everything about it
    # what is outside a limit: the red text at the right of the status bar follows the operating point
    w.doc.load_line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    w.doc.load_line.tangents.marked = [
            GridTangent(grid_V=g, plate_V=(300 - 40 * g) / 3, slope_mA_per_V=0.1) for g in (-2, -4, -6)]
    w.doc.load_line.operating_point_plate_V = 200.0
    w.redraw_overlays()
    assert w.f.warnings[-1] == STR.WARN_OUTSIDE_TANGENTS, w.f.warnings
    w.doc.load_line.operating_point_plate_V = 140.0
    w.redraw_overlays()
    assert w.f.warnings[-1] == "", w.f.warnings
    w.show_prompt(STR.OPERATING_PICK_PROMPT)  # a prompt goes to the instructions, never to the status line
    assert w.f.prompts[-1] == STR.OPERATING_PICK_PROMPT and STR.OPERATING_PICK_PROMPT not in w.f.status
    w.show_status_message(STR.NO_CHANGE)  # a message goes to the status line, and leaves the prompt alone
    assert w.f.status[-1] == STR.NO_CHANGE and w.f.prompts[-1] == STR.OPERATING_PICK_PROMPT
    w.commit(message=STR.NO_CHANGE)  # an edit ends whatever was being asked
    assert w.f.prompts[-1] == "" and w.f.status[-1] == STR.NO_CHANGE
    w.show_prompt(STR.OPERATING_PICK_PROMPT)
    w._set_mode(S.GRAPH)  # leaving a mode ends it too
    assert w.f.prompts[-1] == ""
    print("side panel: ok")


####################################################################################################
##  APPLICATION SHELL  >  Zoom and view
####################################################################################################
def test_menu_zoom_pivot():
    # ================================================================ menu zoom pivots on what the mode names
    w = make_window()
    zooms = []
    w.view.zoom_by = lambda factor, pivot=None: zooms.append((factor, pivot))
    w.zoom_in()
    w.mode.zoom_pivot = lambda: (12.0, 34.0)
    w.zoom_out()
    assert zooms == [(mw.MENU_ZOOM_STEP, None), (1 / mw.MENU_ZOOM_STEP, (12.0, 34.0))], zooms


test_title_and_modified_flag()
test_unsaved_changes()
test_close_file()
test_what_can_be_saved()
test_save_and_save_as()
test_opening_an_image()
test_opening_saved_files()
test_next_step_hint()
test_electrical_limits_and_visibility()
test_right_click_menu_routing()
test_pointer_readout()
test_side_panel()
test_menu_zoom_pivot()
print("ALL OK")
