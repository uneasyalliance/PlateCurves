#
#  test_modes.py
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

"""Tests of the modes (pcg/ui/tools/modes.py) with a fake host window: what each mode allows, the menus, the
right-click menu entries, the pointer, Esc, and the commands."""
import copy
import types
from dataclasses import replace

from qt_stubs import FakeImage, QMessageBox

from helpers import patched, limits, limit_text, DC_GRID_ADD, DC_GRID_MARK, LINE_REMOVED_DC, REMOVE_DC_LINE, label_of

from pcg.ui.graph_labels import GraphLabels
import pcg.ui.tools.modes as modes
from pcg.core.aliases import DataPoint, ImagePoint, ViewportPoint
from pcg import strings as STR
from pcg.core.axis_calibration import AXIS_POINT_NAMES, AxisCalibration as AC, AxisPoint
from pcg.core.constants import DEFAULT_GRID_CURRENT_V
from pcg.core.display import Background, LabeledElementVisibility
from pcg.core.document import Document
from pcg.core.electrical_limits import CURRENT, ELECTRICAL_LIMITS, POWER, VOLTAGE
from pcg.core.ac_load_line import AcLoadLine
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.presentation.visibility_items import Section
from pcg.ui.tools.modes import MenuState, mode_for
from pcg.core.mode_id import ModeId
from pcg.ui.tools.grid_tool import MarkingSession, SavedGrid, TangentHit
from pcg.core.tangent_line import DcTangentLine, LoadLineKind

S = ModeId
Btn = QMessageBox.StandardButton
cal = AC(origin_x_px=10, origin_y_px=70, angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


def make_host(mode_id=S.GRAPH, axes=cal, axes_visible=True, **doc_kw):
    calls = []
    h = types.SimpleNamespace(
        doc=Document(axes=None if axes is None else replace(
            copy.deepcopy(axes), lines_visible=axes_visible, numbers_visible=axes_visible, titles_visible=axes_visible), **doc_kw),
        calls=calls, committed=[], scene=None,
        view=types.SimpleNamespace(
            set_picking=lambda on, small_cursor=False: None, viewport_point=lambda point: ViewportPoint(*point),
            focus_view=lambda: None,
            zoom_scale=lambda: 1.0, viewport_point_of_global=lambda pos: ViewportPoint(*pos),
            scene_point_of_global=lambda pos: ImagePoint(*pos)))  # the viewport is the image, unzoomed
    h.redraws = []
    h.label_under = None  # the label the pointer is on
    h.graph_labels = GraphLabels(scene=None, host=h)
    h.graph_labels.label_at = lambda pt: h.label_under
    h.redraw_overlays = lambda: h.redraws.append(h.mode.load_line_highlighted())
    h.image = None if mode_id == S.EMPTY else FakeImage(450, 450)
    h.save = lambda: calls.append("save")
    h._set_mode = lambda st: (h.mode.leave(), setattr(h, "mode", mode_for(st, h)))
    h._set_modified = lambda m: setattr(h.doc, "modified", m)
    h.commit = lambda message=None: h.committed.append(message)
    fake_tool = types.SimpleNamespace(
        picking=False,
        cancel=lambda message: calls.append(("cancel", message)),
        handle_escape=lambda: calls.append("escape") or True,
        update_near=lambda pt: calls.append("near"),
        set_near=lambda which: None,
        on_pick_hover=lambda pt: calls.append("pick_hover"),
        start_define=lambda: calls.append("define"),
        axis_point_near=lambda pos: None,
        near_point=None,
    )
    h.mode = mode_for(mode_id, h)
    if hasattr(h.mode, "_axis_tool"):
        h.mode._axis_tool = fake_tool  # the template mode's own tool, replaced by a fake
    return h


FAR = (400.0, 400.0)  # a viewport position away from everything on the graph (outside the plot rectangle)

INSIDE = (30.0, 55.0)  # inside the plot rectangle, away from its edges and from everything drawn


def texts(entries):
    return ["--" if e is None else e[0] for e in entries]


ON_LINE_MENU = [
    STR.MENU_OPERATING_SET, DC_GRID_MARK, DC_GRID_ADD, REMOVE_DC_LINE, "--", STR.VISIBILITY_MENU]


def labeled(mode_id=S.GRAPH, **kw):
    h = make_host(mode_id, **kw)
    h.show_status_message = lambda text: None
    return h


# ---------------------------------------------------------------- one tool at a time


def with_tools(**kw):
    h = make_host(**kw)
    h.line_tool_calls = []
    h.update_menus = lambda: None
    h.show_status_message = lambda text: None
    h.clear_prompt = lambda: None
    h.mode._load_lines.draw_resistor = lambda: h.line_tool_calls.append("draw_resistor")
    h.mode._load_lines.draw_resistor_cathode = lambda: h.line_tool_calls.append("draw_cathode")
    h.mode._load_lines.draw_constant_current = lambda: h.line_tool_calls.append("draw_constant")
    h.mode._grid_tool.start_marking = lambda: h.line_tool_calls.append("mark")
    h.mode._load_lines.start_pick = lambda: h.line_tool_calls.append("pick")
    return h


# ---------------------------------------------------------------- the menu bar
ALL = ("file", "graph", "load_line", "view", "help")
NO_LOAD_LINE = ("file", "graph", "view", "help")  # no axes: nothing to draw on yet


def load_items(**kw):
    """The texts of the Load Line menu's items that are not grayed out."""
    return [e.text for e in make_host(S.GRAPH, **kw).mode.load_line_menu_entries() if e is not None and e.enabled]


def graph(mode_id, **kw):
    entries = make_host(mode_id, **kw).mode.graph_menu_entries()
    return [e if e is None else (e.text, e.enabled, e.checked) for e in entries]


GENERAL = texts(make_host(S.GRAPH).mode.graph_menu_entries())

# the axes: on an axis line or outside the plot rectangle (shown or not), above the limits and below the load lines
AXES_MENU = [STR.VISIBILITY_MENU, STR.LABEL_ADD, STR.LABELS_ALL_BACKGROUNDS]


# ---------------------------------------------------------------- commands
def edit(reply, mode_id=S.GRAPH, anyway=True, grid_current=None, **kw):
    """Run "Electrical limits..." with the popup answered by `reply` (one value or None per limit, then the grid current
    `grid_current`; a list of replies is taken in turn) and the off-graph question answered `anyway`; returns the host,
    the popups' arguments and the off-graph questions asked."""
    h = make_host(mode_id, **kw)
    shown, asked = [], []
    replies = reply if reply and isinstance(reply[0], list) else [reply]

    def ask(**k):
        shown.append(dict(
            k,
            fields=[(f.label, f.text) for f in k["fields"]],
            below_zero=[f.below_zero for f in k["fields"]]))
        answer = replies.pop(0) if replies else None
        return None if answer is None else [*answer, grid_current]

    with patched(modes, ask_optional_numbers=ask, ask_anyway=lambda **k: asked.append(k) or anyway):
        h.mode._edit_limits()
    return h, shown, asked


GRID_FIELD = (STR.GRID_CURRENT_FIELD.format(unit=STR.UNIT_VOLT), "")


# ---- an AC load line on a line with a cathode resistor locks the DC grid tangents (they give its operating point)


def locked_host(rk_kohm, ac_load_line=True):
    line = LoadLine.resistor(ra_kohm=50.0, b_plus_V=300.0, rk_kohm=rk_kohm)
    line.tangents.points = [GridTangent(grid_V=-1.0, plate_V=80.0, slope_mA_per_V=0.05),
                          GridTangent(grid_V=-4.0, plate_V=200.0, slope_mA_per_V=0.03)]
    if not line.has_cathode_resistor():
        line.operating_point_plate_V = 150.0
    if ac_load_line:
        line.ac_load_line = AcLoadLine(rl_kohm=100.0)
        line.ac_load_line.tangents.points = [GridTangent(grid_V=-2.0, plate_V=120.0, slope_mA_per_V=0.04)]
    return make_host(S.GRAPH, load_line=line)


def by_text(entries):
    return {e.text: e for e in entries if e is not None}


####################################################################################################
##  APPLICATION SHELL  >  Modes and what is allowed
####################################################################################################
def test_what_each_mode_allows():
    # ---------------------------------------------------------------- what each mode allows
    assert [type(mode_for(s, make_host(s))).__name__ for s in S] == ["EmptyMode", "GraphMode"]
    for mode_id, can_save_as in [(S.EMPTY, False), (S.GRAPH, True)]:
        m = make_host(mode_id).mode
        assert (m.mode_id, m.can_save_as()) == (mode_id, can_save_as), mode_id
    assert make_host(S.GRAPH, axes=None).mode.can_save_as() is False  # a file needs its axes
    assert make_host(S.GRAPH).mode.can_save_as() is True  # ... but not a load line
    h = make_host(S.GRAPH)
    h.mode._grid_tool.session = MarkingSession(tool=h.mode._grid_tool, target=None, saved=SavedGrid(tangents=[], labels_shown=True))  # (target: not used)
    assert h.mode.can_save_as() is False  # not while grid tangents are marked
    assert make_host(S.GRAPH).mode._allowed_operations().draw_load_line is True
    assert make_host(S.GRAPH, axes=None).mode._allowed_operations().draw_load_line is False  # drawing needs axes
    print("capabilities: ok")


def test_tools_the_graph_mode_owns():
    # ---------------------------------------------------------------- the tools the graph mode owns
    for name in ("_axis_tool", "_load_lines", "_grid_tool"):
        assert hasattr(make_host(S.GRAPH).mode, name) and not hasattr(make_host(S.EMPTY).mode, name), name
    make_host(S.GRAPH, axes=None)  # (no axes is a normal state now)
    print("tools: ok")


def test_esc_leaving_and_the_pointer():
    # ---------------------------------------------------------------- Esc, leaving, and the pointer
    h = make_host()
    assert h.mode.axes_forced() is False
    h.mode._axis_tool.near_point = AxisPoint.ORIGIN  # the pointer is near an axis point: hidden axes are drawn
    assert h.mode.axes_forced() is True
    h.calls.clear()
    h.mode._axis_tool.on_click = lambda pt: h.calls.append(("click", pt.x))
    h.mode._axis_tool.set_near = lambda which: h.calls.append(("near", which))
    h.mode.on_click(ImagePoint(5, 6))
    h.mode.pointer_exited_viewport()
    assert h.calls == [("click", 5), ("near", None)]
    make_host(S.EMPTY).mode.on_click(ImagePoint(5, 6))  # clicks and pointer moves mean nothing with nothing open
    make_host(S.EMPTY).mode.pointer_exited_viewport()
    h = make_host()
    h.calls.clear()
    assert h.mode.handle_escape() is False and h.calls == []  # idle: Esc means nothing
    h.mode._axis_tool.picking = True
    assert h.mode.handle_escape() is True and h.calls == ["escape"]  # an axis point being picked
    h.mode._axis_tool.handle_escape = lambda: False
    assert h.mode.handle_escape() is False and make_host(S.EMPTY).mode.handle_escape() is False
    h = make_host(load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
    h.show_status_message = lambda text: None
    h.clear_prompt = lambda: None
    h.update_menus = lambda: None
    h.mode._axis_tool.handle_escape = lambda: h.calls.append("escape") or True
    h.calls.clear()
    h.mode._load_lines.picking = True  # an operating point being chosen: Esc is the load line tool's, not the axis tool's
    assert h.mode.handle_escape() is True and not h.mode._load_lines.picking and h.calls == []
    h = make_host()
    h.calls.clear()
    h.mode.leave()
    assert h.calls == [("cancel", None)]  # leaving drops a point being picked

    h = make_host()
    assert h.mode.hover(ImagePoint(50, 40)) == STR.POINT_READING.format(volts=STR.volts(200.0),
            ma=STR.milliamps(46.2)) and h.calls == ["near"]  # the hover circle, then the readout
    assert h.mode.hover(ImagePoint(300, 300)) is None
    h.mode._axis_tool.picking = True
    h.calls.clear()
    assert h.mode.hover(ImagePoint(50, 40)) is None and h.calls == ["near", "pick_hover"]  # picking: no readout
    h = make_host(S.GRAPH, load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
    assert h.mode.hover(ImagePoint(50, 40)) == STR.POINT_READING.format(volts=STR.volts(200.0),
            ma=STR.milliamps(46.2)) and h.calls == ["near"]  # (the readout is also there with a load line)
    assert make_host(S.EMPTY).mode.hover(ImagePoint(50, 40)) is None
    assert make_host(S.GRAPH, axes=None).mode.hover(ImagePoint(50, 40)) is None  # no axes yet
    print("pointer: ok")

    h = with_tools()
    h.mode._draw_resistor_load_line()  # axes are defined: the drawing starts, with no question about a template
    h.mode._draw_resistor_cathode_load_line()
    h.mode._draw_constant_current_load_line()
    assert h.line_tool_calls == ["draw_resistor", "draw_cathode", "draw_constant"]
    assert h.calls == [] and h.mode.mode_id == S.GRAPH
    h = with_tools(axes=None)
    h.mode._draw_resistor_load_line()  # no axes: nothing is drawn
    h.mode._draw_resistor_cathode_load_line()
    h.mode._draw_constant_current_load_line()
    assert h.line_tool_calls == []
    # while anything is under way, nothing else starts
    for busy_name, set_busy in (("axes", lambda h: setattr(h.mode._axis_tool, "picking", True)),
                                ("operating point", lambda h: setattr(h.mode._load_lines, "picking", True)),
                                ("grid", lambda h: setattr(h.mode._grid_tool, "session", MarkingSession(
                                        tool=h.mode._grid_tool,
                                        target=DcTangentLine(h.doc.load_line),
                                        saved=SavedGrid(tangents=[], labels_shown=True))))):
        h = with_tools(load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
        set_busy(h)
        h.mode._draw_resistor_load_line()
        h.mode._draw_resistor_cathode_load_line()
        h.mode._draw_constant_current_load_line()
        h.mode._select_operating_point()
        h.mode._mark_grid_tangents()
        h.mode._start_define_axes()
        assert h.line_tool_calls == [] and h.calls == [], busy_name
        assert h.mode.can_save_as() is False and h.mode.can_edit_labels() is False, busy_name
        assert h.mode.context_menu_entries(FAR) == [] and h.mode.menu_state().busy, busy_name
    # idle with a load line: the tools start
    h = with_tools(load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
    h.mode._select_operating_point()
    h.mode._mark_grid_tangents()
    assert h.line_tool_calls == ["pick", "mark"] and not h.mode.menu_state().busy
    # the axes can be defined when there are none
    h = with_tools(axes=None)
    h.mode._start_define_axes()
    assert h.calls == ["define"]
    print("one activity at a time: ok")


####################################################################################################
##  APPLICATION SHELL  >  Menu bar
####################################################################################################
def test_menu_bar():
    assert make_host(S.EMPTY).mode.menu_state() == MenuState(menus=("file", "help"))
    assert make_host(S.GRAPH, axes=None).mode.menu_state() == MenuState(menus=NO_LOAD_LINE, close=True)
    assert make_host(S.GRAPH).mode.menu_state() == MenuState(menus=ALL, close=True)

    assert make_host(S.EMPTY).mode.load_line_menu_entries() == [] == make_host(S.GRAPH, axes=None).mode.load_line_menu_entries()
    assert load_items() == [STR.MENU_DRAW_LOAD_LINE]
    assert load_items(load_line=LoadLine.constant_current(current_mA=1.0)) == [
        REMOVE_DC_LINE, STR.MENU_OPERATING_SELECT, DC_GRID_MARK]
    res = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    assert load_items(load_line=res) == [REMOVE_DC_LINE, STR.MENU_OPERATING_SELECT, DC_GRID_MARK]
    res.operating_point_plate_V = res.volts_at_ma(plate_mA=40.0)
    assert load_items(load_line=res) == [
        REMOVE_DC_LINE, STR.MENU_OPERATING_SELECT, STR.MENU_OPERATING_REMOVE, STR.MENU_AC_LOAD_LINE, DC_GRID_MARK]
    off_plot = LoadLine.constant_current(current_mA=500.0)  # no part of it in the plot: nothing to put a point on
    assert load_items(load_line=off_plot) == [REMOVE_DC_LINE, DC_GRID_MARK]

    assert make_host(S.EMPTY).mode.graph_menu_entries() == []
    assert graph(S.GRAPH, axes=None) == [(STR.AXES_DEFINE, True, None), (STR.LIMITS_EDIT, False, None)]
    assert graph(S.GRAPH) == [
        (STR.VISIBILITY_MENU, True, None), (STR.LIMITS_EDIT, True, None), (STR.LABELS_ALL_BACKGROUNDS, True, None)]
    print("menu states: ok")


def test_change_all_labels_background_menu():
    # Graph > Change all labels background: a submenu with the three backgrounds
    entry = [e for e in make_host(S.GRAPH).mode.graph_menu_entries() if e and e.text == STR.LABELS_ALL_BACKGROUNDS][0]
    assert entry.text == STR.LABELS_ALL_BACKGROUNDS and entry.slot is None and entry.enabled
    assert [e.text for e in entry.items] == [STR.BACKGROUND_OPAQUE, STR.BACKGROUND_TRANSLUCENT,
            STR.BACKGROUND_TRANSPARENT]
    h = make_host(S.GRAPH, electrical_limits=limits(power=2.0))
    h.show_status_message = lambda text: None
    sub_entries = [e for e in h.mode.graph_menu_entries() if e and e.text == STR.LABELS_ALL_BACKGROUNDS][0].items
    sub_entries[0].slot()
    assert POWER.defined(h.doc).label_settings.background.value == "opaque"
    assert h.doc.axes.x_title_settings.background.value == "opaque"
    assert h.committed == [None], h.committed  # (no status message)
    sub_entries[0].slot()  # nothing to change: no edit
    assert len(h.committed) == 1
    h = make_host(S.GRAPH)
    h.shown = []
    h.show_status_message = h.shown.append
    h.graph_labels._set_all_backgrounds(Background.TRANSPARENT)  # (they are transparent already)
    assert h.shown == [] and h.committed == []
    h = make_host(S.GRAPH, axes=None)
    h.graph_labels._set_all_backgrounds(Background.OPAQUE)  # no axes: no labels
    assert h.committed == []
    assert not any(e and e.items for e in make_host(S.GRAPH, axes=None).mode.graph_menu_entries())  # (no submenu)


####################################################################################################
##  APPLICATION SHELL  >  Title, unsaved changes, close
####################################################################################################
def test_title_of_a_changed_image():
    # ---------------------------------------------------------------- the title of a changed fresh image
    h = make_host(title_name="g.png")
    h.mode.document_modified()
    assert h.doc.title_name == STR.TITLE_UNTITLED
    h = make_host(title_name=STR.TITLE_UNTITLED, file_paths={"template": "/t.pcg_tmpl"})  # an opened template
    h.mode.document_modified()
    assert h.doc.title_name == STR.TITLE_UNTITLED
    h = make_host(S.GRAPH, title_name="g.pcg", file_paths={"graph": "/g.pcg"})  # a saved graph keeps its name
    h.mode.document_modified()
    assert h.doc.title_name == "g.pcg"
    print("titles: ok")


####################################################################################################
##  APPLICATION SHELL  >  Right-click menu routing
####################################################################################################
def test_right_click_menu_entries():
    on_line = cal.to_image(DataPoint(x=200, y=50))
    volts_line = cal.to_image(DataPoint(x=200, y=0))  # the max voltage line is vertical here

    # ---------------------------------------------------------------- the right-click menu entries

    assert make_host(S.EMPTY).mode.context_menu_entries(FAR) == []
    for kw in ({}, {"electrical_limits": limits(power=1.0, current=5.0, hidden=("current",)), "axes_visible": False},
               {"axes": None}):  # the general menu is exactly the Graph menu: same items, same state
        h = make_host(**kw)
        general = [e and (e.text, e.enabled, e.checked) for e in h.mode.context_menu_entries(INSIDE)]
        if h.doc.axes is not None:  # (with axes: and "Add label here..." above the label backgrounds)
            assert general[-2][0] == STR.LABEL_ADD and general[-1][0] == STR.LABELS_ALL_BACKGROUNDS, kw
            del general[-2]
        assert general == [e and (e.text, e.enabled, e.checked) for e in h.mode.graph_menu_entries()], kw
    assert texts(make_host(S.GRAPH, axes=None).mode.context_menu_entries(FAR))[0] == STR.AXES_DEFINE
    # on an axis point: only the commands for that point, none of the general ones
    h = make_host(electrical_limits=limits(power=1.0))
    h.mode._axis_tool.axis_point_near = lambda pos: AxisPoint.X
    name = AXIS_POINT_NAMES[AxisPoint.X]
    assert texts(h.mode.context_menu_entries(FAR)) == [f"Edit {name}", f"Select new {name}", "--", STR.VISIBILITY_MENU]
    h = make_host()
    h.mode._axis_tool.picking = True
    assert h.mode.context_menu_entries(FAR) == []
    # with grid voltage tangents the axis points can't be changed: the entries stay, and say why
    notices = []
    with patched(modes, show_notice=lambda **kw: notices.append(kw)):
        gridded = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
        gridded.tangents.points = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.25)]
        h = make_host(load_line=gridded)
        picked = []
        h.mode._axis_tool.axis_point_near = lambda pos: AxisPoint.X
        h.mode._axis_tool.edit_axis_point = lambda which: picked.append(("edit", which))
        h.mode._axis_tool.select_new_axis_point = lambda which: picked.append(("new", which))
        h.mode._grid_tool.nearest_point = lambda here: None
        entries = h.mode.context_menu_entries(FAR)
        assert texts(entries) == [f"Edit {name}", f"Select new {name}", "--", STR.VISIBILITY_MENU]
        entries[0][1]()
        entries[1][1]()
        assert picked == [] and len(notices) == 2
        assert notices[0]["title"] == STR.AXES_LOCKED_TITLE and notices[0]["message"] == STR.AXES_LOCKED_BY_TANGENTS
        h.mode._start_define_axes()
        assert picked == [] and h.mode._axis_tool.picking is False
        # on the load line: set the operating point there, delete the line
        line = LoadLine.constant_current(current_mA=50.0)
        h = make_host(S.GRAPH, load_line=line)
        assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] + 3))) == ON_LINE_MENU
        assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] + 12))) == [*GENERAL[:-1], STR.LABEL_ADD, GENERAL[-1]]
        assert texts(h.mode.context_menu_entries((on_line[0], on_line[1] - 5))) == ON_LINE_MENU
        assert len(h.mode.context_menu_entries((cal.origin_x_px - 20, on_line[1]))) > 1  # beyond the end of the drawn line
        entries = h.mode.context_menu_entries((on_line[0], on_line[1] + 3))
        entries[-3][1]()  # (Remove, then a separator and Visibility)
        assert h.doc.load_line is None and h.committed == [LINE_REMOVED_DC]
        no_line = texts(make_host(S.GRAPH).mode.context_menu_entries((on_line[0], on_line[1])))
        assert no_line == [*GENERAL[:-1], STR.LABEL_ADD, GENERAL[-1]]  # no line

        # the load line is brighter while the pointer is on it (the same distance as for its right-click menu)
        h = make_host(S.GRAPH, load_line=line)
        assert h.mode.load_line_highlighted() is False
        h.mode.hover(ImagePoint(on_line[0], on_line[1] + 3))
        assert h.mode.load_line_highlighted() is True and h.redraws == [True]
        h.mode.hover(ImagePoint(on_line[0] + 10, on_line[1] + 4))  # still on it: no more redraws
        assert h.redraws == [True]
        h.mode.hover(ImagePoint(on_line[0], on_line[1] + 30))
        assert h.mode.load_line_highlighted() is False and h.redraws == [True, False]
        h.mode.hover(ImagePoint(on_line[0], on_line[1] - 2))
        h.mode.pointer_exited_viewport()  # leaving the view (not for a menu) puts it back
        assert h.mode.load_line_highlighted() is False and h.redraws[-2:] == [True, False]
        h.mode.hover(ImagePoint(on_line[0], on_line[1] + 3))
        h.mode._clear_load_line()  # (the highlight goes with the line)
        assert h.mode.load_line_highlighted() is False
        h = make_host(S.GRAPH)
        h.mode.hover(ImagePoint(on_line[0], on_line[1]))  # no load line: nothing to highlight
        assert h.redraws == [] and make_host(S.GRAPH).mode.load_line_highlighted() is False
        print("context menu: ok")
        h = labeled(electrical_limits=limits(voltage=200.0), axes_visible=False)
        on_both = (volts_line[0], cal.origin_y_px + 2)  # on the X axis line, where the limit line ends
        assert texts(h.mode.context_menu_entries(on_both)) == AXES_MENU
        assert texts(h.mode.context_menu_entries((cal.origin_x_px + 20, cal.origin_y_px + 30))) == AXES_MENU  # below the plot
        assert texts(h.mode.context_menu_entries((cal.origin_x_px - 8, 30.0))) == AXES_MENU  # left of it
        assert texts(h.mode.context_menu_entries((300.0, 300.0))) == AXES_MENU  # far outside
        h = labeled(load_line=LoadLine.constant_current(current_mA=1.0))  # the load line (at the bottom edge) wins on the axis
        assert texts(h.mode.context_menu_entries((cal.origin_x_px + 20, cal.to_image(DataPoint(x=0, y=1.0))[1]))) == ON_LINE_MENU

        print("label menus: ok")


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Labels: data, backgrounds, border, menus
####################################################################################################
def test_label_and_limit_menus():
    # ---------------------------------------------------------------- label menus, limit menus, graph data

    # a label: choose its background (the checked one is the current background); "Visibility..." for its group
    h = labeled(electrical_limits=limits(power=2.0))
    h.label_under = label_of(h.doc.electrical_limits["power"].label_settings, Section.LIMITS)
    entries = h.mode.context_menu_entries(FAR)  # the label wins over everything else under the pointer
    assert texts(entries) == [STR.LABEL_BACKGROUND, STR.LABEL_BORDER, "--", STR.VISIBILITY_MENU]
    background = entries[0]
    assert background.slot is None and [(e.text, e.checked) for e in background.items] == [
        (STR.BACKGROUND_OPAQUE, False), (STR.BACKGROUND_TRANSLUCENT, False), (STR.BACKGROUND_TRANSPARENT, True)]
    background.items[0].slot()
    assert POWER.defined(h.doc).label_settings.background is Background.OPAQUE
    assert h.committed == [None], h.committed
    background.items[0].slot()  # already: nothing changes
    assert len(h.committed) == 1
    assert [(e.text, e.checked) for e in h.mode.context_menu_entries(FAR)[0].items][0] == (STR.BACKGROUND_OPAQUE, True)
    shown = []
    h.mode._visibility.start = lambda section=None, near=None: shown.append((section, near))
    entries[-1].slot()  # a limit label: the limits' popup, near the click
    assert shown == [(Section.LIMITS, FAR)], shown
    h.label_under = label_of(h.doc.axes.x_title_settings, Section.AXES)  # an axis title: the background, the border, and the axes' popup
    assert texts(h.mode.context_menu_entries(FAR)) == [STR.LABEL_BACKGROUND, STR.LABEL_BORDER, "--", STR.VISIBILITY_MENU]
    h.mode.context_menu_entries(FAR)[0].items[1].slot()
    assert h.doc.axes.x_title_settings.background is Background.TRANSLUCENT
    assert h.committed[-1] is None
    h.mode.context_menu_entries(FAR)[-1].slot()
    assert shown[-1] == (Section.AXES, FAR), shown
    h = labeled()  # a label wins over an axis point too
    h.label_under = label_of(h.doc.axes.x_title_settings, Section.AXES)
    h.mode._axis_tool.axis_point_near = lambda pos: AxisPoint.X
    assert texts(h.mode.context_menu_entries(FAR)) == [STR.LABEL_BACKGROUND, STR.LABEL_BORDER, "--", STR.VISIBILITY_MENU]
    h = labeled(S.GRAPH)
    h.label_under = label_of(h.doc.axes.x_title_settings, Section.AXES)
    h.mode._axis_tool.picking = True
    assert h.mode.context_menu_entries(FAR) == []  # not while picking
    assert not h.mode.can_edit_labels()  # nor can a label be dragged then
    h.mode._axis_tool.picking = False
    assert h.mode.can_edit_labels()
    assert not make_host(S.EMPTY).mode.can_edit_labels()


def test_label_border_menu():
    # Border: a checkable item, off to begin with; each change is one edit
    h = labeled(electrical_limits=limits(power=2.0))
    h.label_under = label_of(h.doc.electrical_limits["power"].label_settings, Section.LIMITS)
    border = h.mode.context_menu_entries(FAR)[1]  # Border: a checkable item, off to begin with
    assert (border.text, border.checked, border.items) == (STR.LABEL_BORDER, False, ())
    border.slot()
    assert POWER.defined(h.doc).label_settings.border is True and h.committed == [None]
    assert h.mode.context_menu_entries(FAR)[1].checked is True
    h.mode.context_menu_entries(FAR)[1].slot()
    assert POWER.defined(h.doc).label_settings.border is False
    assert len(h.committed) == 2


def test_load_line_label_menu():
    # the load line's label: its menu has "Visibility..." for the DC load line
    line = LoadLine.constant_current(current_mA=50.0)
    h = labeled(load_line=line)
    shown = []
    h.mode._visibility.start = lambda section=None, near=None: shown.append((section, near))
    h.label_under = label_of(line.label_settings, Section.DC)
    entries = h.mode.context_menu_entries(FAR)
    assert texts(entries) == [STR.LABEL_BACKGROUND, STR.LABEL_BORDER, "--", STR.VISIBILITY_MENU]
    entries[-1].slot()
    assert shown == [(Section.DC, FAR)], shown
    entries[0].items[2].slot()  # (transparent already: nothing)
    assert h.committed == []


####################################################################################################
##  ELECTRICAL LIMITS  >  Commands and popup
####################################################################################################
def test_limit_right_click_menus():
    on_line = cal.to_image(DataPoint(x=200, y=50))
    volts_line = cal.to_image(DataPoint(x=200, y=0))  # the max voltage line is vertical here
    name = AXIS_POINT_NAMES[AxisPoint.X]

    # limit curves and lines: the pointer on one gets its menu, after the labels, axis points, load line and axes
    h = labeled(electrical_limits=limits(voltage=200.0, current=50.0))
    shown = []
    h.mode._visibility.start = lambda section=None, near=None: shown.append((section, near))
    on_voltage = (volts_line[0] + 2, 20.0)  # near the voltage line, away from the current line
    entries = h.mode.context_menu_entries(on_voltage)
    assert texts(entries) == [limit_text("remove", "voltage"), "--", STR.VISIBILITY_MENU]
    entries[-1].slot()
    assert shown == [(Section.LIMITS, on_voltage)], shown
    far_menu = h.mode.context_menu_entries((volts_line[0] + 12, 20.0))  # too far from the line: the general menu
    assert [e.text if e else None for e in far_menu][:2] == [STR.VISIBILITY_MENU, STR.LIMITS_EDIT]
    on_current = (30.0, cal.to_image(DataPoint(x=0, y=50))[1] - 2)
    assert texts(h.mode.context_menu_entries(on_current)) == [limit_text("remove", "current"), "--", STR.VISIBILITY_MENU]
    h.mode.context_menu_entries(on_voltage)[0].slot()
    assert VOLTAGE.value(h.doc) is None and h.committed[-1] == "Max plate voltage line removed."
    VOLTAGE.define(h.doc, 200.0)
    # a hidden line isn't there to click
    h.doc.electrical_limits["voltage"] = replace(h.doc.electrical_limits["voltage"], visibility=LabeledElementVisibility.HIDDEN)
    assert texts(h.mode.context_menu_entries(on_voltage))[0] == STR.VISIBILITY_MENU
    # the load line wins over a limit line under the same pointer
    h = labeled(load_line=LoadLine.constant_current(current_mA=50.0), electrical_limits=limits(voltage=200.0))
    assert texts(h.mode.context_menu_entries((volts_line[0], on_line[1] + 1))) == ON_LINE_MENU
    h = labeled(S.GRAPH, electrical_limits=limits(voltage=200.0))
    assert texts(h.mode.context_menu_entries(on_voltage))[0] == limit_text("remove", "voltage")
    h.mode._axis_tool.axis_point_near = lambda pos: AxisPoint.X  # an axis point wins over a limit line
    assert texts(h.mode.context_menu_entries(on_voltage)) == [
        f"Edit {name}", f"Select new {name}", "--", STR.VISIBILITY_MENU]
    power_curve = cal.to_image(DataPoint(x=200, y=1000.0 * 5.0 / 200))  # the max power curve passes here
    h = labeled(electrical_limits=limits(power=5.0))
    assert texts(h.mode.context_menu_entries((power_curve[0], power_curve[1] + 2)))[0] == limit_text("remove", "power")

    h, shown, asked = edit([12.5, None, None])
    assert POWER.value(h.doc) == 12.5 and h.doc.electrical_limits["power"].visibility.element_shown() and VOLTAGE.value(h.doc) is None
    assert h.committed == [STR.LIMIT_MSG_SET.format(description="Max plate dissipation curve", value=STR.watts(12.5))]
    assert shown[0]["title"] == STR.LIMITS_TITLE
    assert shown[0]["note"] == STR.LIMITS_NOTE.format(default=STR.volts(DEFAULT_GRID_CURRENT_V))
    assert shown[0]["fields"] == [*[(limit.field_label, "") for limit in ELECTRICAL_LIMITS], GRID_FIELD] and asked == []
    assert shown[0]["below_zero"] == [False, False, False, True], "only the grid current is a voltage below zero"
    h, shown, asked = edit([None, 250.0, 60.0])
    assert (VOLTAGE.value(h.doc), CURRENT.value(h.doc)) == (250.0, 60.0)
    assert h.committed == [" ".join([
        STR.LIMIT_MSG_SET.format(description="Max plate voltage line", value=STR.volts(250)),
        STR.LIMIT_MSG_SET.format(description="Max plate current line", value=STR.milliamps(60))])], h.committed
    # the boxes start with what is defined; an unchanged value is left as it is (a hidden limit stays hidden); a changed
    # one is shown again; a cleared box removes the limit; one message tells all
    h, shown, asked = edit(
        [2.0, 250.0, None], electrical_limits=limits(power=2.0, voltage=100.0, current=10.0, hidden=("power", "voltage")))
    assert shown[0]["fields"] == [
        (POWER.field_label, "2"), (VOLTAGE.field_label, "100"), (CURRENT.field_label, "10"), GRID_FIELD]
    assert POWER.value(h.doc) == 2.0 and not h.doc.electrical_limits["power"].visibility.element_shown(), "unchanged: untouched"
    assert VOLTAGE.value(h.doc) == 250.0 and h.doc.electrical_limits["voltage"].visibility.element_shown() and CURRENT.value(h.doc) is None
    assert h.committed == [" ".join([
        STR.LIMIT_MSG_SET.format(description="Max plate voltage line", value=STR.volts(250)),
        STR.LIMIT_MSG_REMOVED.format(description="Max plate current line")])], h.committed
    h, shown, asked = edit([2.0, 100.0, None], electrical_limits=limits(power=2.0, voltage=100.0))  # nothing changed: no edit
    assert h.committed == [] and asked == []
    h, shown, asked = edit(None)  # cancelled
    assert POWER.value(h.doc) is None and h.committed == []
    h, shown, asked = edit([1.0, None, None], axes=None)  # no axes: no popup
    assert shown == [] and POWER.value(h.doc) is None
    h, shown, asked = edit([1.0, None, None], mode_id=S.EMPTY)
    assert shown == [] and POWER.value(h.doc) is None and h.committed == []
    # a new or changed limit that would be completely off the graph: the user is asked (Set anyway / Back)
    off = [None, 401.0, 500.0]  # the graph covers 0 to 400 V and 0 to 100 mA
    h, shown, asked = edit(off, anyway=True)
    assert len(asked) == 1 and (VOLTAGE.value(h.doc), CURRENT.value(h.doc)) == (401.0, 500.0), "set anyway"
    assert asked[0]["title"] == STR.LIMIT_OFF_GRAPH_TITLE and asked[0]["anyway"] == STR.LIMIT_OFF_GRAPH_ANYWAY
    assert asked[0]["keep"] == STR.LIMIT_OFF_GRAPH_BACK
    assert asked[0]["message"] == STR.LIMIT_OFF_GRAPH_MESSAGE.format(items="\n".join([
        STR.LIMIT_OFF_GRAPH_ITEM.format(
            description="Max plate voltage line",
            problem=STR.LIMIT_OFF_GRAPH.format(low=STR.volts(0), high=STR.volts(400))),
        STR.LIMIT_OFF_GRAPH_ITEM.format(
            description="Max plate current line",
            problem=STR.LIMIT_OFF_GRAPH.format(low=STR.milliamps(0), high=STR.milliamps(100)))])), asked[0]["message"]
    h, shown, asked = edit([off, [None, 300.0, 60.0]], anyway=False)  # Back: the popup again, with what was entered
    assert len(shown) == 2 and shown[1]["fields"] == [
            (POWER.field_label, ""), (VOLTAGE.field_label, "401"), (CURRENT.field_label, "500"), GRID_FIELD]
    assert (VOLTAGE.value(h.doc), CURRENT.value(h.doc)) == (300.0, 60.0) and len(asked) == 1, "then fine"
    h, shown, asked = edit([off, None], anyway=False)  # Back, then cancelled: nothing is set
    assert VOLTAGE.value(h.doc) is None and CURRENT.value(h.doc) is None and h.committed == []
    h, shown, asked = edit([None, 401.0, None], electrical_limits=limits(voltage=401.0))  # an unchanged off-graph value: no question
    assert asked == [] and h.committed == []
    h, shown, asked = edit([None, 100.0, 500.0], electrical_limits=limits(voltage=401.0, current=500.0))  # only the changed one
    assert asked == [] and VOLTAGE.value(h.doc) == 100.0 and h.committed == [
        STR.LIMIT_MSG_SET.format(description="Max plate voltage line", value=STR.volts(100))]


def test_grid_current_onset():
    # the grid current onset (the fourth box): set, shown back, unchanged, cleared back to the default
    h, shown, asked = edit([None, None, None], grid_current=-0.5)
    assert h.doc.grid_current_V == -0.5 and h.doc.grid_current_onset_V() == -0.5
    assert h.committed == [STR.GRID_CURRENT_MSG_SET.format(value=STR.volts(-0.5))], h.committed
    h3 = make_host(S.GRAPH)
    h3.doc.grid_current_V = -0.5
    seen = []
    with patched(modes, ask_optional_numbers=lambda **k: seen.append(k) or [None, None, None, -0.5]):
        h3.mode._edit_limits()
        assert seen[0]["fields"][-1].text == "-0.5", "the box starts with the entered value"
        assert h3.committed == [], "unchanged: nothing is done"
        modes.ask_optional_numbers = lambda **k: [None, None, None, None]
        h3.mode._edit_limits()
        assert h3.doc.grid_current_V is None and h3.doc.grid_current_onset_V() == DEFAULT_GRID_CURRENT_V
        assert h3.committed == [STR.GRID_CURRENT_MSG_DEFAULT.format(value=STR.volts(DEFAULT_GRID_CURRENT_V))], h3.committed
        h4, shown, asked = edit([None, 150.0, None], grid_current=-2.0)  # together with a limit: one message
        assert h4.committed == [" ".join([
            STR.GRID_CURRENT_MSG_SET.format(value=STR.volts(-2.0)),
            STR.LIMIT_MSG_SET.format(description="Max plate voltage line", value=STR.volts(150))])], h4.committed

        h = make_host(S.GRAPH, electrical_limits=limits(power=2.0, voltage=100.0))
        h.doc.electrical_limits["voltage"] = replace(h.doc.electrical_limits["voltage"], visibility=LabeledElementVisibility.HIDDEN)
        h.mode._remove_limit(VOLTAGE)
        assert VOLTAGE.value(h.doc) is None and h.committed[-1] == "Max plate voltage line removed."
        h.mode._remove_limit(CURRENT)  # not defined: nothing
        assert len(h.committed) == 1
        h = make_host(S.GRAPH)  # (axes that are already defined are not defined again)
        h.calls.clear()
        h.mode._start_define_axes()
        assert h.committed == [] and h.calls == []
        for limit in ELECTRICAL_LIMITS:  # the Empty mode ignores every command
            e = make_host(S.EMPTY).mode
            e._remove_limit(limit)
        print("commands: ok")


####################################################################################################
##  GRID TANGENTS  >  DC tangents locked by the AC load line
####################################################################################################
def test_dc_tangents_locked_by_the_ac_load_line():
    here = ViewportPoint(30.0, 40.0)
    for rk, ac_load_line, locked in ((1.0, True, True), (0.0, True, False), (1.0, False, False)):
        h = locked_host(rk, ac_load_line)
        line = h.doc.load_line
        menu = by_text(h.mode.load_line_menu_entries())
        assert menu[STR.MENU_GRID_REMOVE_ALL.format(kind=STR.LINE_KIND_DC)].enabled is not locked, (rk, ac_load_line)
        on_line = by_text(h.mode._grid_entries(here=here, kind=LoadLineKind.DC))
        assert on_line[STR.MENU_GRID_ADD.format(kind=STR.LINE_KIND_DC)].enabled is not locked, (rk, ac_load_line)
        on_tick = by_text(h.mode._grid_tangent_entries(here=here, tick=TangentHit(LoadLineKind.DC, line.tangents.points[0])))
        for text in (STR.MENU_GRID_EDIT_VOLTAGE, STR.MENU_GRID_ADJUST, STR.MENU_GRID_REMOVE):
            assert on_tick[text].enabled is not locked, (rk, ac_load_line, text)
        if ac_load_line:  # the AC tangents stay free
            ac_tick = TangentHit(LoadLineKind.AC, line.ac_load_line.tangents.points[0])
            assert all(e.enabled for e in h.mode._grid_tangent_entries(here=here, tick=ac_tick) if e is not None)

    h = locked_host(1.0)  # the commands themselves change nothing either
    line = h.doc.load_line
    kept = list(line.tangents.points)
    grid = h.mode._grid_tool
    h.mode._remove_grid_tangents()
    grid.remove_point(tangent=kept[0])
    grid.edit_voltage(tangent=kept[0])
    grid.start_adjust(tangent=kept[0])
    grid.start_add(here=here)
    line.tangents.points = []
    grid.start_marking()
    assert not grid.active and line.tangents.points == [] and h.committed == []
    assert not by_text(h.mode.load_line_menu_entries())[STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_DC)].enabled
    line.tangents.points = list(kept)
    h.mode._remove_ac_grid_tangents()
    assert line.ac_load_line.tangents.points == [] and line.tangents.points == kept
    print("DC tangents locked by the AC load line: ok")


test_what_each_mode_allows()
test_tools_the_graph_mode_owns()
test_esc_leaving_and_the_pointer()
test_menu_bar()
test_change_all_labels_background_menu()
test_title_of_a_changed_image()
test_right_click_menu_entries()
test_label_and_limit_menus()
test_label_border_menu()
test_load_line_label_menu()
test_limit_right_click_menus()
test_grid_current_onset()
test_dc_tangents_locked_by_the_ac_load_line()
print("ALL OK")
