#
#  test_ac_grid_tangents.py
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

"""Tests of the grid voltage tangents of the AC load line: the data and file form, the tool that marks, moves, adds
and removes them (pcg/ui/tools/grid_tool.py, working on a LineWithTangents from pcg/core/line_with_tangents.py), the menus, the
hiding of the other line during a session, and what is locked while they exist. Fake host, view, popup and panel."""
import json
from dataclasses import replace
import types

from qt_stubs import PF, FakeImage  # noqa: F401  (installs the fake PySide6)

from helpers import Checks, grid_popups, AC_GRID_ADD, AC_GRID_MARK, DC_GRID_ADD, REMOVE_AC_LINE, offered

from pcg.ui.graph_labels import GraphLabels
from pcg.core.aliases import DataPoint, GlobalPoint, ImagePoint, ViewportPoint, ViewportSize
from pcg import strings as STR
import pcg.ui.tools.grid_tool as gt
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.core.graph_type import GraphType
from pcg.core.ac_load_line import AcLoadLine
from pcg.core.file_validation import validate_document
from pcg.core.filekinds import GRAPH_FILE
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.core.line_with_tangents import AcLineWithTangents, DcLineWithTangents, LoadLineKind, line_with_tangents, lines_with_tangents
from pcg.core.mode_id import ModeId
from pcg.ui.tools.modes import mode_for


def tan(tool, number, kind=LoadLineKind.DC):
    """The grid tangent in this place of the line's list (the commands take the tangent itself)."""
    return tool.line_of(kind).tangents()[number]


def kind_of(tool):
    """The kind (class) of grid tangent session that runs (None: none)."""
    return None if tool.session is None else type(tool.session)


check = Checks()
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400,
        y1_mA=100)  # 0.2 pixel per V, 0.65 per mA


class Rect:
    def __init__(self, width): self.w = width
    def width(self): return self.w
    def sceneBoundingRect(self): return self


class Panel:
    def __init__(self, on_cancel, on_done, on_accept, on_step):
        self.on_cancel, self.on_done, self.on_accept, self.on_step = on_cancel, on_done, on_accept, on_step
        self.shown, self.count, self.setup = False, None, None
        self.done_enabled, self.hint = None, None

    def show_panel(self, setup): self.shown, self.count, self.setup = True, 0, setup
    def hide_panel(self): self.shown = False
    def set_tangent_count(self, tangent_count): self.count = tangent_count

    def set_done_button(self, enabled, hint): self.done_enabled, self.hint = enabled, hint


def at(volts):
    """The viewport position of the load line (Ra = 2 k, B+ = 300 V) at this plate voltage."""
    return cal.to_image(DataPoint(x=volts, y=(300.0 - volts) / 2.0))


def make(points=(), labels_shown=True, operating=None, ac_points=None):
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    line.tangents.marked = [GridTangent(grid_V=g, plate_V=v, slope_mA_per_V=0.25) for g, v in points]
    line.tangents.labels_visible = labels_shown
    line.operating_point_plate_V = operating
    if ac_points is not None:  # (an AC load line: RL 2 k with Ra 2 k makes Rac 1 k, 1 mA per V)
        line.ac_load_line = AcLoadLine(rl_kohm=2.0)
        line.ac_load_line.tangents.marked = [GridTangent(grid_V=g, plate_V=v, slope_mA_per_V=0.25) for g, v in ac_points]
    h = types.SimpleNamespace(doc=Document(axes=cal, load_line=line), image=FakeImage(450, 450), status=[], log=[])
    h.image_item = Rect(0)
    h.view = types.SimpleNamespace(
        set_picking=lambda on, arrow_cursor=False: h.log.append(("picking", on, arrow_cursor)),
        focus_view=lambda: h.log.append(("focus",)),
        viewport_point=lambda point: ViewportPoint(*point), viewport_point_of_global=lambda pos: ViewportPoint(*pos),
        scene_point_of_global=lambda pos: ImagePoint(*pos), global_point=lambda point: GlobalPoint(*point),
        viewport_extent=lambda: ViewportSize(600.0, 400.0),
        animate_to=lambda x, y, bounds, magnification: h.log.append(("zoom", round(x, 1), round(y, 1), magnification)))
    h.label_under = None
    h.center_view_on = lambda scene_point, least_magnification: h.log.append(  # (the zoom only when one is asked for)
        ("center", round(scene_point[0], 1), round(scene_point[1], 1)) + ((least_magnification,) if least_magnification else ()))
    h.graph_labels = GraphLabels(scene=None, host=h)
    h.graph_labels.label_at = lambda pt: h.label_under
    h.show_status_message = h.status.append
    h.show_prompt = lambda text: h.log.append(("prompt", text))
    h.clear_prompt = lambda: h.log.append(("prompt", ""))
    h.update_menus = lambda: None
    h.redraws = 0
    h.redraw_overlays = lambda: setattr(h, "redraws", h.redraws + 1)
    h.update_menus = lambda: h.log.append("menus")
    h.animate_to_fit = lambda: h.log.append("fit")
    h.committed = []

    def commit(message=None):
        h.doc.modified = True
        h.status.append(message)
        h.committed.append(message)

    h.commit = commit
    h._set_modified = lambda m: setattr(h.doc, "modified", m)
    h.scene = None
    h.mode = mode_for(ModeId.GRAPH, h)
    h.panels = []

    def make_panel(on_cancel, on_done, on_accept, on_step):
        h.panels.append(Panel(on_cancel, on_done, on_accept, on_step))
        return h.panels[-1]

    h.mode._grid_tool._make_panel = make_panel
    return h


def slide_to(h, volts):
    """Press the mouse on the load line at this plate voltage: the pin goes there."""
    h.mode.on_click(ImagePoint(*at(volts)))


def click_raw(h, volts):
    """Pin the gauge there and accept it, without turning the gauge."""
    slide_to(h, volts)
    h.mode._grid_tool._accept()


def click(h, volts):
    """The same after turning the gauge a little (every grid tangent has to be turned)."""
    slide_to(h, volts)
    tool = h.mode._grid_tool
    if not tool.session.adjusted:
        tool._rotate(0.01)
    tool._accept()


def base_points_center(h, index):
    return h.doc.load_line.tangents.marked[index].plate_V


def grid(h):
    return [(p.grid_V, round(p.plate_V, 3)) for p in h.doc.load_line.tangents.marked]


def at_ac(volts):
    """The viewport position of the AC load line (through the operating point at 150 V, 75 mA, slope -1 mA/V)."""
    return cal.to_image(DataPoint(x=volts, y=225.0 - volts))


def slide_ac(h, volts):
    h.mode.on_click(ImagePoint(*at_ac(volts)))


def click_ac(h, volts):
    slide_ac(h, volts)
    tool = h.mode._grid_tool
    if not tool.session.adjusted:
        tool._rotate(0.01)
    tool._accept()


def ac_grid(h):
    return [(p.grid_V, round(p.plate_V, 3)) for p in h.doc.load_line.ac_load_line.tangents.marked]


# ---- the file: shape and relations are checked
def document_with(tangents=None, **flags):
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    line.operating_point_plate_V = 150.0
    line.ac_load_line = AcLoadLine(rl_kohm=2.0)
    doc = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=cal, load_line=line)
    data = json.loads(json.dumps(doc.to_dict(GRAPH_FILE)))
    data["load_line"]["ac_load_line"].update(flags)
    if tangents is not None:
        data["load_line"]["ac_load_line"]["grid_tangents"] = tangents
    return data


def problems_of(**kw):
    return validate_document(document_with(**kw), GRAPH_FILE)


# ---- editing a grid voltage (on either line): any number, a warning if the order breaks, calculations check the order
from pcg.calc.tube_calc import small_signal  # noqa: E402
from pcg.core import grid_rules  # noqa: E402
from pcg.core import operating_params  # noqa: E402
from pcg.presentation.idle_hint import idle_hint  # noqa: E402


####################################################################################################
##  AC LOAD LINE  >  AC grid tangents: data and file
####################################################################################################
def test_data():
    with grid_popups():
        # ---- the data: kept with the AC load line, written only when there, read back
        ac = AcLoadLine(rl_kohm=2.0)
        plain = ac.to_dict()
        check("grid_tangents" not in plain and "grid_tangents_visible" not in plain and "grid_labels_visible" not in plain,
              "nothing extra written without tangents")
        ac.tangents.marked = [GridTangent(grid_V=0.0, plate_V=140.0, slope_mA_per_V=0.3)]
        ac.tangents.visible = False
        ac.tangents.labels_visible = False
        data = ac.to_dict()
        check(data["grid_tangents"] == [{"grid_V": 0.0, "plate_V": 140.0, "slope_mA_per_V": 0.3}]
              and data["grid_tangents_visible"] is False and data["grid_labels_visible"] is False, f"written {data}")
        back = AcLoadLine.from_dict(data)
        check(back.tangents.marked == ac.tangents.marked and not back.tangents.visible and not back.tangents.labels_visible,
              "read back")
        check(AcLoadLine.from_dict(plain) == AcLoadLine(rl_kohm=2.0) and AcLoadLine.from_dict(plain).tangents.visible, "defaults")


def test_two_lines_as_one_interface():
    with grid_popups():
        # ---- the two lines as one interface
        h = make(operating=150.0)
        check([line.kind for line in lines_with_tangents(h.doc.load_line)] == [LoadLineKind.DC], "no AC load line: only the DC line")
        check(line_with_tangents(h.doc.load_line, LoadLineKind.AC) is None, "no AC load line: no AC line")
        h = make(operating=None, ac_points=[])
        check([line.kind for line in lines_with_tangents(h.doc.load_line)] == [LoadLineKind.DC], "no operating point: only the DC line")
        h = make(operating=150.0, ac_points=[(0.0, 140.0)])
        dc, ac_line = lines_with_tangents(h.doc.load_line)
        check(isinstance(dc, DcLineWithTangents) and isinstance(ac_line, AcLineWithTangents), "both lines")
        check(line_with_tangents(h.doc.load_line, LoadLineKind.DC).kind is LoadLineKind.DC and
              line_with_tangents(h.doc.load_line, LoadLineKind.AC).kind is LoadLineKind.AC, "each line by its kind")
        check(line_with_tangents(None, LoadLineKind.DC) is None, "no load line")
        check(abs(ac_line.current_at(140.0) - 85.0) < 1e-9 and ac_line.spans(200.0) and not ac_line.spans(230.0), "AC spans")
        check(ac_line.spans(0.0) and not ac_line.spans(-1.0), "AC from 0 V on")
        h.doc.load_line.ac_load_line.tangents.visible = False
        check(h.doc.load_line.ac_load_line.tangents.visible is False and h.doc.load_line.tangents.visible, "own flags")

        good = [
            {"grid_V": 0.0, "plate_V": 140.0, "slope_mA_per_V": 0.3},
            {"grid_V": -2.0, "plate_V": 180.0, "slope_mA_per_V": 0.2}]
        check(problems_of(tangents=good) == [], f"fine: {problems_of(tangents=good)}")
        check(any("grid_tangents must be a list" in p for p in problems_of(tangents="x")), "not a list")
        check(any("must be an object" in p for p in problems_of(tangents=[1])), "not objects")
        check(problems_of(tangents=[good[0], {**good[1], "grid_V": 1.0}]) == [], "grid voltages out of order: allowed")
        check(any("not on the load line" in p for p in problems_of(tangents=[{**good[0], "plate_V": 400.0}])), "off the line")
        check(any("true or false" in p for p in problems_of(tangents=good, grid_labels_visible="no")), "a flag")
        check(any("finite" in p for p in problems_of(tangents=[{**good[0], "slope_mA_per_V": float("inf")}])), "infinite")


####################################################################################################
##  AC LOAD LINE  >  AC grid tangents: marking tool
####################################################################################################
def test_marking_hides_the_dc_line():
    with grid_popups() as popups:
        # ---- marking on the AC line: the DC line, its tangents and labels are hidden while it runs
        popups.answers[:] = [(0.0, False), (-2.0, False), (-4.0, False)]
        h = make(points=[(0.0, 100.0), (-2.0, 200.0)], operating=150.0, ac_points=[])
        tool = h.mode._grid_tool
        check(offered(h.mode, AC_GRID_MARK) and not offered(h.mode, STR.MENU_GRID_REMOVE_ALL.format(kind=STR.LINE_KIND_AC)), "menu: mark only")
        h.mode._mark_ac_grid_tangents()
        check(kind_of(tool) is gt.MarkingSession and tool.session.target.kind is LoadLineKind.AC and tool.hidden_kind() is LoadLineKind.DC,
              "an AC session hides the DC line")
        check(h.mode.grid_hidden_line() is LoadLineKind.DC, "the mode tells the overlay")
        check(h.doc.load_line.tangents.visible, "(only for display: no flag is changed)")
        slide_ac(h, 140.0)
        gauge = tool.gauge()
        check(gauge is not None and gauge.line is LoadLineKind.AC, "the gauge sits on the AC line")
        check(abs(tool._center_in_viewport()[1] - at_ac(140.0)[1]) < 1e-6, "the pin is on the AC line")
        tool._accept()
        click_ac(h, 180.0)
        check(ac_grid(h) == [(0.0, 140.0), (-2.0, 180.0)], f"two AC tangents {ac_grid(h)}")
        popups.warnings.clear()
        h.mode._finish_marking_grid()
        check(tool.session is None and tool.session is None and not popups.warnings,
              "done: the operating point is between the two AC tangents, so no question")
        check(h.committed[-1] == STR.GRID_MSG_MARKED.format(count=2), "committed")
        check(h.log.count("fit") == 1, "done on the AC load line zooms back to the whole image too")
        check(h.doc.load_line.tangents.visible is False and h.doc.load_line.interpolated_tangent_visible is False,
              "the DC tangents are hidden from now on (sticky)")
        check(len(h.doc.load_line.tangents.marked) == 2, "(they are kept)")
        check(h.mode.grid_hidden_line() is None, "nothing hidden afterwards")


def test_operating_point_outside_the_tangents():
    with grid_popups() as popups:
        # ---- AC tangents that do not have the operating point between them: Done asks, as on the DC line
        h = make(points=[(0.0, 100.0), (-2.0, 200.0)], operating=150.0, ac_points=[])
        tool = h.mode._grid_tool
        popups.answers[:] = [(-2.0, False), (-4.0, False), (-6.0, False)]  # (two tangents; the last is for the section below)
        h.mode._mark_ac_grid_tangents()
        click_ac(h, 180.0)
        click_ac(h, 220.0)  # both to the right of the operating point at 150 V
        popups.warnings.clear()
        popups.anyway_answers[:] = [False]
        h.mode._finish_marking_grid()
        check(popups.warnings == [(STR.GRID_POPUP_TITLE, STR.GRID_OPERATING_BETWEEN, STR.BTN_DONE, STR.GRID_CONTINUE_ADDING)],
              f"the question is asked for the AC line too {popups.warnings}")
        check(kind_of(tool) is gt.MarkingSession and not h.committed, "Continue adding: the AC session goes on")
        popups.anyway_answers[:] = [True]
        h.mode._finish_marking_grid()
        check(tool.session is None and h.committed[-1] == STR.GRID_MSG_MARKED.format(count=2), "Done anyway")


def test_cancel():
    with grid_popups() as popups:
        # ---- Cancel: back as it was, the DC tangents stay shown
        h = make(points=[(0.0, 100.0), (-2.0, 200.0)], operating=150.0, ac_points=[(0.0, 130.0)])
        tool = h.mode._grid_tool
        h.mode._mark_ac_grid_tangents()
        popups.answers[:] = [(-6.0, False)]
        click_ac(h, 160.0)
        tool.cancel()
        check(ac_grid(h) == [(0.0, 130.0)] and h.doc.load_line.tangents.visible and tool.session is None,
              "cancelled: the old AC tangents are back")


def test_second_set_leaves_the_dc_tangents_shown():
    with grid_popups() as popups:
        # ---- the second set does not hide the DC tangents again (the user may have shown them)
        h = make(points=[(0.0, 100.0), (-2.0, 200.0)], operating=150.0, ac_points=[(0.0, 130.0)])
        tool = h.mode._grid_tool
        h.doc.load_line.tangents.visible = True
        popups.answers[:] = [(-3.0, False)]
        tool.start_add(ViewportPoint(*at_ac(170.0)), kind=LoadLineKind.AC)
        check(kind_of(tool) is gt.AddingSession and tool.hidden_kind() is LoadLineKind.DC, "adding on the AC line")
        tool._accept()
        check(ac_grid(h) == [(0.0, 130.0), (-3.0, 170.0)] and h.doc.load_line.tangents.visible,
              f"added: {ac_grid(h)}; the DC tangents stay as they are")


def test_dc_session_hides_the_ac_line():
    with grid_popups():
        # ---- the DC session hides the AC line
        h = make(points=[], operating=150.0, ac_points=[(0.0, 130.0)])
        h.mode._mark_grid_tangents()
        check(h.mode._grid_tool.hidden_kind() is LoadLineKind.AC and h.mode.grid_hidden_line() is LoadLineKind.AC, "DC hides AC")
        h.mode._grid_tool.cancel()
        check(h.mode.grid_hidden_line() is None, "and shows it again")


def test_pointing_at_tangents_on_either_line():
    with grid_popups() as popups:
        # ---- pointing at tangents on either line: kind and place
        h = make(points=[(0.0, 60.0), (-2.0, 100.0)], operating=150.0, ac_points=[(0.0, 140.0), (-2.0, 180.0)])
        tool = h.mode._grid_tool
        hit = tool.nearest_tangent(ViewportPoint(*at_ac(180.0)))
        check(hit is not None and hit.kind is LoadLineKind.AC and hit.tangent is tan(tool, 1, kind=LoadLineKind.AC), f"AC tangent {hit}")
        hit = tool.nearest_tangent(ViewportPoint(*at(100.0)))
        check(hit is not None and hit.kind is LoadLineKind.DC and hit.tangent is tan(tool, 1), f"DC tangent {hit}")
        h.doc.load_line.ac_load_line.tangents.visible = False
        check(tool.nearest_tangent(ViewportPoint(*at_ac(180.0))) is None, "hidden AC tangents are not there to point at")
        h.doc.load_line.ac_load_line.tangents.visible = True

        # ---- move and remove one AC tangent
        popups.answers[:] = []
        tool.start_adjust(tan(tool, 1, kind=LoadLineKind.AC), kind=LoadLineKind.AC)
        check(kind_of(tool) is gt.AdjustingSession and tool.session.target.kind is LoadLineKind.AC, "moving an AC tangent")
        slide_ac(h, 190.0)
        tool._accept()
        check(ac_grid(h) == [(0.0, 140.0), (-2.0, 190.0)] and len(h.doc.load_line.tangents.marked) == 2, f"moved {ac_grid(h)}")
        tool.remove_tangent(tan(tool, 0, kind=LoadLineKind.AC), kind=LoadLineKind.AC)
        check(ac_grid(h) == [(-2.0, 190.0)], "removed")
        tool.remove_tangent(tan(tool, 0, kind=LoadLineKind.AC), kind=LoadLineKind.AC)
        check(ac_grid(h) == [] and h.doc.load_line.ac_load_line.tangents.labels_visible, "the last one: labels back to the default")
        check(len(h.doc.load_line.tangents.marked) == 2, "the DC tangents were not touched")


####################################################################################################
##  AC LOAD LINE  >  AC grid tangents: menus and locks
####################################################################################################
def test_menus():
    with grid_popups():
        # ---- the menus: right-click on the AC line and the Load Line menu
        h = make(points=[(0.0, 100.0), (-2.0, 200.0)], operating=150.0, ac_points=[])
        check(offered(h.mode, AC_GRID_MARK) and not offered(h.mode, STR.MENU_GRID_REMOVE_ALL.format(kind=STR.LINE_KIND_AC)), "menu state without AC tangents")
        texts = [e.text if e else None for e in h.mode.context_menu_entries(at_ac(200.0))]
        check(texts == [AC_GRID_MARK, AC_GRID_ADD, REMOVE_AC_LINE, None, STR.VISIBILITY_MENU],
              f"AC line menu {texts}")
        texts = [e.text if e else None for e in h.mode.context_menu_entries(at(250.0))]
        check(AC_GRID_MARK not in texts and DC_GRID_ADD in texts, "the DC line keeps its own menu")
        h.doc.load_line.ac_load_line.tangents.marked = [GridTangent(grid_V=0.0, plate_V=60.0, slope_mA_per_V=0.3)]
        check(offered(h.mode, STR.MENU_GRID_REMOVE_ALL.format(kind=STR.LINE_KIND_AC)), "menu state with AC tangents")
        texts = [e.text if e else None for e in h.mode.context_menu_entries(at_ac(200.0))]
        check(AC_GRID_MARK not in texts and AC_GRID_ADD in texts, "marking replaces: only when none")
        texts = [e.text for e in h.mode.context_menu_entries(at_ac(60.0))]
        check(texts == [STR.MENU_GRID_EDIT_VOLTAGE, STR.MENU_GRID_ADJUST, STR.MENU_GRID_REMOVE],
              f"on an AC tangent {texts}")
        h.mode._remove_ac_grid_tangents()
        check(h.doc.load_line.ac_load_line.tangents.marked == [] and h.committed[-1] == STR.GRID_MSG_REMOVED, "Remove AC tangents")


def test_what_the_tangents_lock():
    with grid_popups() as popups:
        # ---- what the tangents lock
        h = make(points=[], operating=150.0, ac_points=[(0.0, 140.0)])
        check(h.mode._allowed_operations().axis_points_lock_reason, "AC tangents lock the axis points")
        h.doc.load_line.ac_load_line.tangents.marked = []
        check(h.mode._allowed_operations().axis_points_lock_reason is None, "without them: not locked")
        h.doc.load_line.ac_load_line.tangents.marked = [GridTangent(grid_V=0.0, plate_V=140.0, slope_mA_per_V=0.3)]
        asked_before = len(popups.asked)
        h.mode._set_ac_load_line()
        check(len(popups.asked) == asked_before and h.doc.load_line.ac_load_line.rl_kohm == 2.0, "no AC load line change with tangents")
        h.mode._remove_ac_load_line()
        check(h.doc.load_line.ac_load_line is None, "removing the AC load line takes its tangents with it")


####################################################################################################
##  GRID TANGENTS  >  Editing: grid voltage
####################################################################################################
def test_editing():
    with grid_popups() as popups:
        h = make(points=[(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)], operating=150.0, ac_points=[(0.0, 140.0), (-2.0, 180.0)])
        tool = h.mode._grid_tool
        popups.warnings.clear()
        popups.answers[:] = [(-3.0, False)]
        tool.edit_voltage(tan(tool, 1))
        check(popups.asked[-1][0] == "-2" and [p.grid_V for p in h.doc.load_line.tangents.marked] == [0.0, -3.0, -4.0]
              and not popups.warnings and h.committed[-1] == STR.GRID_MSG_VOLTAGE_EDITED, "edited in order: no warning")
        check(tool.session is None and tool.session is None, "no session was left")
        check(popups.asked[-1][1]([5.0]) is None, "the popup does not refuse a voltage")
        popups.anyway_answers[:] = [False, True]
        popups.answers[:] = [(1.0, False), (-9.0, False)]
        tool.edit_voltage(tan(tool, 1))  # 1 V after 0 V is out of order: "Edit again"; then -9 V (before -4 V) is out of order too
        check(len(popups.warnings) == 2 and popups.warnings[0][2] == STR.GRID_EDIT_KEEP and popups.warnings[0][3] == STR.GRID_EDIT_AGAIN, "warned")
        check(popups.asked[-1][0] == "1", "the popup came back with what was entered")
        check([p.grid_V for p in h.doc.load_line.tangents.marked] == [0.0, -9.0, -4.0], "kept after the warning")
        check(not grid_rules.grid_ordered(h.doc.load_line.tangents.marked), "now out of order")
        check(small_signal(replace(h.doc.load_line, ac_load_line=None), 150.0) is None,
              "no small-signal values from tangents out of order")
        check(small_signal(h.doc.load_line, 150.0).source is LoadLineKind.AC, "(with an AC line that has usable tangents, theirs)")
        check(not operating_params.may_be_defined(h.doc.load_line), "no operating point by parameters")
        check(idle_hint(h.doc, True) == STR.GRID_UNORDERED.format(lines=STR.LINE_DC), "the hint says so, naming the line")
        check(popups.warnings[0][1] == STR.GRID_UNORDERED.format(lines=STR.LINE_DC), "so does the warning")
        check(validate_document(json.loads(json.dumps(Document(
            image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=cal,
            load_line=h.doc.load_line).to_dict(GRAPH_FILE))), GRAPH_FILE) == [], "such a file still loads")
        popups.anyway_answers[:] = []
        popups.answers[:] = [(-6.0, False)]
        tool.edit_voltage(tan(tool, 1))
        check(grid_rules.grid_ordered(h.doc.load_line.tangents.marked) is False, "-6 after 0 and before -4: still wrong")
        popups.answers[:] = [(-2.0, False)]
        tool.edit_voltage(tan(tool, 1))
        check(grid_rules.grid_ordered(h.doc.load_line.tangents.marked) and small_signal(h.doc.load_line, 150.0) is not None,
              "put right: calculations are back")
        popups.answers[:] = [(-5.0, False)]
        tool.edit_voltage(tan(tool, 0, kind=LoadLineKind.AC), kind=LoadLineKind.AC)
        check([p.grid_V for p in h.doc.load_line.ac_load_line.tangents.marked] == [-5.0, -2.0] and len(popups.warnings) >= 3,
              "an AC tangent: the same, the DC ones untouched")
        check(popups.warnings[-1][1] == STR.GRID_UNORDERED.format(lines=STR.LINE_AC), "the warning names the AC line")
        popups.answers[:] = [None]
        before = list(h.doc.load_line.tangents.marked)
        tool.edit_voltage(tan(tool, 0))
        check(h.doc.load_line.tangents.marked == before, "cancelled")


test_data()
test_two_lines_as_one_interface()
test_marking_hides_the_dc_line()
test_operating_point_outside_the_tangents()
test_cancel()
test_second_set_leaves_the_dc_tangents_shown()
test_dc_session_hides_the_ac_line()
test_pointing_at_tangents_on_either_line()
test_menus()
test_what_the_tangents_lock()
test_editing()
check.finish()
