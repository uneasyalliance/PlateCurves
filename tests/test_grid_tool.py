"""Tests of marking, moving, adding and removing grid tangents (pcg/grid_tool.py) through the Load Line
mode, with a fake host, view, popup and panel. The screen is the image, unzoomed (1 pixel = 1 image pixel)."""
import math
import types
from dataclasses import replace

from qt_stubs import PF, FakeImage  # noqa: F401  (installs the fake PySide6)

from helpers import Checks

import pcg.gauge_geometry as gg
import pcg.grid_tool as gt
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.load_line_model import GridTangent, LoadLine
from pcg.mode_id import ModeId
from pcg.modes import mode_for

check = Checks()
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)  # 0.2 pixel per V, 0.65 per mA


class Rect:
    def __init__(self, width): self.w = width
    def width(self): return self.w
    def sceneBoundingRect(self): return self


class Panel:
    def __init__(self, on_cancel, on_done, on_accept, on_step, on_control):
        self.on_cancel, self.on_done, self.on_accept, self.on_step = on_cancel, on_done, on_accept, on_step
        self.on_control, self.shown, self.count, self.control, self.kind = on_control, False, None, None, None

    def show_panel(self, count, kind): self.shown, self.count, self.kind = True, count, kind
    def hide_panel(self): self.shown = False
    def set_count(self, count): self.count = count
    def set_control(self, control): self.control = control


def at(volts):
    """The screen position of the load line (Ra = 2 k, B+ = 300 V) at this plate voltage."""
    return cal.to_image(volts=volts, ma=(300.0 - volts) / 2.0)


def make(points=(), labels_shown=False, operating=None):
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
    line.grid_tangents = [GridTangent(grid_V=g, plate_V=v, slope_mA_per_V=0.25) for g, v in points]
    line.grid_labels_shown = labels_shown
    line.operating_point_plate_V = operating
    h = types.SimpleNamespace(doc=Document(axes=cal, load_line=line), image=FakeImage(450, 450), status=[], log=[])
    h.image_item = Rect(0)
    h.view = types.SimpleNamespace(
        set_picking=lambda on, arrow_cursor=False: h.log.append(("picking", on, arrow_cursor)),
        viewport_point=lambda x, y: (x, y), viewport_point_of_global=lambda pos: pos,
        scene_point_of_global=lambda pos: pos, global_point=lambda x, y: (x, y),
        visible_scene_rect=lambda: Rect(40.0),
        viewport_extent=lambda: (600.0, 400.0),
        animate_to=lambda x, y, bounds, magnification: h.log.append(("zoom", round(x, 1), round(y, 1), magnification)))
    h.label_under = None
    h.overlay = types.SimpleNamespace(label_at=lambda pt: h.label_under)
    h.show_message = h.status.append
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
    h.set_modified = lambda m: setattr(h.doc, "modified", m)
    h.mode = mode_for(ModeId.LOAD_LINE, h)
    h.panels = []

    def make_panel(on_cancel, on_done, on_accept, on_step, on_control):
        h.panels.append(Panel(on_cancel, on_done, on_accept, on_step, on_control))
        return h.panels[-1]

    h.mode.grid_tool._make_panel = make_panel
    h.engage = False
    h.mode.grid_tool.engage_down = lambda: h.engage
    return h


probes = []  # what the popup's check said for a few values, when the popup was open
asked = []  # (default text, check, extra_button, near) of every popup
answers = []  # what the popup answers, in order: (value, used_extra) or None


def fake_popup(parent, title, fields, near, clearance, check, extra_button=None, **kw):
    asked.append((fields[0][1], check, extra_button, near, clearance, title, parent))
    probes.append({value: check([value]) for value in (1.0, -1.0, -1.5, -3.0, -5.0)})  # (while the popup is open)
    answer = answers.pop(0)
    return None if answer is None else ([answer[0]], answer[1])


gt.ask_numbers_or_extra = fake_popup


def slide_to(h, volts):
    """Slide the gauge's center to this plate voltage with the mouse (the engage key held, Slide control)."""
    tool = h.mode.grid_tool
    tool.set_control(gt.SLIDE)
    h.engage = True
    h.mode.hover(PF(*at(volts)))
    h.engage = False


def click_raw(h, volts):
    """Slide the gauge there and click (to accept), without turning the gauge."""
    slide_to(h, volts)
    h.mode.on_click(PF(0.0, 0.0))  # (where the pointer is does not matter)


def click(h, volts):
    """The same after turning the gauge a little (every grid tangent has to be turned)."""
    slide_to(h, volts)
    tool = h.mode.grid_tool
    if not tool._adjusted:
        tool.rotate(0.01)
    h.mode.on_click(PF(0.0, 0.0))


def base_points_center(h, index):
    return h.doc.load_line.grid_tangents[index].plate_V


def grid(h):
    return [(p.grid_V, round(p.plate_V, 3)) for p in h.doc.load_line.grid_tangents]


# ---- marking: start
h = make(points=[(0.0, 80.0)], labels_shown=True)
tool = h.mode.grid_tool
check(h.mode.menu_state().mark_grid and not h.mode.menu_state().busy, "idle menu state")
h.mode.mark_grid_tangents()
check(tool.state is gt.GridState.MARKING and tool.active and tool.busy, "marking")
check(h.doc.load_line.grid_tangents == [], "the session starts empty")
check(("picking", True, True) in h.log and h.panels[0].shown and h.panels[0].count == 0, "cross-hair and panel")
check(h.status[-1] == gt.MARK_PROMPT, "prompt")
check(not any(e[0] == "zoom" for e in h.log if isinstance(e, tuple)), "the view is not zoomed")
state = h.mode.menu_state()
check(state.busy and state.marking_grid and not state.mark_grid and not state.close, "busy menu state")
check(h.mode.operating_hidden() and h.mode.grid_labels_forced(), "operating hidden, labels forced")
check(not h.mode.can_save_as() and not h.mode.can_edit_labels(), "no saving or label moving")
check(h.mode.context_menu_entries(at(200.0)) == [], "no right-click menu")
check(h.mode.hover(PF(*at(200.0))) is None, "no tooltips")
h.mode.mark_grid_tangents()  # again: nothing
check(len(h.panels) == 1 and h.mode.grid_tool._saved == ([GridTangent(0.0, 80.0, 0.25)], True), "saved the old points")

# ---- marking: clicks
answers[:] = [(-1.0, False), (-2.0, False), (-3.5, False)]
asked.clear()
click(h, 150.0)
click(h, 200.0)
check(grid(h) == [(-1.0, 150.0), (-2.0, 200.0)] and h.panels[0].count == 2, f"two points {grid(h)}")
check(asked[0][0] == "" and asked[1][0] == "", "no suggestion for the first two")
check(asked[0][2] == gt.DONE_BUTTON and asked[0][5] == "Grid Tangent", "the Done button")
check(asked[0][4] == 24 and asked[0][3] == cal.to_image(volts=150.0, ma=75.0), "popup near the point")
check(not any(e[0] == "zoom" for e in h.log if isinstance(e, tuple)), "the view doesn't move after a point")
click(h, 250.0)
check(asked[2][0] == "-3", f"the step is continued: {asked[2][0]!r}")
check(grid(h)[-1] == (-3.5, 250.0), "the typed value, not the suggestion")
check(probes[2][-1.5] == "Must be below -2 V." and probes[2][-5.0] is None, f"popup warnings {probes[2]}")
check(probes[0][1.0] is None and probes[1][-1.0] == "Must be below -1 V.", "first point free, then below the last")

# refused clicks: left of the last point, too close to it; a cancelled popup
n = len(asked)
click_raw(h, 280.0)
check(h.status[-1] == gt.TURN_FIRST and len(asked) == n, "a carried angle is not enough: turn it first")
click(h, 120.0)
check(h.status[-1] == gt.RIGHT_OF_LAST and len(asked) == n, "left of the last point")
click(h, 252.0)
check(h.status[-1] == gt.TOO_CLOSE and len(asked) == n, "too close")
answers[:] = [None]
click(h, 300.0)
check(len(asked) == n + 1 and len(grid(h)) == 3, "a cancelled popup drops the click")
click(h, -999.0)  # off the line? it snaps to the nearest end of the line: far left, left of the last point
check(len(asked) == n + 1, "nothing asked for a click left of the points")

# ---- Done by the popup button
answers[:] = [(-5.0, True)]
click(h, 280.0)
check(grid(h)[-1] == (-5.0, 280.0) and tool.state is gt.GridState.IDLE and not tool.busy, "done by the popup")
check(h.committed[-1] == "Grid tangents marked: 4 points.", h.committed)
check(h.doc.load_line.grid_labels_shown is False, "labels hidden when marking ends")
check(not h.panels[0].shown and "fit" not in h.log, "panel gone, the view left alone")
check(("picking", False, False) in h.log, "pointer back")
check(h.doc.modified and not h.mode.menu_state().busy, "modified, menus back")

# ---- Done with the button/Enter/menu; Enter and Esc
h = make(points=[(0.0, 80.0)], labels_shown=True)
tool = h.mode.grid_tool
check(h.mode.handle_enter() is False and h.mode.handle_escape() is False, "nothing to end")
h.mode.mark_grid_tangents()
answers[:] = [(-1.0, False)]
click(h, 150.0)
check(h.mode.handle_enter(finish=True) is True and tool.state is gt.GridState.IDLE, "Ctrl+Enter keeps the points")
check(grid(h) == [(-1.0, 150.0)] and h.committed[-1] == "Grid tangents marked: 1 point.", "one point")

# plain Enter accepts the gauge as it is (refused until turned), the panel's Accept button does the same
h = make(points=[])
tool = h.mode.grid_tool
h.mode.mark_grid_tangents()
slide_to(h, 150.0)
check(h.mode.handle_enter() is True and h.status[-1] == gt.TURN_FIRST and grid(h) == [], "Enter: turn it first")
tool.rotate(5.0)
answers[:] = [(-1.0, False), (-2.0, False)]
check(h.mode.handle_enter() is True and grid(h) == [(-1.0, 150.0)] and tool.state is gt.GridState.MARKING, "Enter")
slide_to(h, 200.0)
tool.rotate(5.0)
h.panels[0].on_accept()
check(grid(h) == [(-1.0, 150.0), (-2.0, 200.0)] and tool.state is gt.GridState.MARKING, "the Accept button")
h.panels[0].on_done()
check(tool.state is gt.GridState.IDLE and h.committed[-1] == "Grid tangents marked: 2 points.", "the Done button")

# ---- Cancel: Esc, the panel's button, the menu
for how in ("escape", "panel", "menu"):
    h = make(points=[(0.0, 80.0)], labels_shown=True)
    tool = h.mode.grid_tool
    h.mode.mark_grid_tangents()
    answers[:] = [(-1.0, False)]
    click(h, 150.0)
    if how == "escape":
        check(h.mode.handle_escape() is True, "escape used")
    elif how == "panel":
        h.panels[0].on_cancel()
    else:
        h.mode.cancel_marking_grid()
    check(grid(h) == [(0.0, 80.0)] and h.doc.load_line.grid_labels_shown is True, f"{how}: the earlier points are back")
    check(h.status[-1] == "Grid tangent marking cancelled." and not h.committed and tool.state is gt.GridState.IDLE,
          f"{how}: cancelled quietly {h.status[-1]!r}")
    check(not h.doc.modified, f"{how}: the document is unchanged")

# Done with nothing marked keeps the earlier points
h = make(points=[(0.0, 80.0)])
h.mode.mark_grid_tangents()
h.panels[0].on_done()
check(grid(h) == [(0.0, 80.0)] and h.status[-1] == "No grid tangents marked; the earlier ones are kept.", "no picks")
check(not h.committed, "nothing committed")

# the session is dropped quietly when the mode is left or the window closes
h = make(points=[(0.0, 80.0)])
h.mode.mark_grid_tangents()
answers[:] = [(-1.0, False)]
click(h, 150.0)
h.mode.reset()
check(grid(h) == [(0.0, 80.0)] and h.mode.grid_tool.state is gt.GridState.IDLE and not h.panels[0].shown, "reset")

# ---- moving a point
base = [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)]
h = make(points=base)
tool = h.mode.grid_tool
tick = h.mode.context_menu_entries(at(150.0))
tick_texts = [e.text for e in tick]
check(tick_texts == ["Move this grid tangent", "Remove this grid tangent"], f"tick menu {tick_texts}")
tick[0].slot()
check(tool.state is gt.GridState.MOVING and h.status[-1] == gt.MOVE_PROMPT and h.mode.menu_state().busy, "moving")
check(h.panels[0].shown and h.panels[0].kind == "move", "the panel is shown for a move")
check(not h.mode.menu_state().marking_grid, "no Done / Cancel items when moving")
check(not any(e[0] == "zoom" for e in h.log if isinstance(e, tuple)), "no zoom to the tick")
click(h, 220.0)
check(h.status[-1] == gt.BETWEEN_NEIGHBOURS and tool.state is gt.GridState.MOVING, "beyond the next point")
click(h, 90.0)  # (the line leaves the plot at 100 V, so this snaps onto the previous point)
check(h.status[-1] in (gt.BETWEEN_NEIGHBOURS, gt.SAME_PLACE), "beyond the previous point")
click(h, 200.0)
check(h.status[-1] == gt.SAME_PLACE, "on the next point")
click(h, 198.0)
check(h.status[-1] == gt.TOO_CLOSE, "too close to the next point")
click(h, 105.0)
check(h.status[-1] == gt.TOO_CLOSE, "too close to the previous point")
click(h, 170.0)
check(not h.panels[0].shown, "the panel goes when the move is done")
check(grid(h) == [(0.0, 100.0), (-2.0, 170.0), (-4.0, 200.0)], f"moved {grid(h)}")
check(h.committed == ["Grid tangent moved."] and tool.state is gt.GridState.IDLE, "move finished")
check("fit" not in h.log, "no zooming back")
check(0.0 < abs(h.doc.load_line.grid_tangents[1].slope_mA_per_V - 0.25) < 0.01, "the slope is the turned one")
check(h.mode.handle_escape() is False, "nothing left to cancel")

h = make(points=base)
h.mode.grid_tool.start_move(0)
check(h.mode.handle_escape() is True and grid(h) == [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)], "Esc while moving")
check(not h.committed and h.mode.grid_tool.state is gt.GridState.IDLE, "nothing changed")
check(h.status[-1] == "Grid tangent marking cancelled.", "cancelled")
h.mode.grid_tool.start_move(7)
check(h.mode.grid_tool.state is gt.GridState.IDLE, "no such point")
h.mode.grid_tool.start_move(0)
h.mode.grid_tool.start_marking()  # not while moving
check(h.mode.grid_tool.state is gt.GridState.MOVING, "one session at a time")
h.mode.grid_tool.reset()

# ---- removing points
h = make(points=base, labels_shown=True)
h.mode.context_menu_entries(at(150.0))[1].slot()
check(grid(h) == [(0.0, 100.0), (-4.0, 200.0)] and h.committed[-1] == "Grid tangent removed.", "removed one")
h.mode.grid_tool.remove_point(5)
check(len(h.committed) == 1, "no such point")
h.mode.grid_tool.remove_point(0)
check(h.doc.load_line.grid_labels_shown is True, "labels flag stays while points remain")
h.mode.grid_tool.remove_point(0)
check(grid(h) == [] and h.doc.load_line.grid_labels_shown is False, "none left: the flag is reset")

# ---- the tangent gauge: the center follows the pointer; nothing is drawn unless a crossing is being picked
h = make(points=base)
tool = h.mode.grid_tool
check(h.mode.grid_gauge() is None, "no gauge when idle")
h.mode.hover(PF(*at(120.0)))
check(h.mode.grid_gauge() is None, "still none: nothing is being picked")
tool.start_move(1)
check(h.mode.grid_gauge().center_plate_V == base_points_center(h, 1), "a move starts at the point")
redraws = h.redraws
h.mode.hover(PF(*at(170.0)))
check(abs(h.mode.grid_gauge().center_plate_V - 150.0) < 0.01 and h.redraws == redraws, "no engage key: no effect")
slide_to(h, 170.0)
gauge = h.mode.grid_gauge()
check(gauge is not None and abs(gauge.center_plate_V - 170.0) < 0.01, f"gauge {gauge}")
check(gauge.length == 160.0, f"40% of the shorter side: {gauge.length}")
line_dir = (0.2, 0.325)  # the load line on the screen: 0.2 px per V to the right, 0.325 px per V down
check(abs(gauge.theta - gg.theta_of(cal, 0.25)) < 1e-9, "a move starts at the stored tangent")
slide_to(h, 170.0)
check(h.redraws == redraws + 1, "redrawn only when the gauge changes")
h.mode.pointer_left_viewport()
check(h.mode.grid_gauge() is not None, "the gauge stays when the pointer leaves (the panel's buttons use it)")
tool.cancel()
check(h.mode.grid_gauge() is None, "the gauge goes with the session")

h = make(points=[])
entries = [e.text for e in h.mode.context_menu_entries(at(125.0))]
check("Mark grid tangents..." in entries and "Add grid tangent here" not in entries, f"no points yet: {entries}")
[e for e in h.mode.context_menu_entries(at(125.0)) if e.text == "Mark grid tangents..."][0].slot()
check(h.mode.grid_tool.state is gt.GridState.MARKING, "the menu item starts marking")

# ---- adding a point: a session of one click with the gauge, then the popup
h = make(points=base)
tool = h.mode.grid_tool
on_line = at(125.0)
entries = h.mode.context_menu_entries(on_line)
check("Add grid tangent here" in [e.text for e in entries], "the load line menu offers it")
answers[:] = [(-1.0, False)]
asked.clear()
seen = []
fake = gt.ask_numbers_or_extra


def watching(**kw):
    seen.append((tool.state, h.mode.operating_hidden(), h.mode.grid_labels_forced()))
    return fake(**kw)


gt.ask_numbers_or_extra = watching
[e for e in entries if e.text == "Add grid tangent here"][0].slot()
check(tool.state is gt.GridState.ADDING and tool.active and h.status[-1] == gt.ADD_PROMPT, "a session starts")
check(h.panels[0].shown and h.panels[0].kind == "add" and h.panels[0].control == gt.SLIDE, "the panel for an add")
check(abs(h.mode.grid_gauge().center_plate_V - 125.0) < 0.01, "the gauge starts where it was asked for")
check(asked == [] and h.mode.context_menu_entries(on_line) == [], "no popup yet, no right-click menu")
click_raw(h, 125.0)
check(h.status[-1] == gt.TURN_FIRST and asked == [] and tool.state is gt.GridState.ADDING, "turn the line first")
click(h, 125.0)
gt.ask_numbers_or_extra = fake
check(seen == [(gt.GridState.ADDING, True, True)], f"during the popup {seen}")
check(grid(h) == [(0.0, 100.0), (-1.0, 125.0), (-2.0, 150.0), (-4.0, 200.0)], f"added in place {grid(h)}")
check(asked[0][0] == "" and asked[0][2] is None, "empty box, no Done button")
check(h.committed[-1] == "Grid tangent added.", "committed")
check(probes[-1][-5.0] == "Must be between 0 V and -2 V." and probes[-1][-1.0] is None, f"range {probes[-1]}")
check(tool.state is gt.GridState.IDLE and tool.gauge() is None and not h.panels[0].shown, "back to idle, panel gone")
added = h.doc.load_line.grid_tangents[1]
check(added.slope_mA_per_V != 0.25, "the added tangent has its own slope")

answers[:] = [None]
n = len(h.committed)
tool.start_add(at(260.0))
click(h, 260.0)
check(len(h.committed) == n and len(grid(h)) == 4, "a cancelled popup adds nothing")
check(tool.state is gt.GridState.ADDING, "and the session goes on")
check(h.mode.handle_escape() is True and tool.state is gt.GridState.IDLE and len(grid(h)) == 4, "Esc cancels")
check(not h.panels[0].shown, "and the panel goes")
tool.start_add(at(260.0))
click(h, 150.0)
check(h.status[-1] == gt.SAME_PLACE, "same place")
click(h, 152.0)
check(h.status[-1] == gt.TOO_CLOSE, "too close")
tool.cancel()
tool.start_move(1)
tool.start_add(at(260.0))
check(tool.state is gt.GridState.MOVING, "not while moving")
tool.reset()
h = make(points=[])
h.mode.grid_tool.start_add(at(125.0))
check(h.mode.grid_tool.state is gt.GridState.ADDING, "(the tool itself does not need other points)")
h.mode.grid_tool.reset()

# ---- ticks and the operating point: who gets the right-click
operating = 150.0
h = make(points=base, operating=operating)
tool = h.mode.grid_tool
both = h.mode.context_menu_entries(at(150.0))
check([e.text if e else None for e in both] == [
    "Remove operating point", None, "Move this grid tangent", "Remove this grid tangent"], f"both {both}")
tick_only = h.mode.context_menu_entries(at(100.0))
check([e.text for e in tick_only] == ["Move this grid tangent", "Remove this grid tangent"], "tick only")
operating_only = h.mode.context_menu_entries(at(125.0))
check("Remove operating point" not in [e.text for e in operating_only], "the operating point is elsewhere")
check(tool.nearest_point((at(150.0)[0] + 1, at(150.0)[1] + 1)) == 1, "near a tick")
check(tool.nearest_point((at(150.0)[0] + 12, at(150.0)[1])) is None, "far from every tick")
check(tool.nearest_point(at(104.0)) == 0 and tool.nearest_point(at(300.0)) is None, "nearest")
h.doc.load_line = None
check(tool.nearest_point(at(150.0)) is None, "no load line")


# ---- the tangent gauge: turning it, sliding it, and the slope stored with a crossing
def start():
    h = make(points=[])
    h.mode.mark_grid_tangents()
    return h, h.mode.grid_tool


def hover(h, volts):
    slide_to(h, volts)


h, tool = start()
check(tool.center is not None and abs(tool.center - 200.0) < 20.0, "a session starts at the line's middle")
check(tool.control == gt.SLIDE and h.panels[0].control == gt.SLIDE, "in Slide")
check(tool.step("slide", 1, False) and tool.center is not None, "a step")
mid = tool.center
hover(h, 150.0)
first = tool.gauge().theta
check(abs(first - gg.perpendicular(line_dir)) < 1e-9, "a marking session starts at right angles to the load line")
answers[:] = [(-1.0, False), (-2.0, False), (-3.0, False), (-4.0, False)]
click_raw(h, 150.0)
check(h.status[-1] == gt.TURN_FIRST and grid(h) == [], "not turned: refused, nothing stored")
tool.rotate(20.0)
turned = tool.gauge().theta
click_raw(h, 150.0)
check(grid(h) == [(-1.0, 150.0)], "turned: placed")

# turning: arrow keys and panel buttons (counterclockwise is a positive amount; the picture's y points down)
hover(h, 200.0)
carried = tool.gauge().theta
check(abs(carried - turned) < 1e-9, "the next crossing starts at the angle the last one had")
click_raw(h, 200.0)
check(h.status[-1] == gt.TURN_FIRST and len(grid(h)) == 1, "but that start does not count as turned")
half = tool.gauge().length / 2
check(tool.step("rotate", 1, False) is True, "arrow up")
check(abs(tool.gauge().theta - (carried - gg.end_step(half))) < 1e-9, "one step moves the end of the line by a pixel")
check(tool.step("rotate", -1, False) and abs(tool.gauge().theta - carried) < 1e-9, "arrow down turns it back")
tool.step("rotate", 1, True)
check(abs(tool.gauge().theta - (carried - 10 * gg.end_step(half))) < 1e-9, "Shift: ten")
tool.step("rotate", -1, True)
check(h.mode.gauge_step("rotate", 1, False) is True, "through the mode")
tool.rotate(-(carried - tool.gauge().theta))  # (back to `carried` exactly)
check(h.panels[0].on_step is not None, "the panel is given a step handler")
h.panels[0].on_step("rotate", 1, False)
check(abs(tool.gauge().theta - (carried - gg.end_step(half))) < 1e-9, "a panel button turns it too")
h.panels[0].on_step("rotate", -1, False)

# the slope is stored once the angle was adjusted, in data units
tool.rotate(20.0)
adjusted = tool.gauge().theta
click(h, 200.0)
stored = h.doc.load_line.grid_tangents[1].slope_mA_per_V
check(abs(stored - gg.slope_of(cal, adjusted)) < 1e-9, f"the slope is stored: {stored}")
check(abs(gg.theta_of(cal, stored) - adjusted) < 1e-6, "and gives the angle back")
hover(h, 250.0)
check(abs(tool.gauge().theta - adjusted) < 1e-9, "the adjusted angle is the next start")
click_raw(h, 250.0)
check(h.status[-1] == gt.TURN_FIRST and len(grid(h)) == 2, "carried, not adjusted: refused")

# the limit: never vertical in the data
for _ in range(40):
    tool.step("rotate", 1, True)
check(abs(gg.graph_angle(cal, tool.gauge().theta)) <= gg.GAUGE_LIMIT + 1e-9, "the angle is limited")
for _ in range(80):
    tool.step("rotate", -1, True)
check(abs(gg.graph_angle(cal, tool.gauge().theta)) <= gg.GAUGE_LIMIT + 1e-9, "and in the other direction")

# idle: nothing is used
h = make(points=base)
check(h.mode.gauge_step("rotate", 1, False) is False and h.mode.gauge_toggle() is False, "idle: not used")
check(h.mode.grid_tool.step("slide", 1, False) is False and h.mode.handle_enter() is False, "idle: not used either")

# sliding: by a step it moves along the line
h, tool = start()
hover(h, 150.0)
x0, y0 = tool._center_screen()
tool.step("slide", 1, False)
x1, y1 = tool._center_screen()
check(abs(math.hypot(x1 - x0, y1 - y0) - 1.0) < 1e-6 and x1 > x0, "one pixel to the right")
tool.step("slide", -1, True)
x2, y2 = tool._center_screen()
check(abs(math.hypot(x2 - x1, y2 - y1) - 10.0) < 1e-6 and x2 < x1, "Shift: ten pixels, to the left")

# the mouse: only with the engage key held; Slide moves the center, Turn aims the line; Tab, a right-click or the
# panel switch; a click accepts the gauge where it is, not where the pointer is
h, tool = start()
slide_to(h, 150.0)
center, theta = tool.center, tool.gauge().theta
far = (at(250.0)[0], at(250.0)[1] - 40.0)
h.mode.hover(PF(*far))
check(tool.center == center and tool.gauge().theta == theta, "without the engage key the pointer does nothing")
check(h.mode.gauge_toggle() is True and tool.control == gt.TURN and h.panels[0].control == gt.TURN, "Tab: Turn")
h.engage = True
h.mode.hover(PF(*far))
check(tool.center == center, "Turn: the center stays")
aimed = gg.aim(tool._center_screen(), far)
check(abs(tool.gauge().theta - gg.clamp(cal, aimed)) < 1e-9, "the line points at the pointer")
h.engage = False
h.mode.hover(PF(0.0, 0.0))
check(abs(tool.gauge().theta - gg.clamp(cal, aimed)) < 1e-9, "released: it stays")
check(tool.toggle_control() is True and tool.control == gt.SLIDE, "toggled back")
h.panels[0].on_control(gt.TURN)
check(tool.control == gt.TURN, "the panel's column head chooses too")
h.engage = True
h.mode.hover(PF(*tool._center_screen()))
check(abs(tool.gauge().theta - gg.clamp(cal, aimed)) < 1e-9, "a pointer on the center gives no direction")
h.engage = False
answers[:] = [(-1.0, False)]
h.mode.on_click(PF(5.0, 5.0))  # (the pointer is somewhere else altogether)
placed = h.doc.load_line.grid_tangents[0]
check(placed.plate_V == center, "placed at the center, not at the pointer")
check(abs(placed.slope_mA_per_V - gg.slope_of(cal, gg.clamp(cal, aimed))) < 1e-9, "the stored slope is the aimed one")
check(tool.control == gt.SLIDE and h.panels[0].control == gt.SLIDE, "the next point starts in Slide")

# Tab and a right-click are not ours when nothing is being picked
h = make(points=base)
check(h.mode.gauge_toggle() is False, "idle: no toggle")

# moving a crossing: it starts at its tangent, and has to be turned again
h = make(points=base)
h.doc.load_line.grid_tangents[1] = replace(h.doc.load_line.grid_tangents[1], slope_mA_per_V=0.4)
tool = h.mode.grid_tool
tool.start_move(1)
check(abs(tool.gauge().theta - gg.theta_of(cal, 0.4)) < 1e-9, "the gauge starts at the stored tangent")
click_raw(h, 170.0)
check(h.status[-1] == gt.TURN_FIRST and tool.state is gt.GridState.MOVING, "moving without turning is refused")
check(h.doc.load_line.grid_tangents[1].plate_V == 150.0 and h.doc.load_line.grid_tangents[1].slope_mA_per_V == 0.4,
      "and nothing changed")
tool.rotate(5.0)
click_raw(h, 160.0)
moved = h.doc.load_line.grid_tangents[1]
expected = gg.slope_of(cal, gg.theta_of(cal, 0.4) - 5.0)
check(abs(moved.slope_mA_per_V - expected) < 1e-9 and abs(moved.plate_V - 160.0) < 1e-9, "turned: the new tangent")
tool.start_move(0)
check(abs(tool.gauge().theta - gg.theta_of(cal, 0.25)) < 1e-9, "each starts at its own tangent")
tool.cancel()


check.finish()
