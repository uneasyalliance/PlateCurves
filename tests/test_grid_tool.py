#
#  test_grid_tool.py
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

"""Tests of marking, moving, adding and removing grid tangents (pcg/ui/tools/grid_tool.py) through the Load Line
mode, with a fake host, view, popup and panel. The viewport is the image, unzoomed (1 pixel = 1 image pixel)."""
import math
import types
from dataclasses import replace

from qt_stubs import PF, FakeImage  # noqa: F401  (installs the fake PySide6)

from helpers import patched, Checks, grid_popups, DC_GRID_ADD, DC_GRID_MARK, menu_item, offered

from pcg.ui.graph_labels import GraphLabels
from pcg.core.aliases import DataPoint, GlobalPoint, ImagePoint, ViewportPoint, ViewportSize, ViewportVector
from pcg import strings as STR
from pcg.calc.grid_geometry import tangent_direction, tangent_length
import pcg.calc.gauge_geometry as gg
from pcg.calc.gauge_geometry import StepKind
import pcg.ui.tools.grid_tool as gt
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.core.mode_id import ModeId
from pcg.core.display import LabeledElementVisibility
from pcg.core.line_with_tangents import LoadLineKind
from pcg.core.line_with_tangents import DcLineWithTangents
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


def volts_for(pixels):
    """The plate voltage difference that is this many screen pixels along the load line."""
    return pixels / math.hypot(*(a - b for a, b in zip(at(300.0), at(100.0)))) * 200.0


TOO_NEAR = volts_for(gt.GRID_MIN_SPACING / 2)  # (nearer than the least spacing)


def make(points=(), labels_shown=True, operating=None):
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    line.tangents.marked = [GridTangent(grid_V=g, plate_V=v, slope_mA_per_V=0.25) for g, v in points]
    line.tangents.labels_visible = labels_shown
    line.operating_point_plate_V = operating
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


def marked_three(popups):
    """A marking session on a line that had one tangent, with three new ones clicked."""
    h = make(points=[(0.0, 80.0)], labels_shown=True)
    h.mode._mark_grid_tangents()
    popups.answers[:] = [(-1.0, False), (-2.0, False), (-3.5, False)]
    for volts in (150.0, 200.0, 250.0):
        click(h, volts)
    return h, h.mode._grid_tool


def base_points_center(h, index):
    return h.doc.load_line.tangents.marked[index].plate_V


def grid(h):
    return [(p.grid_V, round(p.plate_V, 3)) for p in h.doc.load_line.tangents.marked]


def centers(h):
    """The places the view was asked to slide to, each with the zoom when one was asked for."""
    return [e for e in h.log if isinstance(e, tuple) and e[0] == "center"]


def start():
    h = make(points=[])
    h.mode._mark_grid_tangents()
    return h, h.mode._grid_tool


def hover(h, volts):
    slide_to(h, volts)


def slid(h):
    """True if the view was slid (centered on a new place) since the log was cleared."""
    return any(e[0] == "center" for e in h.log if isinstance(e, tuple))


# the window's one panel is bound to the tool that starts a session (a later tool binds it again)
class BindablePanel:
    def bind(self, on_cancel, on_done, on_accept, on_step):
        self.bound = (on_cancel, on_done, on_accept, on_step)


####################################################################################################
##  GRID TANGENTS  >  Marking: start and clicks
####################################################################################################
def test_starting_and_clicking():
    with grid_popups() as popups:
        # ---- marking: start
        h = make(points=[(0.0, 80.0)], labels_shown=True)
        tool = h.mode._grid_tool
        check(offered(h.mode, STR.MENU_GRID_REMOVE_ALL.format(kind=STR.LINE_KIND_DC)) and not h.mode.menu_state().busy,
              "idle menu state")
        h.mode._mark_grid_tangents()
        check(kind_of(tool) is gt.MarkingSession and tool.active, "marking")
        check(h.doc.load_line.tangents.marked == [], "the session starts empty")
        check(("picking", True, True) in h.log and h.panels[0].shown and h.panels[0].count == 0, "cross-hair and panel")
        check(h.panels[0].setup is gt.MarkingSession.panel_setup and not h.status, "the instructions are the panel, not the status line")
        check(not any(e[0] == "zoom" for e in h.log if isinstance(e, tuple)), "the view is not zoomed")
        state = h.mode.menu_state()
        check(state.busy and menu_item(h.mode, STR.MENU_GRID_CANCEL) and not offered(h.mode, DC_GRID_MARK) and not state.close, "busy menu state")
        check(h.mode.grid_labels_forced(), "labels forced")
        check(not h.mode.can_save_as() and not h.mode.can_edit_labels(), "no saving or label moving")
        check(h.mode.context_menu_entries(at(200.0)) == [], "no right-click menu")
        check(h.mode.hover(ImagePoint(*at(200.0))) is None, "no tooltips")
        h.mode._mark_grid_tangents()  # again: nothing
        check(len(h.panels) == 1 and h.mode._grid_tool.session.saved == ([GridTangent(0.0, 80.0, 0.25)], True), "saved the old points")

        # ---- marking: clicks
        popups.answers[:] = [(-1.0, False), (-2.0, False), (-3.5, False)]
        popups.asked.clear()
        click(h, 150.0)
        click(h, 200.0)
        check(grid(h) == [(-1.0, 150.0), (-2.0, 200.0)] and h.panels[0].count == 2, f"two points {grid(h)}")
        check(popups.asked[0][0] == "" and popups.asked[1][0] == "", "no suggestion for the first two")
        check(popups.asked[0][2] == STR.GRID_DONE_SELECTING == popups.asked[1][2], "the Done button, from the first point on")
        check(popups.asked[0][5] == STR.GRID_POPUP_TITLE, "the title")
        check(popups.asked[0][4] == 24 and popups.asked[0][3] == cal.to_image(DataPoint(x=150.0, y=75.0)), "popup near the point")
        check(not any(e[0] == "zoom" for e in h.log if isinstance(e, tuple)), "the view doesn't move after a point")
        click(h, 250.0)
        check(popups.asked[2][0] == "-3", f"the step is continued: {popups.asked[2][0]!r}")
        check(grid(h)[-1] == (-3.5, 250.0), "the entered value, not the suggestion")
        check(popups.probes[2][-1.5] == STR.GRID_RANGE_BELOW.format(above=STR.volts(-2.0)) and popups.probes[2][-5.0] is None,
                f"popup warnings {popups.probes[2]}")
        check(popups.probes[0][1.0] is None and popups.probes[1][-1.0] == STR.GRID_RANGE_BELOW.format(above=STR.volts(-1.0)),
                "first point free, then below the last")

        # refused clicks: left of the last point, too close to it; a cancelled popup
        n = len(popups.asked)
        popups.anyway_answers[:] = [False]
        click_raw(h, 280.0)
        check(popups.warnings[-1] == (STR.GRID_POPUP_TITLE, STR.GRID_WARN_NOT_TURNED, STR.GRID_ACCEPT_ANYWAY, STR.GRID_KEEP_ADJUSTING)
              and len(popups.asked) == n, "a carried angle is not enough: the warning, and Keep adjusting stores nothing")
        click(h, 120.0)
        check(popups.notices[-1] == (STR.GRID_POPUP_TITLE, STR.GRID_RIGHT_OF_LAST) and len(popups.asked) == n, "left of the last point")
        click(h, 250.0 + TOO_NEAR)
        check(popups.notices[-1] == (STR.GRID_POPUP_TITLE, STR.GRID_TOO_CLOSE) and len(popups.asked) == n, "too close")
        popups.answers[:] = [None]
        click(h, 300.0)
        check(len(popups.asked) == n + 1 and len(grid(h)) == 3, "a cancelled popup drops the click")
        click(h, -999.0)  # off the line? it snaps to the nearest end of the line: far left, left of the last point
        check(len(popups.asked) == n + 1, "nothing asked for a click left of the points")


####################################################################################################
##  GRID TANGENTS  >  Marking: Done, Enter, close, warnings
####################################################################################################
def test_done_by_the_popup_button():
    with grid_popups() as popups:
        # ---- Done by the popup button
        h, tool = marked_three(popups)
        popups.answers[:] = [(-5.0, True)]
        click(h, 280.0)
        check(grid(h)[-1] == (-5.0, 280.0) and tool.session is None and not tool.active, "done by the popup")
        check(h.committed[-1] == STR.GRID_MSG_MARKED.format(count=4), h.committed)
        check(h.doc.load_line.tangents.labels_visible is True, "the labels setting is left alone when marking ends")
        check(not h.panels[0].shown and h.log.count("fit") == 1, "panel gone, the view zooms back to the whole image")
        check(("picking", False, False) in h.log, "pointer back")
        check(h.doc.modified and not h.mode.menu_state().busy, "modified, menus back")


def test_done_needs_two_points():
    with grid_popups() as popups:
        # ---- Done needs 2 points, Cancel is for fewer
        h = make(points=[(0.0, 80.0)], labels_shown=True)
        tool = h.mode._grid_tool
        check(h.mode.handle_enter() is False and h.mode.handle_escape() is False, "nothing to end")
        h.mode._mark_grid_tangents()
        check(offered(h.mode, STR.MENU_GRID_CANCEL) and not offered(h.mode, STR.MENU_GRID_DONE), "no points: Cancel is enabled, Done is not")
        popups.asked.clear()
        popups.answers[:] = [(-1.0, False)]
        click(h, 150.0)
        check(popups.asked[-1][2] == STR.GRID_DONE_SELECTING, "the first point's popup has the Done button: one is enough")
        check(offered(h.mode, STR.MENU_GRID_CANCEL) and offered(h.mode, STR.MENU_GRID_DONE), "one point: Done and Cancel")
        h.mode._cancel_marking_grid()  # Cancel: the earlier points come back, nothing is committed
        check(grid(h) == [(0.0, 80.0)] and tool.session is None and h.status[-1] == STR.GRID_MSG_CANCELLED,
              "cancelled with one point")
        check(not h.committed and not h.doc.modified, "and the document is unchanged")
        for how in ("escape", "panel"):  # Esc and the button cancel too
            h.mode._mark_grid_tangents()
            popups.answers[:] = [(-1.0, False)]
            click(h, 150.0)
            if how == "escape":  # one point placed: Esc takes it back, then resets the gauge, then cancels
                check(h.mode.handle_escape() is True and grid(h) == [] and tool._touched(), "Esc: the point is taken back")
                check(h.mode.handle_escape() is True and kind_of(tool) is gt.MarkingSession and not tool._touched(),
                      "Esc: the gauge is reset")
                check(h.mode.handle_escape() is True, "Esc used")
            else:
                h.panels[0].on_cancel()
            check(grid(h) == [(0.0, 80.0)] and tool.session is None, f"{how}: cancelled")


def test_enter_accepts_the_gauge():
    with grid_popups() as popups:
        # plain Enter accepts the gauge as it is (refused until turned), the panel's Accept button does the same
        h = make(points=[])
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        slide_to(h, 150.0)
        popups.anyway_answers[:] = [False]
        check(h.mode.handle_enter() is True and popups.warnings[-1][1] == STR.GRID_WARN_NOT_TURNED and grid(h) == [],
              "Enter: not turned, so the warning, and Keep adjusting stores nothing")
        tool._rotate(5.0)
        popups.answers[:] = [(-1.0, False), (-2.0, False)]
        check(h.mode.handle_enter() is True and grid(h) == [(-1.0, 150.0)] and kind_of(tool) is gt.MarkingSession, "Enter")
        slide_to(h, 200.0)
        tool._rotate(5.0)
        popups.asked.clear()
        h.panels[0].on_accept()
        check(grid(h) == [(-1.0, 150.0), (-2.0, 200.0)] and kind_of(tool) is gt.MarkingSession, "the Accept button")
        check(popups.asked[-1][2] == STR.GRID_DONE_SELECTING, "the second point's popup has the Done button")
        check(offered(h.mode, STR.MENU_GRID_DONE) and offered(h.mode, STR.MENU_GRID_CANCEL), "two points: Done and Cancel are both enabled")
        n = len(popups.warnings)
        popups.anyway_answers[:] = [False]
        h.mode._cancel_marking_grid()
        check(popups.warnings[n] == (STR.GRID_POPUP_TITLE, STR.GRID_CANCEL_DISCARD_MESSAGE, STR.GRID_CANCEL_DISCARD,
                              STR.GRID_KEEP_MARKING) and kind_of(tool) is gt.MarkingSession and len(grid(h)) == 2,
              "Cancel with points of its own asks, and Keep marking goes on")
        h.panels[0].on_done()
        check(tool.session is None and h.committed[-1] == STR.GRID_MSG_MARKED.format(count=2), "the Done button")
        check(h.log.count("fit") == 1, "Done zooms back to the whole image")


def test_operating_point_outside_the_tangents():
    with grid_popups() as popups:
        # an operating point that is not between two of the points: Done asks (Continue adding is the default)
        h = make(points=[], operating=290.0)
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False), (-2.0, False)]
        click(h, 150.0)
        click(h, 200.0)
        n = len(popups.warnings)
        popups.anyway_answers[:] = [False]
        h.panels[0].on_done()
        check(popups.warnings[n] == (STR.GRID_POPUP_TITLE, STR.GRID_OPERATING_BETWEEN, STR.BTN_DONE, STR.GRID_CONTINUE_ADDING),
              "the question")
        check(kind_of(tool) is gt.MarkingSession and not h.committed, "Continue adding: marking goes on")
        popups.anyway_answers[:] = [True]
        h.panels[0].on_done()
        check(tool.session is None and h.committed[-1] == STR.GRID_MSG_MARKED.format(count=2), "Done anyway")
        h = make(points=[], operating=175.0)  # between the two: no question
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False), (-2.0, False)]
        click(h, 150.0)
        click(h, 200.0)
        n = len(popups.warnings)
        h.panels[0].on_done()
        check(len(popups.warnings) == n and h.mode._grid_tool.session is None, "between: no question")


def test_leaving_drops_the_session():
    with grid_popups() as popups:
        # the session is dropped quietly when the mode is exited or the window closes
        h = make(points=[(0.0, 80.0)])
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False)]
        click(h, 150.0)
        h.mode.reset()
        check(grid(h) == [(0.0, 80.0)] and h.mode._grid_tool.session is None and not h.panels[0].shown, "reset")
        check(h.mode._grid_tool.hidden_kind() is None, "RI#11: after a reset no line is hidden any more")
        # each session is new: nothing of the one before is left (the gauge turned and moved there, here not)
        h.mode._mark_grid_tangents()
        first = h.mode._grid_tool.session
        h.mode.gauge_wheel(3.0)
        check(first is not None and first.adjusted, "the first session's gauge is turned")
        h.mode.reset()
        h.mode._mark_grid_tangents()
        second = h.mode._grid_tool.session
        check(second is not None and second is not first and not second.adjusted and second.theta is None,
              "a new session starts unturned")
        h.mode.reset()


####################################################################################################
##  GRID TANGENTS  >  Editing: remove and move
####################################################################################################
def test_moving_a_point():
    with grid_popups() as popups:
        missing = GridTangent(grid_V=-9.0, plate_V=1.0, slope_mA_per_V=0.1)  # (in no line)
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # ---- moving a point
        h = make(points=base)
        tool = h.mode._grid_tool
        tick = h.mode.context_menu_entries(at(150.0))
        tick_texts = [e.text for e in tick]
        check(tick_texts == [STR.MENU_GRID_EDIT_VOLTAGE, STR.MENU_GRID_ADJUST, STR.MENU_GRID_REMOVE], f"tick menu {tick_texts}")
        tick[1].slot()
        check(kind_of(tool) is gt.AdjustingSession and h.mode.menu_state().busy, "moving")
        check(h.panels[0].shown and h.panels[0].setup is gt.AdjustingSession.panel_setup, "the panel is shown for an adjustment")
        check(menu_item(h.mode, STR.MENU_GRID_CANCEL) is None, "no Done / Cancel items when moving")
        check(centers(h) == [("center", *map(lambda v: round(v, 1), at(150.0)), gt.AUTO_ZOOM)], f"zooms in on the tick {centers(h)}")
        click(h, 220.0)
        check(popups.notices[-1][1] == STR.GRID_BETWEEN_NEIGHBOURS and kind_of(tool) is gt.AdjustingSession, "beyond the next point")
        click(h, 90.0)  # (the line leaves the plot at 100 V, so this snaps onto the previous point)
        check(popups.notices[-1][1] in (STR.GRID_BETWEEN_NEIGHBOURS, STR.GRID_SAME_PLACE), "beyond the previous point")
        click(h, 200.0)
        check(popups.notices[-1][1] == STR.GRID_SAME_PLACE, "on the next point")
        click(h, 200.0 - TOO_NEAR)
        check(popups.notices[-1][1] == STR.GRID_TOO_CLOSE, "too close to the next point")
        click(h, 100.0 + TOO_NEAR)
        check(popups.notices[-1][1] == STR.GRID_TOO_CLOSE, "too close to the previous point")
        click(h, 170.0)
        check(not h.panels[0].shown, "the panel goes when the move is done")
        check(grid(h) == [(0.0, 100.0), (-2.0, 170.0), (-4.0, 200.0)], f"moved {grid(h)}")
        check(h.committed == [STR.GRID_MSG_ADJUSTED] and tool.session is None, "move finished")
        check(h.log.count("fit") == 1, "zooms back to fit")
        check(0.0 < abs(h.doc.load_line.tangents.marked[1].slope_mA_per_V - 0.25) < 0.01, "the slope is the turned one")
        check(h.mode.handle_escape() is False, "nothing left to cancel")

        h = make(points=base)
        h.mode._grid_tool.start_adjust(tan(h.mode._grid_tool, 0))
        check(h.mode.handle_escape() is True and grid(h) == [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)], "Esc while moving")
        check(not h.committed and h.mode._grid_tool.session is None, "nothing changed")
        check(h.status[-1] == STR.GRID_MSG_CANCELLED, "cancelled")
        h.mode._grid_tool.start_adjust(missing)
        check(h.mode._grid_tool.session is None, "no such point")
        h.mode._grid_tool.start_adjust(tan(h.mode._grid_tool, 0))
        h.mode._grid_tool.start_marking()  # not while moving
        check(kind_of(h.mode._grid_tool) is gt.AdjustingSession, "one session at a time")
        h.mode._grid_tool.remove_tangent(tan(h.mode._grid_tool, 1))  # RI#11: not during a session either
        check(len(grid(h)) == 3, "no removing while moving a point")
        h.mode._grid_tool.reset()


def test_removing_points():
    with grid_popups():
        missing = GridTangent(grid_V=-9.0, plate_V=1.0, slope_mA_per_V=0.1)  # (in no line)
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # ---- removing points
        h = make(points=base, labels_shown=True)
        h.mode.context_menu_entries(at(150.0))[2].slot()
        check(grid(h) == [(0.0, 100.0), (-4.0, 200.0)] and h.committed[-1] == STR.GRID_MSG_REMOVED_ONE, "removed one")
        h.mode._grid_tool.remove_tangent(missing)
        check(len(h.committed) == 1, "no such point")
        h.mode._grid_tool.remove_tangent(replace(tan(h.mode._grid_tool, 0)))
        check(len(grid(h)) == 2, "a tangent equal to one of the line but not that one is not found: nothing removed")
        stale = tan(h.mode._grid_tool, 0)
        h.mode._grid_tool.remove_tangent(tan(h.mode._grid_tool, 0))
        check(h.doc.load_line.tangents.labels_visible is True, "labels flag stays while points remain")
        committed = len(h.committed)
        h.mode._grid_tool.remove_tangent(stale)
        h.mode._grid_tool.edit_voltage(stale)
        h.mode._grid_tool.start_adjust(stale)
        check(len(grid(h)) == 1 and len(h.committed) == committed and h.mode._grid_tool.session is None,
              "a hit that is out of date finds nothing: no command acts on it")
        h.mode._grid_tool.remove_tangent(tan(h.mode._grid_tool, 0))
        check(grid(h) == [] and h.doc.load_line.tangents.labels_visible is True, "none left: back to the default (shown)")


def test_accepting_a_move_is_checked():
    with grid_popups():
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # the panel goes with the points: Accept in a move or an add is off the same way
        h = make(points=base)
        tool = h.mode._grid_tool
        tool.start_adjust(tan(tool, 1))
        check(tool.session._adjust_warning() == STR.GRID_WARN_NOT_TURNED, "a move asks for a turn only, not for a move")
        slide_to(h, 100.0)
        check(tool.position_problem() == STR.GRID_SAME_PLACE, "same place")
        slide_to(h, 220.0)
        check(tool.position_problem() == STR.GRID_BETWEEN_NEIGHBOURS, "beyond the neighbour")
        tool.cancel()


####################################################################################################
##  GRID TANGENTS  >  Gauge: pointer and view
####################################################################################################
def test_view_centers_on_the_first_guess():
    with grid_popups() as popups:
        # ---- a new tangent: the view slides to put the first guess in the middle (at its zoom)
        h = make()
        h.mode._mark_grid_tangents()
        tool = h.mode._grid_tool
        placed = centers(h)
        first = at(tool.session.center)
        check(placed == [("center", round(first[0], 1), round(first[1], 1))], f"centered on the first guess {placed}")
        popups.answers[:] = [(0.0, False)]
        click(h, 100.0)  # the first tangent is accepted: the next guess comes into the middle
        placed = centers(h)
        second = at(tool.session.center)
        check(len(placed) == 2 and placed[-1] == ("center", round(second[0], 1), round(second[1], 1)), placed)
        tool.cancel()
        h = make(points=[(0.0, 100.0)])
        h.mode.context_menu_entries(at(100.0))[1].slot()  # adjusting one: the view zooms in on it
        check([c[3:] for c in centers(h)] == [(gt.AUTO_ZOOM,)], f"zooms in to adjust {centers(h)}")
        tool.cancel()


def test_wheel_turns_the_gauge():
    with grid_popups():
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # ---- the wheel: Shift makes it ten times as fast
        h = make(points=base)
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        slide_to(h, 150.0)
        before = tool.gauge().theta
        check(h.mode.gauge_wheel(1.0, True) is True and abs(tool.gauge().theta - (before - 10 * gt.WHEEL_DEGREES)) < 1e-9,
              "Shift: ten notches")
        tool.cancel()


def test_tangent_gauge():
    with grid_popups() as popups:
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # ---- the tangent gauge: the center follows the pointer; nothing is drawn unless a crossing is being picked
        h = make(points=base)
        tool = h.mode._grid_tool
        check(h.mode.grid_gauge() is None, "no gauge when idle")
        h.mode.hover(ImagePoint(*at(120.0)))
        check(h.mode.grid_gauge() is None, "still none: nothing is being picked")
        check(h.mode.zoom_pivot() is None, "no pivot when idle: the menu zoom uses the pointer")
        tool.start_adjust(tan(tool, 1))
        check(h.mode.grid_gauge().center_plate_V == base_points_center(h, 1), "a move starts at the point")
        pivot = h.mode.zoom_pivot()
        check(pivot is not None and pivot == h.doc.axes.to_image(DataPoint(x=tool.session.center, y=h.doc.load_line.current_at(tool.session.center))), "menu zoom pivots on the pin")
        redraws = h.redraws
        h.mode.hover(ImagePoint(*at(170.0)))
        check(abs(h.mode.grid_gauge().center_plate_V - 150.0) < 0.01 and h.redraws == redraws, "no engage key: no effect")
        slide_to(h, 170.0)
        gauge = h.mode.grid_gauge()
        check(gauge is not None and abs(gauge.center_plate_V - 170.0) < 0.01, f"gauge {gauge}")
        check(abs(gauge.length - 112.0) < 1e-9, f"28% of the shorter side: {gauge.length}")
        check(abs(gauge.theta - gg.theta_of(cal, 0.25)) < 1e-9, "a move starts at the stored tangent")
        slide_to(h, 170.0)
        check(h.redraws == redraws + 1, "redrawn only when the gauge changes")
        h.mode.pointer_exited_viewport()
        check(h.mode.grid_gauge() is not None, "the gauge stays when the pointer leaves (the panel's buttons use it)")
        tool.cancel()
        check(h.mode.grid_gauge() is None, "the gauge goes with the session")

        h = make(points=[])
        entries = [e.text for e in h.mode.context_menu_entries(at(125.0)) if e]
        check(DC_GRID_MARK in entries and DC_GRID_ADD in entries, f"no points yet: {entries}")
        h.log.clear()
        [e for e in h.mode.context_menu_entries(at(125.0)) if e and e.text == DC_GRID_MARK][0].slot()
        check(kind_of(h.mode._grid_tool) is gt.MarkingSession, "the menu item starts marking")
        check(h.mode._grid_tool.session.center is not None and abs(h.mode._grid_tool.session.center - 125.0) < 0.5,
              f"at the right-click place {h.mode._grid_tool.session.center}")
        check(h.mode._grid_tool.session.moved and [c[3:] for c in centers(h)] == [(gt.AUTO_ZOOM,)],
              "counts as placed by the user, and the view zooms in on it")
        h.mode._grid_tool.cancel()
        h = make(points=[])
        [e for e in h.mode.context_menu_entries(at(125.0)) if e and e.text == DC_GRID_MARK][0].slot()
        h.mode._grid_tool.cancel()
        h.mode._mark_grid_tangents()  # (from the Load Line menu: the first guess, not the click place)
        check(h.mode._grid_tool.session.center != 125.0 and not h.mode._grid_tool.session.moved, "the menu bar starts at the first guess")
        h.mode._grid_tool.cancel()
        h = make(points=[])
        [e for e in h.mode.context_menu_entries(at(125.0)) if e and e.text == DC_GRID_ADD][0].slot()
        check(kind_of(h.mode._grid_tool) is gt.AddingSession, "one point can be added when there are none")
        h.mode._grid_tool.cancel()
        h = make(points=[])
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False)]
        click(h, 150.0)
        h.panels[0].on_done()
        check(grid(h) == [(-1.0, 150.0)] and h.mode._grid_tool.session is None
              and h.committed[-1] == STR.GRID_MSG_MARKED.format(count=1), "a session may end with one tangent")
        h.mode._grid_tool.start_marking()  # (replaces it; one tangent and an operating point not between: no question)
        h.doc.load_line.operating_point_plate_V = 100.0
        popups.answers[:] = [(-1.0, False)]
        click(h, 150.0)
        n = len(popups.warnings)
        h.panels[0].on_done()
        check(len(popups.warnings) == n and h.mode._grid_tool.session is None, "with one tangent, no question")


def test_mouse_pins_and_drags_the_gauge():
    with grid_popups() as popups:
        # the mouse: a press pins the gauge on the line (and a drag slides it), plain movement does nothing, the wheel turns it
        # about the pin, and a click does not accept
        h, tool = start()
        slide_to(h, 150.0)
        center, theta = tool.session.center, tool.gauge().theta
        check(abs(center - 150.0) < 1e-6 and not grid(h), "a press pins it, nothing is accepted")
        h.mode.hover(ImagePoint(*at(250.0)))
        check(tool.session.center == center and tool.gauge().theta == theta, "plain pointer movement does nothing")
        h.mode.on_drag(ImagePoint(*at(220.0)))
        check(abs(tool.session.center - 220.0) < 1e-6, "a drag slides the pin along the line")
        h.mode.on_drag(ImagePoint(at(250.0)[0], at(250.0)[1] - 40.0))
        check(100.0 <= tool.session.center <= 300.0 and tool.gauge().theta == theta, "off the line: the nearest point of it")
        check(h.mode.gauge_wheel(0.0) is True and tool.session.adjusted is False and tool.gauge().theta == theta, "no scroll: no turn")
        check(h.mode.gauge_wheel(2.0) is True and abs(tool.gauge().theta - (theta - 2 * gt.WHEEL_DEGREES)) < 1e-9, "the wheel")
        check(tool.session.adjusted and tool.session._adjust_warning() is None and tool.position_problem() is None,
              "moved and turned: no warning")
        check(tool.gauge().center_plate_V == tool.session.center, "turned about the pin")
        popups.answers[:] = [(-1.0, False)]
        h.mode.on_click(ImagePoint(5.0, 5.0))
        check(grid(h) == [], "a click only pins it")
        tool.session.center = 250.0
        h.mode.handle_enter()
        check(grid(h) == [(-1.0, 250.0)], "Enter accepts at the pin")
        h.mode.on_drag(ImagePoint(0.0, 0.0))
        check(len(grid(h)) == 1, "(nothing else happened)")


def test_first_guess_for_the_pin():
    with grid_popups() as popups:
        # the pin starts a rough guess to the right of the last point
        h, tool = start()
        low, high = 100.0, 300.0
        ppv = math.hypot(*(a - b for a, b in zip(cal.to_image(DataPoint(x=high, y=(300 - high) / 2)),
                                                 cal.to_image(DataPoint(x=low, y=(300 - low) / 2))))) / (high - low)
        least = gt.MIN_GAP_PIXELS / ppv
        popups.answers[:] = [(-1.0, False), (-2.0, False), (-3.0, False), (-4.0, False)]
        click(h, 150.0)
        want = 150.0 + max(gt.FIRST_GAP * (high - low), least)
        check(abs(tool.session.center - want) < 1e-6, f"the second starts a little farther: {tool.session.center} {want}")
        click(h, 200.0)
        want = 200.0 + max(50.0 * gt.GAP_SHRINK, least)
        check(abs(tool.session.center - want) < 1e-6, f"then each gap is a bit smaller (the curves bunch up): {tool.session.center} {want}")
        check(tool.session._adjust_warning() == STR.GRID_WARN_NEITHER, "a new pin has been neither moved nor turned")
        tool._rotate(0.5)
        check(tool.session._adjust_warning() == STR.GRID_WARN_NOT_MOVED, "turned, not moved")
        slide_to(h, 230.0)
        check(tool.session._adjust_warning() is None, "turned and moved")
        tool._rotate(0.5)
        slide_to(h, 285.0)
        tool._rotate(1.0)
        click(h, high - TOO_NEAR)  # (so that the pin, at the right end, is too near it)
        check(tool.session.center == high, "never beyond the right end")
        check(tool.position_problem() == STR.GRID_TOO_CLOSE, "too close")
        n, shown = len(grid(h)), len(popups.notices)
        tool._accept()
        check(len(grid(h)) == n and popups.notices[-1][1] == STR.GRID_TOO_CLOSE and len(popups.notices) == shown + 1,
              "and Enter shows a popup and stores nothing")
        slide_to(h, 120.0)
        check(tool.position_problem() == STR.GRID_RIGHT_OF_LAST, "left of the last")


def test_no_wheel_or_drag_when_idle():
    with grid_popups():
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # the wheel and a drag are not ours when nothing is being picked
        h = make(points=base)
        check(h.mode.gauge_wheel(1.0) is False, "idle: no wheel")
        h.mode.on_drag(ImagePoint(*at(200.0)))
        check(h.mode._grid_tool.session is None, "idle: no drag")


def test_guess_for_each_later_pin():
    with grid_popups() as popups:
        # ---- the guess for each later pin: GAP_SHRINK times the last gap (plate curves bunch up toward the right)
        h = make(points=[])
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        for grid_V, volts in {-1.0: 100.0, -2.0: 150.0}.items():
            slide_to(h, volts)
            tool.session.theta, tool.session.adjusted = 0.0, True
            popups.answers[:] = [(grid_V, False)]
            tool._accept()
        check(len(grid(h)) == 2, "two tangents placed")
        check(abs(tool.session.center - (150.0 + 50.0 * gt.GAP_SHRINK)) < 1e-6 and gt.GAP_SHRINK < 1.0, f"the guess {tool.session.center}")
        tool.cancel()


####################################################################################################
##  GRID TANGENTS  >  Drawing, hit testing, right-click
####################################################################################################
def test_hit_testing_along_the_slope():
    with grid_popups():
        def hit_index(hit):
            """The place in the line's list of a grid tangent hit (None: no hit)."""
            if hit is None:
                return None

            return next(i for i, point in enumerate(tool.line_of(hit.kind).tangents()) if point is hit.tangent)
        h = make(points=[])
        tool = h.mode._grid_tool

        # ---- the tangents are drawn and hit along their slope
        h = make(points=[(0.0, 100.0)])
        tool = h.mode._grid_tool
        x, y = at(100.0)
        ux, uy = tangent_direction(cal, 0.25)
        half = tangent_length(450) / 2  # (the test image is 450 high; the view maps the scene one to one)
        reach = half - 1

        check(hit_index(tool.nearest_tangent(ViewportPoint(x + ux * reach, y + uy * reach))) == 0, "near its end, along the tangent")
        check(tool.nearest_tangent(ViewportPoint(x - uy * 20, y + ux * 20)) is None, "20 px to the side: not on it")
        check(tool.nearest_tangent(ViewportPoint(x + ux * (half + 10), y + uy * (half + 10))) is None, "past its end")


def test_ticks_and_the_operating_point():
    with grid_popups():
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        def hit_index(hit):
            """The place in the line's list of a grid tangent hit (None: no hit)."""
            if hit is None:
                return None

            return next(i for i, point in enumerate(tool.line_of(hit.kind).tangents()) if point is hit.tangent)
        h = make(points=[(0.0, 100.0)])
        tool = h.mode._grid_tool

        # ---- ticks and the operating point: who gets the right-click
        operating = 150.0
        h = make(points=base, operating=operating)
        tool = h.mode._grid_tool
        both = h.mode.context_menu_entries(at(150.0))
        check(STR.MENU_OPERATING_REMOVE in [e.text for e in both if e] and STR.MENU_GRID_EDIT_VOLTAGE not in
              [e.text for e in both if e], f"the operating point wins over a tick on it: {[e and e.text for e in both]}")
        tick_only = h.mode.context_menu_entries(at(100.0))
        check([e.text for e in tick_only] == [STR.MENU_GRID_EDIT_VOLTAGE, STR.MENU_GRID_ADJUST, STR.MENU_GRID_REMOVE],
              "tick only")
        operating_only = h.mode.context_menu_entries(at(125.0))
        check(STR.MENU_OPERATING_REMOVE not in [e.text for e in operating_only if e], "the operating point is elsewhere")
        check(hit_index(tool.nearest_tangent(ViewportPoint(at(150.0)[0] + 1, at(150.0)[1] + 1))) == 1, "near a tick")
        check(tool.nearest_tangent(ViewportPoint(at(150.0)[0] + 12, at(150.0)[1])) is None, "far from every tick")
        check(hit_index(tool.nearest_tangent(ViewportPoint(*at(104.0)))) == 0 and tool.nearest_tangent(ViewportPoint(*at(300.0))) is None, "nearest")
        # hidden things are not there to point at (a session shows them)
        line = h.doc.load_line
        lines = h.mode._load_lines
        check(LoadLineKind.DC in lines.lines_at(ViewportPoint(*at(200.0))) and lines.near_operating_point(ViewportPoint(*at(150.0))), "the line and the dot can be pointed at")
        line.visibility = LabeledElementVisibility.HIDDEN
        check(not lines.lines_at(ViewportPoint(*at(200.0))) and lines.near_operating_point(ViewportPoint(*at(150.0))), "a hidden line: not near")
        line.operating_point_visible = False
        check(not lines.near_operating_point(ViewportPoint(*at(150.0))), "a hidden dot: not near")
        line.tangents.visible = False
        check(tool.nearest_tangent(ViewportPoint(*at(104.0))) is None, "hidden tangents: not hit")
        tool.session = gt.MarkingSession(tool=tool, target=DcLineWithTangents(line), saved=gt.SavedGridTangents(tangents=[], labels_shown=True))
        check(hit_index(tool.nearest_tangent(ViewportPoint(*at(104.0)))) == 0, "while tangents are marked they show, and can be hit")
        tool.session = None
        line.visibility = LabeledElementVisibility.SHOWN
        line.operating_point_visible = line.tangents.visible = True
        h.doc.load_line = None
        check(tool.nearest_tangent(ViewportPoint(*at(150.0))) is None, "no load line")


####################################################################################################
##  GRID TANGENTS  >  Editing: add
####################################################################################################
def test_adding_a_point():
    with grid_popups() as popups:
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # ---- adding a point: a session of one click with the gauge, then the popup
        h = make(points=base)
        tool = h.mode._grid_tool
        on_line = at(125.0)
        entries = h.mode.context_menu_entries(on_line)
        check(DC_GRID_ADD in [e.text for e in entries if e], "the load line menu offers it")
        popups.answers[:] = [(-1.0, False)]
        popups.asked.clear()
        seen = []
        fake = gt.ask_numbers_or_extra

        def watching(**kw):
            seen.append((kind_of(tool), h.mode.grid_labels_forced()))
            return fake(**kw)

        with patched(gt, ask_numbers_or_extra=watching):
            [e for e in entries if e and e.text == DC_GRID_ADD][0].slot()
            check(kind_of(tool) is gt.AddingSession and tool.active, "a session starts")
            check([c[3:] for c in centers(h)] == [(gt.AUTO_ZOOM,)] and "fit" not in h.log, f"zooms in {centers(h)}")
            check(h.panels[0].shown and h.panels[0].setup is gt.AddingSession.panel_setup, "the panel for an add")
            check(abs(h.mode.grid_gauge().center_plate_V - 125.0) < 0.01, "the gauge starts where it was asked for")
            check(popups.asked == [] and h.mode.context_menu_entries(on_line) == [], "no popup yet, no right-click menu")
            popups.anyway_answers[:] = [False]
            click_raw(h, 125.0)
            check(popups.warnings[-1][1] == STR.GRID_WARN_NOT_TURNED and popups.asked == [] and kind_of(tool) is gt.AddingSession,
                  "not turned: the warning (moving is not asked for when adding)")
            click(h, 125.0)
            gt.ask_numbers_or_extra = fake
            check(seen == [(gt.AddingSession, True)], f"during the popup {seen}")
            check(grid(h) == [(0.0, 100.0), (-1.0, 125.0), (-2.0, 150.0), (-4.0, 200.0)], f"added in place {grid(h)}")
            check(popups.asked[0][0] == "" and popups.asked[0][2] is None, "empty box, no Done button")
            check(h.committed[-1] == STR.GRID_MSG_ADDED, "committed")
            check(h.log.count("fit") == 1, "zooms back to fit")
            check(popups.probes[-1][-5.0] == STR.GRID_RANGE_BETWEEN.format(above=STR.volts(0.0),
                    below=STR.volts(-2.0)) and popups.probes[-1][-1.0] is None,
                    f"range {popups.probes[-1]}")
            check(tool.session is None and tool.gauge() is None and not h.panels[0].shown, "back to idle, panel gone")
            added = h.doc.load_line.tangents.marked[1]
            check(added.slope_mA_per_V != 0.25, "the added tangent has its own slope")

            popups.answers[:] = [None]
            n = len(h.committed)
            tool.start_add(ViewportPoint(*at(260.0)))
            click(h, 260.0)
            check(len(h.committed) == n and len(grid(h)) == 4, "a cancelled popup adds nothing")
            check(kind_of(tool) is gt.AddingSession, "and the session goes on")
            check(h.mode.handle_escape() is True and tool.session is None and len(grid(h)) == 4, "Esc cancels")
            check(not h.panels[0].shown, "and the panel goes")
            tool.start_add(ViewportPoint(*at(260.0)))
            click(h, 150.0)
            check(popups.notices[-1][1] == STR.GRID_SAME_PLACE, "same place")
            click(h, 150.0 + TOO_NEAR)
            check(popups.notices[-1][1] == STR.GRID_TOO_CLOSE, "too close")
            tool.cancel()
            tool.start_adjust(tan(tool, 1))
            tool.start_add(ViewportPoint(*at(260.0)))
            check(kind_of(tool) is gt.AdjustingSession, "not while moving")
            tool.reset()
            h = make(points=[])
            h.mode._grid_tool.start_add(ViewportPoint(*at(125.0)))
            check(kind_of(h.mode._grid_tool) is gt.AddingSession, "(the tool itself does not need other points)")
            h.mode._grid_tool.reset()


####################################################################################################
##  GRID TANGENTS  >  Gauge: turning and sliding
####################################################################################################
def test_turning_the_gauge():
    with grid_popups() as popups:
        line_dir = ViewportVector(0.2, 0.325)  # the load line on the screen: 0.2 px per V to the right, 0.325 px per V down

        # ---- the tangent gauge: turning it, sliding it, and the slope stored with a crossing

        h, tool = start()
        check(tool.session.center is not None and abs(tool.session.center - 110.0) < 1e-9, f"the first pin starts at 5%: {tool.session.center}")
        check(tool.step(StepKind.SLIDE, 1, False) and tool.session.center is not None, "a step")
        hover(h, 150.0)
        first = tool.gauge().theta
        check(abs(first - gg.perpendicular(line_dir)) < 1e-9, "a marking session starts at right angles to the load line")
        popups.answers[:] = [(-1.0, False), (-2.0, False), (-3.0, False), (-4.0, False)]
        popups.anyway_answers[:] = [False]
        click_raw(h, 150.0)
        check(popups.warnings[-1][1] == STR.GRID_WARN_NOT_TURNED and grid(h) == [], "moved but not turned: warned, nothing stored")
        tool._rotate(20.0)
        turned = tool.gauge().theta
        click_raw(h, 150.0)
        check(grid(h) == [(-1.0, 150.0)], "turned: placed")

        # turning: arrow keys and panel buttons (counterclockwise is a positive amount; the picture's y points down)
        hover(h, 200.0)
        carried = tool.gauge().theta
        check(abs(carried - turned) < 1e-9, "the next crossing starts at the angle the last one had")
        popups.anyway_answers[:] = [False]
        click_raw(h, 200.0)
        check(popups.warnings[-1][1] == STR.GRID_WARN_NOT_TURNED and len(grid(h)) == 1, "but that start does not count as turned")
        half = tool.gauge().length / 2
        check(tool.step(StepKind.TURN, 1, False) is True, "arrow up")
        one = gt.STEP_PIXELS * gg.end_step(half)
        check(abs(tool.gauge().theta - (carried - one)) < 1e-9, "one step moves the end of the line by half a pixel")
        check(tool.step(StepKind.TURN, -1, False) and abs(tool.gauge().theta - carried) < 1e-9, "arrow down turns it back")
        tool.step(StepKind.TURN, 1, True)
        check(abs(tool.gauge().theta - (carried - 10 * gt.STEP_PIXELS * gg.end_step(half))) < 1e-9, "Shift: ten")
        tool.step(StepKind.TURN, -1, True)
        check(h.mode.gauge_step(StepKind.TURN, 1, False) is True, "through the mode")
        tool._rotate(-(carried - tool.gauge().theta))  # (back to `carried` exactly)
        check(h.panels[0].on_step is not None, "the panel is given a step handler")
        h.panels[0].on_step(StepKind.TURN, 1, False)
        check(abs(tool.gauge().theta - (carried - gt.STEP_PIXELS * gg.end_step(half))) < 1e-9, "a panel button turns it too")
        h.panels[0].on_step(StepKind.TURN, -1, False)

        # the slope is stored once the angle was adjusted, in data units
        tool._rotate(20.0)
        adjusted = tool.gauge().theta
        click(h, 200.0)
        stored = h.doc.load_line.tangents.marked[1].slope_mA_per_V
        check(abs(stored - gg.slope_of(cal, adjusted)) < 1e-9, f"the slope is stored: {stored}")
        check(abs(gg.theta_of(cal, stored) - adjusted) < 1e-6, "and gives the angle back")
        hover(h, 250.0)
        check(abs(tool.gauge().theta - adjusted) < 1e-9, "the adjusted angle is the next start")
        popups.anyway_answers[:] = [False]
        click_raw(h, 250.0)
        check(popups.warnings[-1][1] == STR.GRID_WARN_NOT_TURNED and len(grid(h)) == 2, "carried, not adjusted: warned")

        # the limit: never vertical in the data
        for _ in range(40):
            tool.step(StepKind.TURN, 1, True)
        check(abs(gg._graph_angle(cal, tool.gauge().theta)) <= gg.GAUGE_LIMIT + 1e-9, "the angle is limited")
        for _ in range(80):
            tool.step(StepKind.TURN, -1, True)
        check(abs(gg._graph_angle(cal, tool.gauge().theta)) <= gg.GAUGE_LIMIT + 1e-9, "and in the other direction")


def test_idle_tool():
    with grid_popups():
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # idle: nothing is used
        h = make(points=base)
        check(h.mode.gauge_step(StepKind.TURN, 1, False) is False and h.mode.gauge_wheel(1.0) is False, "idle: not used")
        check(h.mode._grid_tool.step(StepKind.SLIDE, 1, False) is False and h.mode.handle_enter() is False, "idle: not used either")


def test_sliding_by_steps():
    with grid_popups():
        # sliding: by a step it moves along the line
        h, tool = start()
        hover(h, 150.0)
        x0, y0 = tool._center_in_viewport()
        tool.step(StepKind.SLIDE, 1, False)
        x1, y1 = tool._center_in_viewport()
        check(abs(math.hypot(x1 - x0, y1 - y0) - gt.STEP_PIXELS) < 1e-6 and x1 > x0, "half a pixel to the right")
        tool.step(StepKind.SLIDE, -1, True)
        x2, y2 = tool._center_in_viewport()
        check(abs(math.hypot(x2 - x1, y2 - y1) - 10 * gt.STEP_PIXELS) < 1e-6 and x2 < x1, "Shift: ten steps, to the left")


def test_moving_a_crossing():
    with grid_popups() as popups:
        base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]

        # moving a crossing: it starts at its tangent, and has to be turned again
        h = make(points=base)
        h.doc.load_line.tangents.marked[1] = replace(h.doc.load_line.tangents.marked[1], slope_mA_per_V=0.4)
        tool = h.mode._grid_tool
        tool.start_adjust(tan(tool, 1))
        check(abs(tool.gauge().theta - gg.theta_of(cal, 0.4)) < 1e-9, "the gauge starts at the stored tangent")
        popups.anyway_answers[:] = [False]
        click_raw(h, 170.0)
        check(popups.warnings[-1][1] == STR.GRID_WARN_NOT_TURNED and kind_of(tool) is gt.AdjustingSession,
              "moving without turning: warned, and Keep adjusting changes nothing")
        check(h.doc.load_line.tangents.marked[1].plate_V == 150.0 and h.doc.load_line.tangents.marked[1].slope_mA_per_V == 0.4,
              "and nothing changed")
        tool._rotate(5.0)
        shown = len(popups.warnings)
        click_raw(h, 160.0)
        check(len(popups.warnings) == shown, "turned: no warning")
        moved = h.doc.load_line.tangents.marked[1]
        expected = gg.slope_of(cal, gg.theta_of(cal, 0.4) - 5.0)
        check(abs(moved.slope_mA_per_V - expected) < 1e-9 and abs(moved.plate_V - 160.0) < 1e-9, "turned: the new tangent")
        tool.start_adjust(tan(tool, 0))
        check(abs(tool.gauge().theta - gg.theta_of(cal, 0.25)) < 1e-9, "each starts at its own tangent")
        tool.cancel()


####################################################################################################
##  GRID TANGENTS  >  Accept anyway
####################################################################################################
def test_accept_anyway():
    with grid_popups() as popups:
        line_dir = ViewportVector(0.2, 0.325)  # the load line on the screen: 0.2 px per V to the right, 0.325 px per V down

        # ---- Accept anyway: the angle is stored as it is (at right angles to the load line if never turned)
        h, tool = start()
        popups.answers[:] = [(-1.0, False)]
        popups.anyway_answers[:] = [True]
        shown = len(popups.warnings)
        click_raw(h, 150.0)
        check(len(popups.warnings) == shown + 1 and len(grid(h)) == 1, "Accept anyway stores the point")
        perpendicular = gg.slope_of(cal, gg.perpendicular(line_dir))
        check(abs(h.doc.load_line.tangents.marked[0].slope_mA_per_V - perpendicular) < 1e-9, "at right angles to the load line")
        check(not tool.session.moved and not tool.session.adjusted, "the next crossing starts unmoved and unturned again")

        # neither moved nor turned: the question says so; Keep adjusting is the answer that leaves the session as it was
        tool.session.center = 200.0
        popups.anyway_answers[:] = [False]
        tool._accept()
        check(popups.warnings[-1][1] == STR.GRID_WARN_NEITHER and len(grid(h)) == 1 and kind_of(tool) is gt.MarkingSession,
              "neither moved nor turned")
        check(popups.warnings[-1][2:] == (STR.GRID_ACCEPT_ANYWAY, STR.GRID_KEEP_ADJUSTING), "the two buttons")

        # Done never accepts the pending gauge, so it has no popups
        shown, noted = len(popups.warnings), len(popups.notices)
        h.mode.handle_enter(finish=True)
        check(len(popups.warnings) == shown and len(popups.notices) == noted and tool.session is None,
              "Done: no popups (and with one point, it ends the session)")


####################################################################################################
##  GRID TANGENTS  >  Marking: gauge, Esc ladder, Cancel
####################################################################################################
def test_gauge_in_marking():
    with grid_popups() as popups:
        # ---- marking: the gauge's look, Done placing an adjusted gauge, the Esc ladder, Cancel
        h = make(points=[(0.0, 80.0)])
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        check(tool.gauge().adjusted is False and h.panels[0].hint == STR.GRID_HINT_DONE_NEEDS, "a new gauge: a first guess")
        check(h.panels[0].done_enabled is False, "Done is off with no points")
        slide_to(h, 150.0)
        check(tool.gauge().adjusted is True and h.panels[0].hint == STR.GRID_HINT_DONE_PLACES,
              "moved: adjusted, so Done will place it")
        check(h.panels[0].done_enabled is True, "and one tangent is enough for Done")
        popups.answers[:] = [(-1.0, False)]
        tool._rotate(5.0)
        tool._accept()
        check(grid(h) == [(-1.0, 150.0)] and tool.gauge().adjusted is False, "after Accept the next gauge is a guess again")
        check(h.panels[0].done_enabled is True and offered(h.mode, STR.MENU_GRID_CANCEL), "one point: Done and Cancel are on")
        check(h.panels[0].hint == STR.GRID_HINT_DONE_SKIPS, "and Done will skip the untouched gauge")

        # one point and an adjusted gauge: Done is possible and places the gauge (the grid voltage is always asked)
        tool._rotate(5.0)
        check(h.panels[0].done_enabled is True and offered(h.mode, STR.MENU_GRID_DONE) and offered(h.mode, STR.MENU_GRID_CANCEL),
              "an adjusted gauge counts as a point")
        check(h.panels[0].hint == STR.GRID_HINT_DONE_PLACES, "and Done will place it")
        popups.asked.clear()
        popups.answers[:] = [None]
        h.panels[0].on_done()
        check(popups.asked[-1][2] is None and kind_of(tool) is gt.MarkingSession and grid(h) == [(-1.0, 150.0)],
              "Done asks for the grid voltage, without a Done button; a cancelled popup goes back to the session")
        slide_to(h, 140.0)
        n = len(popups.notices)
        h.panels[0].on_done()
        check(popups.notices[n] == (STR.GRID_POPUP_TITLE, STR.GRID_RIGHT_OF_LAST) and grid(h) == [(-1.0, 150.0)],
              "a wrong place: the notice, nothing stored, still marking")
        slide_to(h, 200.0)
        popups.answers[:] = [(-2.0, False)]
        h.panels[0].on_done()
        check(grid(h) == [(-1.0, 150.0), (-2.0, 200.0)] and tool.session is None, "Done placed the gauge and ended")
        check(h.committed[-1] == STR.GRID_MSG_MARKED.format(count=2) and not h.panels[0].shown, "committed, panel gone")


def test_two_points_and_an_untouched_gauge():
    with grid_popups() as popups:
        # two points and an untouched gauge: Done keeps the two (the gauge is dropped); an adjusted one makes three
        h = make(points=[])
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False), (-2.0, False), (-3.0, True)]
        click(h, 150.0)
        click(h, 200.0)
        h.panels[0].on_done()
        check(grid(h) == [(-1.0, 150.0), (-2.0, 200.0)] and h.committed[-1] == STR.GRID_MSG_MARKED.format(count=2),
              "an untouched gauge is dropped")
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False), (-2.0, False), (-3.0, False)]
        click(h, 150.0)
        click(h, 200.0)
        slide_to(h, 250.0)
        popups.asked.clear()
        h.mode.handle_enter(finish=True)  # Ctrl/Cmd + Enter does the same as the button
        check(len(grid(h)) == 3 and tool.session is None and popups.asked[-1][0] == "-3",
              f"an adjusted gauge is placed by Done {grid(h)}")


def test_esc_steps_back():
    with grid_popups() as popups:
        # the Esc ladder
        h = make(points=[(0.0, 80.0)])
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False), (-2.5, False)]
        click(h, 150.0)
        click(h, 200.0)
        slide_to(h, 260.0)
        tool._rotate(30.0)
        turned = tool.current_theta()
        h.status.clear()
        check(h.mode.handle_escape() is True and not tool._touched() and len(grid(h)) == 2, "Esc 1: the adjusted gauge is reset")
        last_slope = h.doc.load_line.tangents.marked[-1].slope_mA_per_V
        check(h.status[-1] == STR.GRID_MSG_GAUGE_RESET and abs(tool.current_theta() - gg.theta_of(cal, last_slope)) < 1e-6,
              "back at the angle of the last point")
        check(tool.session.center == tool.session.next_center(), "and at the guess")
        check(h.panels[0].hint == STR.GRID_HINT_DONE_SKIPS and h.panels[0].done_enabled is True, "panel follows the reset")
        check(turned != tool.current_theta(), "the turn was thrown away")
        check(h.mode.handle_escape() is True and len(grid(h)) == 1 and tool._touched(), "Esc 2: the last point is taken back")
        check(abs(tool.session.center - 200.0) < 0.01 and h.status[-1] == STR.GRID_MSG_TAKEN_BACK, "it is the gauge now, in its place")
        check(h.panels[0].count == 1 and tool.gauge().adjusted is True, "the count and the look follow")
        popups.asked.clear()
        popups.answers[:] = [(-2.5, False)]
        tool._accept()
        check(popups.asked[-1][0] == "-2.5" and grid(h)[-1] == (-2.5, 200.0), "accepting it again: its old grid voltage is offered")
        check(h.mode.handle_escape() is True and len(grid(h)) == 1, "Esc: taken back again")
        check(h.mode.handle_escape() is True and not tool._touched(), "Esc: reset")
        check(h.mode.handle_escape() is True and len(grid(h)) == 0 and tool._touched(), "Esc: the first point is taken back")
        check(h.mode.handle_escape() is True and not tool._touched() and kind_of(tool) is gt.MarkingSession, "Esc: reset")
        check(h.mode.handle_escape() is True and tool.session is None and grid(h) == [(0.0, 80.0)],
              "Esc with nothing left: cancelled, the earlier points are back")
        check(h.status[-1] == STR.GRID_MSG_CANCELLED and not h.committed, "and nothing was committed")


def test_cancelling():
    with grid_popups() as popups:
        # Cancel: always possible; a question only when the session has points of its own
        h = make(points=[(0.0, 80.0)])
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        n = len(popups.warnings)
        h.panels[0].on_cancel()
        check(len(popups.warnings) == n and tool.session is None and grid(h) == [(0.0, 80.0)], "no points: no question")
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False)]
        click(h, 150.0)
        popups.anyway_answers[:] = [False, True]
        h.panels[0].on_cancel()
        check(kind_of(tool) is gt.MarkingSession and grid(h) == [(-1.0, 150.0)], "Keep marking")
        h.panels[0].on_cancel()
        check(tool.session is None and grid(h) == [(0.0, 80.0)] and not h.committed,
              "Discard: the old points are back")


def test_done_does_not_slide_the_view():
    with grid_popups() as popups:
        # Done does not slide the view to a next place (it only does if marking goes on)
        h = make(points=[])
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False), (-2.0, False), (-3.0, False)]
        click(h, 150.0)
        click(h, 200.0)
        slide_to(h, 250.0)

        h.log.clear()
        h.panels[0].on_done()
        check(tool.session is None and len(grid(h)) == 3 and not slid(h),
              "Done with an adjusted gauge: the view stays")
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False), (-2.0, True)]
        click(h, 150.0)
        h.log.clear()
        click(h, 200.0)  # the popup's Done button
        check(tool.session is None and not slid(h), "the popup's Done button: the view stays")
        h = make(points=[], operating=290.0)  # Done asks about the operating point; Continue adding goes on, and slides
        tool = h.mode._grid_tool
        h.mode._mark_grid_tangents()
        popups.answers[:] = [(-1.0, False), (-2.0, False)]
        click(h, 150.0)
        slide_to(h, 200.0)
        tool._rotate(5.0)
        popups.anyway_answers[:] = [False]
        h.log.clear()
        h.panels[0].on_done()
        check(kind_of(tool) is gt.MarkingSession and len(grid(h)) == 2 and slid(h),
              "Continue adding: marking goes on, the view slides to the next place")


####################################################################################################
##  GRID TANGENTS  >  Marking: session types and panel
####################################################################################################
def test_session_types_and_panel():
    with grid_popups():
        h = make(points=[])
        tool = h.mode._grid_tool
        # each kind of session has its own panel setup, and only marking shows Done
        setups = {cls: cls.panel_setup for cls in (gt.MarkingSession, gt.AddingSession, gt.AdjustingSession)}
        check(len(set(setups.values())) == 3, "the three kinds of session have their own panel setups")
        check({cls.__name__: setup.marking for cls, setup in setups.items()} == {
                "MarkingSession": True,
                "AddingSession": False,
                "AdjustingSession": False}, "only marking shows Done")

        # what each kind of session decides for itself
        line_for_sessions = DcLineWithTangents(LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0))
        marking = gt.MarkingSession(tool=tool, target=line_for_sessions, saved=gt.SavedGridTangents(tangents=[], labels_shown=True))
        check(marking._was_empty and not marking.touched(), "a marking session of a line with no tangents: empty, untouched")
        check(marking._adjust_warning() == STR.GRID_WARN_NEITHER, "neither moved nor turned")
        marking.center_set_by_user()
        check(marking.touched() and marking._adjust_warning() == STR.GRID_WARN_NOT_TURNED, "moved, not turned")
        marking.adjusted, marking.moved = True, False
        check(marking._adjust_warning() == STR.GRID_WARN_NOT_MOVED, "turned, not moved")
        check(not gt.MarkingSession(
                tool=tool,
                target=line_for_sessions,
                saved=gt.SavedGridTangents(tangents=[GridTangent(0.0, 80.0, 0.25)], labels_shown=True))._was_empty, "had tangents")
        adding = gt.AddingSession(tool=tool, target=line_for_sessions)
        adding.center_set_by_user()
        check(not adding.touched() and adding._adjust_warning() == STR.GRID_WARN_NOT_TURNED, "adding: only the turn counts")
        adding.adjusted = True
        check(adding.touched() and adding._adjust_warning() is None, "adding, turned")
        check(not adding.can_finish() and not adding.can_cancel() and marking.can_cancel(), "only marking has Done and Cancel")

        shared = BindablePanel()
        for _ in range(2):
            h.grid_panel = shared
            tool = gt.GridTool(host=h, line_tool=h.mode._load_lines)
            check(tool._qt_panel(tool.request_cancel, tool.finish, tool._accept, tool._panel_step) is shared
                  and shared.bound[1] == tool.finish, "the shared panel is bound to the tool that asks for it")


def test_zoom_when_started_from_the_right_click_menu():
    with grid_popups():
        h = make(points=[])
        h.mode._mark_grid_tangents()  # from the Load Line menu: the view only slides
        check([c[3:] for c in centers(h)] == [()], f"the menu start does not zoom {centers(h)}")
        h.mode._grid_tool.cancel()

        h = make(points=[])
        entries = h.mode.context_menu_entries(at(125.0))
        [e for e in entries if e and e.text == DC_GRID_MARK][0].slot()
        check([c[3:] for c in centers(h)] == [(gt.AUTO_ZOOM,)], f"the right-click start zooms in {centers(h)}")
        h.mode._grid_tool.cancel()
        check("fit" not in h.log, "Cancel leaves the view alone")

        h = make(points=[(0.0, 100.0), (-2.0, 150.0)])
        for start_session in (lambda tool: tool.start_add(ViewportPoint(*at(125.0))),
                              lambda tool: tool.start_adjust(tan(tool, 0))):
            start_session(h.mode._grid_tool)
            h.mode._grid_tool.cancel()
        check([c[3:] for c in centers(h)] == [(gt.AUTO_ZOOM,)] * 2 and "fit" not in h.log, f"Add and Adjust {h.log}")


test_starting_and_clicking()
test_done_by_the_popup_button()
test_done_needs_two_points()
test_enter_accepts_the_gauge()
test_operating_point_outside_the_tangents()
test_leaving_drops_the_session()
test_moving_a_point()
test_removing_points()
test_accepting_a_move_is_checked()
test_view_centers_on_the_first_guess()
test_wheel_turns_the_gauge()
test_tangent_gauge()
test_mouse_pins_and_drags_the_gauge()
test_first_guess_for_the_pin()
test_no_wheel_or_drag_when_idle()
test_guess_for_each_later_pin()
test_hit_testing_along_the_slope()
test_ticks_and_the_operating_point()
test_adding_a_point()
test_turning_the_gauge()
test_idle_tool()
test_sliding_by_steps()
test_moving_a_crossing()
test_accept_anyway()
test_gauge_in_marking()
test_two_points_and_an_untouched_gauge()
test_esc_steps_back()
test_cancelling()
test_done_does_not_slide_the_view()
test_session_types_and_panel()
test_zoom_when_started_from_the_right_click_menu()
check.finish()
