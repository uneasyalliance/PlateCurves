"""Marking, moving, adding and removing the grid voltage crossings of the load line. It belongs to `LoadLineMode`,
which checks that the commands are allowed. The rules (which grid voltages a place may have) are in `grid_rules`.

`GridTool(host, line_tool)`: the host (the main window) is the parent of the popups and provides `doc`, `view`,
`commit(message=)`, `show_message(text)`, `redraw_overlays()` and `update_menus()`. The view tells where scene points
are (`viewport_point(x, y)`, `global_point(x, y)`) and shows the standard arrow while picking (`set_picking(on=,
arrow_cursor=)`): the tool draws a tick at the snap point instead (`preview`). The view is never zoomed or moved by
the tool. The LoadLineTool turns a viewport position into the nearest point of the load line (`snapped`).

Marking (a session): the points so far are replaced by the new ones, picked from left to right; Done keeps them, Cancel
puts the earlier ones back. Moving one point is a session of a single click. Positions given to the tool are viewport
pixels, (x, y). While a session runs (`active`) the bias dot is hidden and the grid labels are shown."""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from enum import Enum
from typing import TYPE_CHECKING, Protocol

from . import grid_rules as rules
from .aliases import Point
from .dialogs import ask_numbers_or_extra
from .grid_panel import GridPanel
from .load_line_model import BiasPoint, GridPoint
from .load_line_tool import LoadLineTool
from .style import GRID_HIT_PIXELS, GRID_POPUP_CLEARANCE, GRID_TICK_LENGTH

if TYPE_CHECKING:
    from .main_window import MainWindow

POPUP_TITLE = "Grid Voltage"
VOLTAGE_FIELD = "Grid voltage (V):"
DONE_BUTTON = "Done selecting grid crossings"
MARK_PROMPT = "Click where the load line crosses each grid voltage curve, from left to right. Esc cancels."
MOVE_PROMPT = "Click the new place for the grid point. Esc cancels."
RIGHT_OF_LAST = "Pick to the right of the last grid point."
TOO_CLOSE = "Too close to the next grid point."
BETWEEN_NEIGHBOURS = "A grid point can only move between its neighbours."
SAME_PLACE = "There is already a grid point there."


class Panel(Protocol):
    def show_panel(self, count: int) -> None: ...

    def hide_panel(self) -> None: ...

    def set_count(self, count: int) -> None: ...


class GridState(Enum):
    IDLE = "idle"
    MARKING = "marking"  # picking the crossings one after the other
    MOVING = "moving"  # waiting for the click that gives a point its new place
    ADDING = "adding"  # the popup for a point added from the right-click menu is open


class GridTool:
    def __init__(
            self,
            host: MainWindow,
            line_tool: LoadLineTool,
            make_panel: Callable[[Callable[[], None], Callable[[], None]], Panel] | None = None) -> None:
        self.host = host
        self.line_tool = line_tool
        self.state = GridState.IDLE
        self._make_panel = make_panel or self._qt_panel
        self._panel: Panel | None = None
        self._saved: tuple[list[GridPoint], bool] | None = None  # the points and flag from before a marking session
        self._moving = 0  # the index of the point being moved
        self.preview: BiasPoint | None = None  # where the crossing being picked would go (a tick is drawn there)

    def _qt_panel(self, on_cancel: Callable[[], None], on_done: Callable[[], None]) -> Panel:
        return GridPanel(self.host.view, on_cancel=on_cancel, on_done=on_done)

    @property
    def active(self) -> bool:
        """A marking or moving session is running: most commands are off, and clicks belong to the tool."""
        return self.state in (GridState.MARKING, GridState.MOVING)

    @property
    def busy(self) -> bool:
        """Something is going on with the grid points that wants the bias dot hidden and the labels shown."""
        return self.state is not GridState.IDLE

    # ---- helpers
    def _points(self) -> list[GridPoint]:
        line = self.host.doc.load_line
        assert line is not None
        return line.grid_points

    def _screen(self, plate_V: float, plate_mA: float) -> Point:
        axes = self.host.doc.axes
        assert axes is not None
        return self.host.view.viewport_point(*axes.to_image(volts=plate_V, ma=plate_mA))

    def _crowded(self, plate_V: float, plate_mA: float, others: list[GridPoint]) -> bool:
        """True if a point here would be closer than a tick's length (on the screen) to one of `others`."""
        here = self._screen(plate_V, plate_mA)
        for other in others:
            x, y = self._screen(other.plate_V, other.plate_mA)
            if math.hypot(x - here[0], y - here[1]) < GRID_TICK_LENGTH:
                return True

        return False

    def nearest_point(self, here: Point) -> int | None:
        """The index of the grid point whose tick is within GRID_HIT_PIXELS of the viewport position `here`
        (the nearest one), if any."""
        if self.host.doc.load_line is None or self.host.doc.axes is None:
            return None

        best: tuple[float, int] | None = None
        for index, point in enumerate(self._points()):
            x, y = self._screen(point.plate_V, point.plate_mA)
            distance = math.hypot(x - here[0], y - here[1])
            if distance <= GRID_HIT_PIXELS and (best is None or distance < best[0]):
                best = (distance, index)

        return None if best is None else best[1]

    # ---- marking
    def start_marking(self) -> None:
        """Mark grid voltages...: take clicks (the view stays as it is) until Done or Cancel."""
        doc = self.host.doc
        line = doc.load_line
        if line is None or doc.axes is None or line.visible_part(doc.axes) is None or self.state is not GridState.IDLE:
            return

        self._saved = (list(line.grid_points), line.grid_labels_shown)
        line.grid_points = []
        self.state = GridState.MARKING
        self.host.view.set_picking(on=True, arrow_cursor=True)
        if self._panel is None:
            self._panel = self._make_panel(self.cancel, self.finish)
        self._panel.show_panel(0)
        self.host.show_message(MARK_PROMPT)
        self.host.redraw_overlays()
        self.host.update_menus()

    def on_click(self, here: Point) -> None:
        """A click at viewport position `here` while a session runs."""
        if self.state is GridState.MARKING:
            self._mark(here)
        elif self.state is GridState.MOVING:
            self._move_to(here)

    def on_hover(self, here: Point) -> None:
        """The pointer moved while a crossing is being picked: show where it would go."""
        self._set_preview(self.line_tool.snapped(here) if self.active else None)

    def pointer_left(self) -> None:
        """The pointer left the view: the preview tick goes."""
        self._set_preview(None)

    def _set_preview(self, preview: BiasPoint | None) -> None:
        if preview != self.preview:
            self.preview = preview
            self.host.redraw_overlays()

    def _mark(self, here: Point) -> None:
        point = self.line_tool.snapped(here)
        if point is None:
            return

        points = self._points()
        if points and point.plate_V <= points[-1].plate_V:
            self.host.show_message(RIGHT_OF_LAST)
            return

        if points and self._crowded(point.plate_V, point.plate_mA, points[-1:]):
            self.host.show_message(TOO_CLOSE)
            return

        suggested = rules.suggested_grid_V(points)
        answer = self._ask(
                plate=point,
                points=points,
                default="" if suggested is None else f"{suggested:g}",
                extra_button=DONE_BUTTON)
        if answer is None:
            return  # the click is dropped

        grid_V, done = answer
        new = GridPoint(grid_V=grid_V, plate_V=point.plate_V, plate_mA=point.plate_mA)
        points.append(new)
        self.host.redraw_overlays()
        if self._panel is not None:
            self._panel.set_count(len(points))

        if done:
            self.finish()

    def _ask(
            self,
            plate: BiasPoint,
            points: list[GridPoint],
            default: str,
            extra_button: str | None) -> tuple[float, bool] | None:
        """The popup for the grid voltage of the point at `plate`, up and to the right of it. Returns
        (grid voltage, True if the extra button was used), or None if cancelled."""
        axes = self.host.doc.axes
        assert axes is not None
        x, y = axes.to_image(volts=plate.plate_V, ma=plate.plate_mA)
        answer = ask_numbers_or_extra(
                parent=self.host,
                title=POPUP_TITLE,
                fields=[(VOLTAGE_FIELD, default)],
                near=self.host.view.global_point(x, y),
                clearance=GRID_POPUP_CLEARANCE,
                check=lambda values: rules.grid_problem(points=points, plate_V=plate.plate_V, grid_V=values[0]),
                extra_button=extra_button)
        if answer is None:
            return None

        return answer[0][0], answer[1]

    def finish(self) -> None:
        """Done (button, Enter or menu): keep the points marked. With none marked, the earlier ones stay."""
        if self.state is not GridState.MARKING:
            return

        line = self.host.doc.load_line
        assert line is not None
        if not line.grid_points:
            self.cancel(message="No grid voltages marked; the earlier ones are kept.")
            return

        count = len(line.grid_points)
        line.grid_labels_shown = False  # (the labels are shown while marking, hidden afterwards)
        self._end_session()
        self.host.commit(message=f"Grid voltages marked: {count} point{'' if count == 1 else 's'}.")

    def cancel(self, message: str = "Grid voltage marking cancelled.") -> None:
        """Cancel (button, Esc or menu): the points from before the session come back."""
        if not self.active:
            return

        self._restore()
        self._end_session()
        self.host.redraw_overlays()
        self.host.show_message(message)

    def _restore(self) -> None:
        line = self.host.doc.load_line
        if self.state is GridState.MARKING and self._saved is not None and line is not None:
            line.grid_points, line.grid_labels_shown = self._saved
        self._saved = None

    def _end_session(self) -> None:
        self.state = GridState.IDLE
        self.preview = None
        self._saved = None
        self.host.view.set_picking(on=False)
        if self._panel is not None:
            self._panel.hide_panel()
        self.host.update_menus()

    def reset(self) -> None:
        """Drop a session without touching the scene (called before the scene is cleared and when the mode is
        left or the window closes): the earlier points come back."""
        if self.state is GridState.IDLE:
            return

        self._restore()
        self.state = GridState.IDLE
        self.preview = None
        self._saved = None
        self.host.view.set_picking(on=False)
        if self._panel is not None:
            self._panel.hide_panel()

    def handle_escape(self) -> bool:
        if self.active:
            self.cancel()
            return True

        return False

    def handle_enter(self) -> bool:
        if self.state is GridState.MARKING:
            self.finish()
            return True

        return False

    # ---- one point at a time
    def start_move(self, index: int) -> None:
        """Move this grid point: wait for the click that gives it its new place (the view stays as it is)."""
        points = self._points()
        if self.state is not GridState.IDLE or not 0 <= index < len(points):
            return

        self._moving = index
        self.state = GridState.MOVING
        self.host.view.set_picking(on=True, arrow_cursor=True)
        self.host.show_message(MOVE_PROMPT)
        self.host.redraw_overlays()
        self.host.update_menus()

    def _move_to(self, here: Point) -> None:
        point = self.line_tool.snapped(here)
        if point is None:
            return

        points, index = self._points(), self._moving
        others = [other for i, other in enumerate(points) if i != index]
        if rules.same_place(points=points, plate_V=point.plate_V, skip=index):
            self.host.show_message(SAME_PLACE)
            return

        if rules.insert_index(points=points, plate_V=point.plate_V, skip=index) != index:
            self.host.show_message(BETWEEN_NEIGHBOURS)
            return

        if self._crowded(point.plate_V, point.plate_mA, others):
            self.host.show_message(TOO_CLOSE)
            return

        points[index] = replace(points[index], plate_V=point.plate_V, plate_mA=point.plate_mA)
        self._end_session()
        self.host.commit(message="Grid point moved.")

    def remove_point(self, index: int) -> None:
        line = self.host.doc.load_line
        if line is None or not 0 <= index < len(line.grid_points):
            return

        del line.grid_points[index]
        if not line.grid_points:
            line.grid_labels_shown = False
        self.host.commit(message="Grid point removed.")

    def add_point_at(self, here: Point) -> None:
        """Add grid point here: the popup (empty box) for the grid voltage of the point of the load line nearest to
        the viewport position `here`."""
        point = self.line_tool.snapped(here)
        if point is None or self.state is not GridState.IDLE:
            return

        points = self._points()
        if rules.same_place(points=points, plate_V=point.plate_V):
            self.host.show_message(SAME_PLACE)
            return

        if self._crowded(point.plate_V, point.plate_mA, points):
            self.host.show_message(TOO_CLOSE)
            return

        self.state = GridState.ADDING
        self.host.redraw_overlays()  # (the labels are shown, the bias dot hidden)
        answer = self._ask(
                plate=point,
                points=points,
                default="",
                extra_button=None)
        self.state = GridState.IDLE
        if answer is None:
            self.host.redraw_overlays()
            return

        line = self.host.doc.load_line
        assert line is not None
        line.grid_points = rules.with_point(
                points=points,
                point=GridPoint(grid_V=answer[0], plate_V=point.plate_V, plate_mA=point.plate_mA))
        self.host.commit(message="Grid point added.")
