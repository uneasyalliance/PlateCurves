"""Tests of marking, moving, adding and removing grid voltage crossings (pcg/grid_tool.py) through the Load Line
mode, with a fake host, view, popup and panel. The screen is the image, unzoomed (1 pixel = 1 image pixel)."""
import types

from qt_stubs import PF, FakeImage  # noqa: F401  (installs the fake PySide6)

from helpers import Checks

import pcg.grid_tool as gt
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.load_line_model import BiasPoint, GridPoint, LoadLine
from pcg.mode_id import ModeId
from pcg.modes import mode_for

check = Checks()
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)  # 0.2 pixel per V, 0.65 per mA


class Rect:
    def __init__(self, width): self.w = width
    def width(self): return self.w
    def sceneBoundingRect(self): return self


class Panel:
    def __init__(self, on_cancel, on_done):
        self.on_cancel, self.on_done, self.shown, self.count = on_cancel, on_done, False, None

    def show_panel(self, count): self.shown, self.count = True, count
    def hide_panel(self): self.shown = False
    def set_count(self, count): self.count = count


def at(volts):
    """The screen position of the load line (Ra = 2 k, B+ = 300 V) at this plate voltage."""
    return cal.to_image(volts=volts, ma=(300.0 - volts) / 2.0)


def make(points=(), labels_shown=False, bias=None):
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
    line.grid_points = [GridPoint(grid_V=g, plate_V=v, plate_mA=(300.0 - v) / 2.0) for g, v in points]
    line.grid_labels_shown = labels_shown
    line.bias_point = bias
    h = types.SimpleNamespace(doc=Document(axes=cal, load_line=line), image=FakeImage(450, 450), status=[], log=[])
    h.image_item = Rect(0)
    h.view = types.SimpleNamespace(
        set_picking=lambda on, small_cursor=False: h.log.append(("picking", on, small_cursor)),
        viewport_point=lambda x, y: (x, y), viewport_point_of_global=lambda pos: pos,
        scene_point_of_global=lambda pos: pos, global_point=lambda x, y: (x, y),
        visible_scene_rect=lambda: Rect(40.0),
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

    def make_panel(on_cancel, on_done):
        h.panels.append(Panel(on_cancel, on_done))
        return h.panels[-1]

    h.mode.grid_tool._make_panel = make_panel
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


def click(h, volts):
    h.mode.on_click(PF(*at(volts)))


def grid(h):
    return [(p.grid_V, round(p.plate_V, 3)) for p in h.doc.load_line.grid_points]


# ---- marking: start
h = make(points=[(0.0, 80.0)], labels_shown=True)
tool = h.mode.grid_tool
check(h.mode.menu_state().mark_grid and not h.mode.menu_state().busy, "idle menu state")
h.mode.mark_grid_voltages()
check(tool.state is gt.GridState.MARKING and tool.active and tool.busy, "marking")
check(h.doc.load_line.grid_points == [], "the session starts empty")
check(("picking", True, True) in h.log and h.panels[0].shown and h.panels[0].count == 0, "cross-hair and panel")
check(h.status[-1] == gt.MARK_PROMPT, "prompt")
left = cal.to_image(volts=100.0, ma=100.0)  # the visible part starts where the line leaves the plot at the top
check(any(e[0] == "zoom" and e[3] == gt.AUTO_ZOOM and abs(e[1] - left[0]) < 0.2 for e in h.log), f"zoom {h.log}")
state = h.mode.menu_state()
check(state.busy and state.marking_grid and not state.mark_grid and not state.close, "busy menu state")
check(h.mode.bias_hidden() and h.mode.grid_labels_forced(), "bias hidden, labels forced")
check(not h.mode.can_save_as() and not h.mode.can_edit_labels(), "no saving or label moving")
check(h.mode.context_menu_entries(at(200.0)) == [], "no right-click menu")
check(h.mode.hover(PF(*at(200.0))) is None, "no tooltips")
h.mode.mark_grid_voltages()  # again: nothing
check(len(h.panels) == 1 and h.mode.grid_tool._saved == ([GridPoint(0.0, 80.0, 110.0)], True), "saved the old points")

# ---- marking: clicks
answers[:] = [(-1.0, False), (-2.0, False), (-3.5, False)]
asked.clear()
click(h, 150.0)
click(h, 200.0)
check(grid(h) == [(-1.0, 150.0), (-2.0, 200.0)] and h.panels[0].count == 2, f"two points {grid(h)}")
check(asked[0][0] == "" and asked[1][0] == "", "no suggestion for the first two")
check(asked[0][2] == gt.DONE_BUTTON and asked[0][5] == "Grid Voltage", "the Done button")
check(asked[0][4] == 24 and asked[0][3] == cal.to_image(volts=150.0, ma=75.0), "popup near the point")
shifts = [e for e in h.log if e[0] == "zoom"]
check(len(shifts) == 3, "the view moves after each point")
x, y = cal.to_image(volts=150.0, ma=75.0)
check(abs(shifts[1][1] - (x + 0.25 * 40.0)) < 0.2, f"point a quarter in from the left: {shifts[1]}")
click(h, 250.0)
check(asked[2][0] == "-3", f"the step is continued: {asked[2][0]!r}")
check(grid(h)[-1] == (-3.5, 250.0), "the typed value, not the suggestion")
check(probes[2][-1.5] == "Must be below -2 V." and probes[2][-5.0] is None, f"popup warnings {probes[2]}")
check(probes[0][1.0] is None and probes[1][-1.0] == "Must be below -1 V.", "first point free, then below the last")

# refused clicks: left of the last point, too close to it; a cancelled popup
n = len(asked)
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
check(h.committed[-1] == "Grid voltages marked: 4 points.", h.committed)
check(h.doc.load_line.grid_labels_shown is False, "labels hidden when marking ends")
check(not h.panels[0].shown and h.log[-2:] == ["fit", "menus"] or "fit" in h.log, "panel gone, view back")
check(("picking", False, False) in h.log, "pointer back")
check(h.doc.modified and not h.mode.menu_state().busy, "modified, menus back")

# ---- Done with the button/Enter/menu; Enter and Esc
h = make(points=[(0.0, 80.0)], labels_shown=True)
tool = h.mode.grid_tool
check(h.mode.handle_enter() is False and h.mode.handle_escape() is False, "nothing to end")
h.mode.mark_grid_voltages()
answers[:] = [(-1.0, False)]
click(h, 150.0)
check(h.mode.handle_enter() is True and tool.state is gt.GridState.IDLE, "Enter keeps the points")
check(grid(h) == [(-1.0, 150.0)] and h.committed[-1] == "Grid voltages marked: 1 point.", "one point")

# ---- Cancel: Esc, the panel's button, the menu
for how in ("escape", "panel", "menu"):
    h = make(points=[(0.0, 80.0)], labels_shown=True)
    tool = h.mode.grid_tool
    h.mode.mark_grid_voltages()
    answers[:] = [(-1.0, False)]
    click(h, 150.0)
    if how == "escape":
        check(h.mode.handle_escape() is True, "escape used")
    elif how == "panel":
        h.panels[0].on_cancel()
    else:
        h.mode.cancel_marking_grid()
    check(grid(h) == [(0.0, 80.0)] and h.doc.load_line.grid_labels_shown is True, f"{how}: the earlier points are back")
    check(h.status[-1] == "Grid voltage marking cancelled." and not h.committed and tool.state is gt.GridState.IDLE,
          f"{how}: cancelled quietly {h.status[-1]!r}")
    check(not h.doc.modified, f"{how}: the document is unchanged")

# Done with nothing marked keeps the earlier points
h = make(points=[(0.0, 80.0)])
h.mode.mark_grid_voltages()
h.panels[0].on_done()
check(grid(h) == [(0.0, 80.0)] and h.status[-1] == "No grid voltages marked; the earlier ones are kept.", "no picks")
check(not h.committed, "nothing committed")

# the session is dropped quietly when the mode is left or the window closes
h = make(points=[(0.0, 80.0)])
h.mode.mark_grid_voltages()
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
check(tick_texts == ["Move this grid point", "Remove this grid point"], f"tick menu {tick_texts}")
tick[0].slot()
check(tool.state is gt.GridState.MOVING and h.status[-1] == gt.MOVE_PROMPT and h.mode.menu_state().busy, "moving")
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
check(grid(h) == [(0.0, 100.0), (-2.0, 170.0), (-4.0, 200.0)], f"moved {grid(h)}")
check(h.committed == ["Grid point moved."] and tool.state is gt.GridState.IDLE, "move finished")
check("fit" not in h.log and not any(e[0] == "zoom" for e in h.log if isinstance(e, tuple)), "no zooming back")
check(h.doc.load_line.grid_points[1].plate_mA == (300.0 - 170.0) / 2.0, "on the line")
check(h.mode.handle_escape() is False, "nothing left to cancel")

h = make(points=base)
h.mode.grid_tool.start_move(0)
check(h.mode.handle_escape() is True and grid(h) == [(0.0, 100.0), (-2.0, 150.0), (-4.0, 200.0)], "Esc while moving")
check(not h.committed and h.mode.grid_tool.state is gt.GridState.IDLE, "nothing changed")
check(h.status[-1] == "Grid voltage marking cancelled.", "cancelled")
h.mode.grid_tool.start_move(7)
check(h.mode.grid_tool.state is gt.GridState.IDLE, "no such point")
h.mode.grid_tool.start_move(0)
h.mode.grid_tool.start_marking()  # not while moving
check(h.mode.grid_tool.state is gt.GridState.MOVING, "one session at a time")
h.mode.grid_tool.reset()

# ---- removing points
h = make(points=base, labels_shown=True)
h.mode.context_menu_entries(at(150.0))[1].slot()
check(grid(h) == [(0.0, 100.0), (-4.0, 200.0)] and h.committed[-1] == "Grid point removed.", "removed one")
h.mode.grid_tool.remove_point(5)
check(len(h.committed) == 1, "no such point")
h.mode.grid_tool.remove_point(0)
check(h.doc.load_line.grid_labels_shown is True, "labels flag stays while points remain")
h.mode.grid_tool.remove_point(0)
check(grid(h) == [] and h.doc.load_line.grid_labels_shown is False, "none left: the flag is reset")

# ---- the preview tick follows the snap point while a crossing is picked
h = make(points=base)
tool = h.mode.grid_tool
check(h.mode.grid_preview() is None, "no preview when idle")
h.mode.hover(PF(*at(120.0)))
check(h.mode.grid_preview() is None, "still none: nothing is being picked")
tool.start_move(1)
redraws = h.redraws
h.mode.hover(PF(*at(170.0)))
preview = h.mode.grid_preview()
check(preview is not None and abs(preview.plate_V - 170.0) < 0.01, f"preview {preview}")
h.mode.hover(PF(*at(170.0)))
check(h.redraws == redraws + 1, "redrawn only when the preview changes")
h.mode.pointer_left_viewport()
check(h.mode.grid_preview() is None, "the preview goes with the pointer")
h.mode.hover(PF(*at(170.0)))
tool.cancel()
check(h.mode.grid_preview() is None, "the preview goes with the session")
h = make(points=[])
entries = [e.text for e in h.mode.context_menu_entries(at(125.0))]
check("Mark grid voltages..." in entries and "Add grid point here" not in entries, f"no points yet: {entries}")
[e for e in h.mode.context_menu_entries(at(125.0)) if e.text == "Mark grid voltages..."][0].slot()
check(h.mode.grid_tool.state is gt.GridState.MARKING, "the menu item starts marking")

# ---- adding a point
h = make(points=base)
tool = h.mode.grid_tool
on_line = at(125.0)
entries = h.mode.context_menu_entries(on_line)
check("Add grid point here" in [e.text for e in entries], "the load line menu offers it")
answers[:] = [(-1.0, False)]
asked.clear()
seen = []
fake = gt.ask_numbers_or_extra


def watching(**kw):
    seen.append((tool.state, h.mode.bias_hidden(), h.mode.grid_labels_forced()))
    return fake(**kw)


gt.ask_numbers_or_extra = watching
[e for e in entries if e.text == "Add grid point here"][0].slot()
gt.ask_numbers_or_extra = fake
check(seen == [(gt.GridState.ADDING, True, True)], f"during the popup {seen}")
check(grid(h) == [(0.0, 100.0), (-1.0, 125.0), (-2.0, 150.0), (-4.0, 200.0)], f"added in place {grid(h)}")
check(asked[0][0] == "" and asked[0][2] is None and h.committed[-1] == "Grid point added.", "empty box, no Done button")
check(probes[-1][-5.0] == "Must be between 0 V and -2 V." and probes[-1][-1.0] is None, f"range {probes[-1]}")
check(tool.state is gt.GridState.IDLE, "back to idle")
answers[:] = [None]
n = len(h.committed)
tool.add_point_at(at(260.0))
check(len(h.committed) == n and len(grid(h)) == 4, "a cancelled popup adds nothing")
tool.add_point_at(at(150.0))
check(h.status[-1] == gt.SAME_PLACE, "same place")
tool.add_point_at(at(152.0))
check(h.status[-1] == gt.TOO_CLOSE, "too close")
tool.start_move(1)
tool.add_point_at(at(260.0))
check(len(grid(h)) == 4, "not while moving")
tool.reset()

# ---- ticks and the bias point: who gets the right-click
bias = BiasPoint(plate_V=150.0, plate_mA=75.0)
h = make(points=base, bias=bias)
tool = h.mode.grid_tool
both = h.mode.context_menu_entries(at(150.0))
check([e.text if e else None for e in both] == [
    "Remove bias point", None, "Move this grid point", "Remove this grid point"], f"both {both}")
tick_only = h.mode.context_menu_entries(at(100.0))
check([e.text for e in tick_only] == ["Move this grid point", "Remove this grid point"], "tick only")
bias_only = h.mode.context_menu_entries(at(125.0))
check("Remove bias point" not in [e.text for e in bias_only], "the bias point is elsewhere")
check(tool.nearest_point((at(150.0)[0] + 1, at(150.0)[1] + 1)) == 1, "near a tick")
check(tool.nearest_point((at(150.0)[0] + 12, at(150.0)[1])) is None, "far from every tick")
check(tool.nearest_point(at(104.0)) == 0 and tool.nearest_point(at(300.0)) is None, "nearest")
h.doc.load_line = None
check(tool.nearest_point(at(150.0)) is None, "no load line")

check.finish()
