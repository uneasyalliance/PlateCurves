#
#  grid_tool.py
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

"""Marking, moving, adding and removing the grid tangents of the load line. It belongs to `GraphMode`,
which checks that the commands are allowed. The rules (which grid voltages a place may have) are in `grid_rules`.

`GridTool(host, line_tool)`: the host (the main window) is the parent of the popups and provides `doc`, `view`,
`commit(message=)`, `show_status_message(text)`, `grid_panel` (the panel, bound by the tool), `redraw_overlays()` and
`update_menus()`. The view tells where scene points
are (`viewport_point(x, y)`, `global_point(x, y)`, `viewport_extent()`) and shows the standard arrow while picking
(`set_picking(on=, arrow_cursor=)`): the tool draws the tangent gauge instead (`gauge()`). The view is never zoomed or
moved by the tool. The LoadLineTool turns a viewport position into the nearest point of the load line (`_snapped`).

The tangent gauge: while a grid tangent is picked, a long line through the place where it would go (its center, the
pin) is turned to lie along the plate curve. A mouse press on the view puts the pin at the nearest point of the load
line and dragging slides it (`_pin`); Space + scroll turns the line about the pin (`wheel`); the arrow keys and the
panel's step buttons (`step`) slide and turn it in small steps, and Shift makes them FAST steps. Plain pointer movement
changes nothing. Accepting (Enter or the panel's Accept: `accept`) puts the grid tangent at the pin; a click does not
accept. Every grid tangent is stored with its slope (`GridTangent.slope_mA_per_V`, from `gauge_geometry`), so it can't
be accepted until the angle was turned for that tangent; the angle is carried to the next tangent as the starting guess.
What keeps the gauge from being accepted (`problem`) is shown in the panel, and Accept is disabled meanwhile. In a
marking session the next pin starts a rough guess to the right of the last one (`MarkingSession.next_center`).

Marking (a session): the tangents so far are replaced by the new ones, picked from left to right; Done keeps them (and
places the gauge first if it was adjusted: moved or turned; an untouched one is only a guess and is dropped), Cancel
puts the earlier ones back (after a question, if the session has tangents of its own). Esc steps back one level: an
adjusted gauge returns to its first guess, then the last tangent placed becomes the gauge again, then the session is
cancelled. Moving one tangent, or adding one (from the right-click menu), is a one-accept session.
Positions given to the tool are viewport pixels, (x, y). While a session runs (`active`) the operating dot is hidden
and the grid labels are shown. A session is a `MarkingSession`, `AddingSession` or `AdjustingSession` (each a
`GridTangentSession`), made when it starts and dropped when it ends (`GridTool.session` is None in between), so nothing
of one is left for the next."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, ClassVar, NamedTuple, Protocol

from ...calc import gauge_geometry as gauge_math
from ...core import grid_rules as rules
from ... import strings as STR
from ...core.aliases import ImagePoint, ViewportPoint, ViewportVector
from ..dialogs import NumberField, ask_anyway, ask_numbers_or_extra, show_notice
from ..grid_panel import COMMAND_KEY, PanelSetup, StepHandler
from ...core.geometry import point_segment_distance
from ...calc.gauge_geometry import Gauge, StepKind
from ...core.grid_tangent import GridTangent
from ...core.line_with_tangents import LoadLineKind, LineWithTangents, line_with_tangents, lines_with_tangents
from ...core.constants import AUTO_ZOOM
from .load_line_tool import LoadLineTool
from ...calc.grid_geometry import tangent_direction, tangent_length
from ..style import GRID_HIT_PIXELS, GRID_POPUP_CLEARANCE

if TYPE_CHECKING:
    from ..main_window import MainWindow

GAUGE_FRACTION = 0.28  # the gauge is this much of the view's shorter side long ...
GAUGE_LEAST = 84.0  # ... but at least this many screen pixels
STEP_PIXELS = 0.5  # one step: screen pixels along the load line for a slide, and at the line's ends for a turn
FAST = 10  # Shift: this many steps at once
WHEEL_DEGREES = 0.25  # one notch of the wheel turns the gauge this much (FAST times as much with Shift)
FIRST_GUESS = 0.05  # the first pin of a marking session starts this far along the visible load line (fraction) ...
FIRST_GAP = 0.075  # ... the second this much (fraction of the visible line) to the right of the first ...
GAP_SHRINK = 0.9  # ... and each later one this many times the last gap to the right of the last (curves bunch up)
GRID_MIN_SPACING = 1  # screen pixels: no two tangents nearer than this on the load line
MIN_GAP_PIXELS = 11.0  # but a tangent placed for the user is never nearer than this to the last (screen pixels)


class Panel(Protocol):
    def show_panel(self, setup: PanelSetup) -> None: ...

    def hide_panel(self) -> None: ...

    def set_tangent_count(self, tangent_count: int) -> None: ...

    def set_done_button(self, enabled: bool, hint: str) -> None: ...


class GridAnswer(NamedTuple):
    """What the grid voltage popup returns."""
    grid_V: float
    done: bool  # the extra button ("done selecting") was used, not OK


class SavedGridTangents(NamedTuple):
    """The grid tangents and label flag from before a marking session, put back by Cancel."""
    tangents: list[GridTangent]
    labels_shown: bool


class TangentHit(NamedTuple):
    """A grid tangent: on which line, and the tangent itself (the commands find it again by identity, so a hit that is
    out of date, after the tangent was replaced or removed, finds nothing)."""
    kind: LoadLineKind
    tangent: GridTangent


class NearestTangentHit(NamedTuple):
    """The grid tangent nearest to the pointer so far."""
    distance: float  # viewport pixels
    hit: TangentHit


class TangentLocation(NamedTuple):
    """A grid tangent found in its line."""
    line: LineWithTangents
    position: int  # its place in the line's list of tangents


def _position(tangents: list[GridTangent], tangent: GridTangent) -> int | None:
    """The place of `tangent` in `tangents`: the very object, not one equal to it. None if it is not there."""
    return next((index for index, each in enumerate(tangents) if each is tangent), None)


@dataclass
class GridTangentSession(ABC):
    """A marking, adding or adjusting session: made when it starts and dropped when it ends, so nothing of one is left
    for the next. `GridTool.session` is None while none runs. The session knows what its kind does (placing the
    tangent, Esc, Cancel, Done) and the tool does the rest (the gauge, the popups, the panel, the host). This holds
    what the kinds share and answers as the simplest kind does; `MarkingSession`, `AddingSession` and
    `AdjustingSession` add their own state and flow. What the panel shows for a kind is its `panel_setup`."""

    panel_setup: ClassVar[PanelSetup]
    tool: GridTool  # the tool that runs it
    target: LineWithTangents  # the line the session works on (the DC or the AC load line)
    center: float | None = None  # plate voltage where the grid tangent would go (grid tangent gauge center)
    theta: float | None = None  # the grid tangent gauge's picture angle (None: at right angles to the load line)
    adjusted: bool = False  # the gauge was turned for the grid tangent being picked

    def tangents(self) -> list[GridTangent]:
        """The tangents of the line the session works on (the list itself)."""
        return self.target.tangents()

    def viewport_point(self, plate_V: float) -> ViewportPoint:
        """Where the point of the line the session works on at plate voltage `plate_V` is in the viewport (pixels)."""
        axes = self.tool.host.doc.axes
        assert axes is not None
        at = axes.to_image(self.target.point_at(plate_V))
        return self.tool.host.view.viewport_point(at)

    def crowded(self, plate_V: float, others: list[GridTangent]) -> bool:
        """True if a tangent at `plate_V` would be closer than GRID_MIN_SPACING (on the screen) to one of `others`."""
        here = self.viewport_point(plate_V)
        for other in others:
            if here.vector_to(self.viewport_point(other.plate_V)).length < GRID_MIN_SPACING:
                return True

        return False

    @abstractmethod
    def position_problem(self, tangents: list[GridTangent], plate_V: float) -> str | None:
        """What is wrong with putting the gauge at `plate_V` among `tangents` (the text for the popup), or
        None if the place is fine."""

    def touched(self) -> bool:
        """True if the gauge was adjusted. Done places such a gauge; an untouched one is only a first guess."""
        return self.adjusted

    def _adjust_warning(self) -> str | None:
        """The warning for a gauge that was not adjusted, or None if it was."""
        return None if self.adjusted else STR.GRID_WARN_NOT_TURNED

    def center_set_by_user(self) -> None:
        """The user moved the pin (not the tool): the kinds that care about that note it."""

    def restore(self) -> None:
        """Put back what the session took away when it started (nothing, for most kinds)."""

    def accept(self, finish: bool = False) -> None:
        """Accept (Enter or the panel's button): the grid tangent goes where the pin is. A wrong place gets a popup
        (nothing is stored); a gauge that was not adjusted gets a question. With `finish` (Done with an adjusted
        gauge) the marking session ends after the tangent is placed."""
        host = self.tool.host
        problem = self.tool.position_problem()
        if problem is not None:
            show_notice(parent=host, title=STR.GRID_POPUP_TITLE, message=problem)
            host.view.focus_view()
            return

        warning = self._adjust_warning()
        if warning is not None:
            anyway = ask_anyway(
                    parent=host,
                    title=STR.GRID_POPUP_TITLE,
                    message=warning,
                    anyway=STR.GRID_ACCEPT_ANYWAY,
                    keep=STR.GRID_KEEP_ADJUSTING)
            host.view.focus_view()
            if not anyway:
                return

        self._place(finish=finish)

    @abstractmethod
    def _place(self, finish: bool) -> None:
        """The checks of `accept` passed: store the tangent at the pin (ask its grid voltage first, if it has none)
        and end or go on. `finish` is only for marking."""

    def escape(self) -> None:
        """Esc: the session is cancelled (marking steps back one level first)."""
        self.tool.cancel()

    def request_cancel(self) -> None:
        """Cancel asked for by the user: the tangents from before the session come back."""
        self.tool.cancel()

    def enter(self, finish: bool) -> None:
        """Enter accepts the gauge (Ctrl/Cmd + Enter, `finish`, is Done, which only marking has)."""
        self.accept()

    def finish(self) -> None:
        """Done: only marking has it."""

    def can_finish(self) -> bool:
        """True if Done is possible (only marking has it)."""
        return False

    def can_cancel(self) -> bool:
        """True if the menu has Cancel for this session (only marking: the others have the panel's)."""
        return False

    def refresh_done(self) -> None:
        """Tell the panel (and the menus, if it changed) whether Done is possible (only marking has it)."""

    def hide_dc_for_ac(self, was_empty: bool) -> None:
        """The first AC tangents are defined (`was_empty`: the line had none before the session): the DC tangents (and
        the interpolated one) are hidden from now on. The user can show them again in the visibility popup."""
        line = self.tool.host.doc.load_line
        if line is None or self.target.kind is not LoadLineKind.AC:
            return

        if was_empty and self.target.tangents() and line.tangents.marked:
            line.tangents.visible = False
            line.interpolated_tangent_visible = False


@dataclass(kw_only=True)
class MarkingSession(GridTangentSession):
    """Marking the grid tangents one after the other: Done keeps them, Cancel puts the earlier ones back."""

    panel_setup = PanelSetup(
            help=STR.GRID_PANEL_HELP_MARK,
            note=STR.GRID_PANEL_NOTE_MARK.format(key=COMMAND_KEY),
            marking=True)
    saved: SavedGridTangents  # the tangents and label flag from before, put back by Cancel
    moved: bool = False  # the pin was moved since the gauge appeared (marking asks for this as well as the turn)
    taken_back: str | None = None  # the grid voltage of a tangent taken back, the popup's first text
    done_shown: bool | None = None  # whether the panel's Done is enabled now (to update the menus only on a change)

    @property
    def _was_empty(self) -> bool:
        """The target had no tangents when the session began."""
        return not self.saved.tangents

    def position_problem(self, tangents: list[GridTangent], plate_V: float) -> str | None:
        if tangents and plate_V <= tangents[-1].plate_V:
            return STR.GRID_RIGHT_OF_LAST

        if tangents and self.crowded(plate_V=plate_V, others=tangents[-1:]):
            return STR.GRID_TOO_CLOSE

        return None

    def touched(self) -> bool:
        """True if the gauge was moved or turned."""
        return self.moved or self.adjusted

    def _adjust_warning(self) -> str | None:
        """The warning for a gauge that was not moved and turned, or None if it was."""
        if not self.moved and not self.adjusted:
            return STR.GRID_WARN_NEITHER

        if not self.moved:
            return STR.GRID_WARN_NOT_MOVED

        return None if self.adjusted else STR.GRID_WARN_NOT_TURNED

    def center_set_by_user(self) -> None:
        self.moved = True

    def restore(self) -> None:
        """The line gets back the tangents and label flag it had before the session."""
        self.target.set_tangents(self.saved.tangents)
        self.target.set_labels_visible(self.saved.labels_shown)

    def next_center(self) -> float | None:
        """Where the pin of the next grid tangent starts: FIRST_GUESS along the visible load line for the first; for
        later ones to the right of the last, FIRST_GAP of the line (one point so far) or GAP_SHRINK times the last gap
        (two or more: plate curves bunch up toward the right), at least MIN_GAP_PIXELS away, and not beyond the right
        end."""
        axes = self.tool.host.doc.axes
        line = self.target
        if axes is None:
            return self.center

        low = line.volts_at_fraction(axes=axes, fraction=0.0)
        high = line.volts_at_fraction(axes=axes, fraction=1.0)
        if low is None or high is None or high <= low:
            return self.center

        tangents = self.tangents()
        if not tangents:
            return line.volts_at_fraction(axes=axes, fraction=FIRST_GUESS)

        last = tangents[-1].plate_V
        if len(tangents) >= 2:
            gap = (last - tangents[-2].plate_V) * GAP_SHRINK
        else:
            gap = (high - low) * FIRST_GAP

        pixels_per_volt = self.viewport_point(low).vector_to(self.viewport_point(high)).length / (high - low)
        if pixels_per_volt > 0:
            gap = max(gap, MIN_GAP_PIXELS / pixels_per_volt)

        return min(last + gap, high)

    def _after_placing(self, show: bool = True) -> None:
        """The next crossing starts from this angle, but it is not stored for that one until adjusted. The view slides
        to the new gauge unless `show` is False (Done follows, and the view stays)."""
        self.theta = self.tool.current_theta()
        self.adjusted = False
        self.moved = False
        self.center = self.next_center()
        if show:
            self.tool.show_center()
        self.tool.update()

    def _place(self, finish: bool) -> None:
        """Ask for the grid voltage and store the tangent at the pin; with `finish` (Done with an adjusted gauge) the
        session ends after it."""
        tool = self.tool
        plate_V, slope = self.center, tool.slope()
        assert plate_V is not None and slope is not None
        tangents = self.tangents()

        suggested = rules.suggested_grid_V(tangents)
        default = ""
        if self.taken_back is not None:
            default = self.taken_back
        elif suggested is not None:
            default = f"{suggested:g}"

        extra_button = None
        if not finish and rules.can_finish(len(tangents) + 1):
            extra_button = STR.GRID_DONE_SELECTING

        answer = tool.ask_voltage(
                line=self.target,
                plate_V=plate_V,
                tangents=tangents,
                default=default,
                extra_button=extra_button)
        if answer is None:
            return  # the click is dropped

        grid_V, done = answer.grid_V, answer.done or finish
        self.taken_back = None
        new = GridTangent(
                grid_V=grid_V,
                plate_V=plate_V,
                slope_mA_per_V=slope)
        tangents.append(new)
        self._after_placing(show=not done)
        tool.host.redraw_overlays()
        if tool.panel is not None:
            tool.panel.set_tangent_count(len(tangents))

        tool.host.update_menus()
        if done:
            self.finish()
            if tool.session is self:  # (not finished: the question was answered "Continue adding")
                tool.show_center()

    def finish(self) -> None:
        """Done (button, Ctrl/Cmd + Enter or menu): keep the tangents marked. A gauge that was adjusted (moved or turned)
        is placed first, like Accept does it (the same checks and questions, and the grid voltage is asked for); an
        untouched one is dropped. It needs enough tangents, counting an adjusted gauge (below that, only Cancel ends
        marking); an operating point that is not between two of them gets a question. The view then zooms smoothly
        back to the whole image (for the DC and the AC load line alike)."""
        host, line = self.tool.host, self.target
        if not self.can_finish():
            host.show_status_message(STR.GRID_MSG_NEED_MORE)
            return

        if self.touched():
            self.accept(finish=True)  # (it comes back here, with the gauge placed and a new untouched one)
            return

        if len(line.tangents()) >= rules.MIN_TANGENTS and rules.misplaced(
                tangents=line.tangents(),
                operating_V=line.operating_V()) and not ask_anyway(
                parent=host,
                title=STR.GRID_POPUP_TITLE,
                message=STR.GRID_OPERATING_BETWEEN,
                anyway=STR.BTN_DONE,
                keep=STR.GRID_CONTINUE_ADDING):
            host.view.focus_view()
            return

        count = len(line.tangents())
        self.hide_dc_for_ac(self._was_empty)
        self.tool.end_session()
        host.commit(message=STR.GRID_MSG_MARKED.format(count=count))
        host.animate_to_fit()  # (the whole image again: the marking may have zoomed in)

    def request_cancel(self) -> None:
        """Cancel asked for by the user (the panel's button or the menu): the tangents from before the session come
        back, after a question if the session has tangents of its own."""
        if self.tangents():
            host = self.tool.host
            discard = ask_anyway(
                    parent=host,
                    title=STR.GRID_POPUP_TITLE,
                    message=STR.GRID_CANCEL_DISCARD_MESSAGE,
                    anyway=STR.GRID_CANCEL_DISCARD,
                    keep=STR.GRID_KEEP_MARKING)
            host.view.focus_view()
            if not discard:
                return

        self.tool.cancel()

    def can_finish(self) -> bool:
        """True with enough tangents for Done: the tangents placed, and the gauge if it was adjusted."""
        return rules.can_finish(len(self.tangents()) + (1 if self.touched() else 0))

    def can_cancel(self) -> bool:
        return True

    def enter(self, finish: bool) -> None:
        """Enter accepts the gauge; Ctrl/Cmd + Enter (`finish`) ends the session (Done)."""
        if finish:
            self.finish()
        else:
            self.accept()

    def refresh_done(self) -> None:
        """Tell the panel (and the menus, if it changed) whether Done is possible and what it will do with the gauge."""
        tool = self.tool
        if tool.panel is None:
            return

        enabled = self.can_finish()
        if not enabled:
            hint = STR.GRID_HINT_DONE_NEEDS
        else:
            hint = STR.GRID_HINT_DONE_PLACES if self.touched() else STR.GRID_HINT_DONE_SKIPS

        tool.panel.set_done_button(enabled=enabled, hint=hint)
        if enabled != self.done_shown:
            self.done_shown = enabled
            tool.host.update_menus()

    def escape(self) -> None:
        """Esc steps back one level at a time: an adjusted gauge goes back to its first place; then the last tangent
        placed turns back into the gauge; with none placed, the session is cancelled."""
        if self.touched():
            self._reset_to_guess()
            return

        if self.tangents():
            self._take_back_last()
            return

        self.tool.cancel()

    def _reset_to_guess(self) -> None:
        """The gauge goes back to where a new one would start: the first guess, at the previous tangent's angle."""
        tool = self.tool
        axes = tool.host.doc.axes
        assert axes is not None
        tangents = self.tangents()
        self.adjusted = False
        self.moved = False
        self.taken_back = None
        self.theta = gauge_math.theta_of(axes=axes, slope_ma_per_v=tangents[-1].slope_mA_per_V) if tangents else None
        self.center = self.next_center()
        tool.show_center()
        tool.update()
        tool.host.show_status_message(STR.GRID_MSG_GAUGE_RESET)

    def _take_back_last(self) -> None:
        """The last tangent placed in this session turns back into the gauge, adjusted, at its place and angle (its
        grid voltage is the popup's first text when it is accepted again)."""
        tool = self.tool
        axes = tool.host.doc.axes
        assert axes is not None
        last = self.tangents().pop()
        self.center = last.plate_V
        self.theta = gauge_math.theta_of(axes=axes, slope_ma_per_v=last.slope_mA_per_V)
        self.moved = True
        self.adjusted = True
        self.taken_back = f"{last.grid_V:g}"
        tool.show_center()
        if tool.panel is not None:
            tool.panel.set_tangent_count(len(self.tangents()))

        tool.update()
        tool.host.show_status_message(STR.GRID_MSG_TAKEN_BACK)


@dataclass
class AddingSession(GridTangentSession):
    """Waiting for the click that places one grid tangent, added from the right-click menu."""

    panel_setup = PanelSetup(help=STR.GRID_PANEL_HELP_ADD, note=STR.GRID_PANEL_NOTE, marking=False)

    def position_problem(self, tangents: list[GridTangent], plate_V: float) -> str | None:
        if rules.same_place(tangents=tangents, plate_V=plate_V):
            return STR.GRID_SAME_PLACE

        if self.crowded(plate_V=plate_V, others=tangents):
            return STR.GRID_TOO_CLOSE

        return None

    def _place(self, finish: bool) -> None:
        tool = self.tool
        plate_V, slope = self.center, tool.slope()
        assert plate_V is not None and slope is not None
        tangents = self.tangents()
        answer = tool.ask_voltage(
                line=self.target,
                plate_V=plate_V,
                tangents=tangents,
                default="",
                extra_button=None)
        if answer is None:
            return  # the click is dropped

        was_empty = not tangents
        self.target.set_tangents(rules.with_tangent(
                tangents=tangents,
                tangent=GridTangent(grid_V=answer.grid_V, plate_V=plate_V, slope_mA_per_V=slope)))
        self.hide_dc_for_ac(was_empty)
        tool.end_session()
        tool.host.commit(message=STR.GRID_MSG_ADDED)
        tool.host.animate_to_fit()


@dataclass(kw_only=True)
class AdjustingSession(GridTangentSession):
    """Waiting for the click that gives one grid tangent its new place and angle."""

    panel_setup = PanelSetup(help=STR.GRID_PANEL_HELP_ADJUST, note=STR.GRID_PANEL_NOTE, marking=False)
    adjusting: GridTangent  # the tangent being moved (as it is until the click replaces it)

    def _position(self, tangents: list[GridTangent]) -> int:
        """The place of the tangent being moved in `tangents`, those of the line (nothing changes them while the
        session runs)."""
        index = _position(tangents, self.adjusting)
        assert index is not None

        return index

    def position_problem(self, tangents: list[GridTangent], plate_V: float) -> str | None:
        index = self._position(tangents)
        if rules.same_place(tangents=tangents, plate_V=plate_V, skip=index):
            return STR.GRID_SAME_PLACE

        if rules.insert_index(tangents=tangents, plate_V=plate_V, skip=index) != index:
            return STR.GRID_BETWEEN_NEIGHBOURS

        if self.crowded(plate_V=plate_V, others=[other for i, other in enumerate(tangents) if i != index]):
            return STR.GRID_TOO_CLOSE

        return None

    def _place(self, finish: bool) -> None:
        tool = self.tool
        plate_V, slope = self.center, tool.slope()
        assert plate_V is not None and slope is not None
        tangents = self.tangents()
        tangents[self._position(tangents)] = replace(
                self.adjusting,
                plate_V=plate_V,
                slope_mA_per_V=slope)  # (a tangent fitted at the old place doesn't hold at the new one)
        tool.end_session()
        tool.host.commit(message=STR.GRID_MSG_ADJUSTED)
        tool.host.animate_to_fit()


class GridTool:
    """The grid tangents of the open graph's load lines: marking, adding, moving, editing and removing them.

    There is one per `GraphMode`, so one per opened graph: `MainWindow._set_mode(ModeId.GRAPH)` makes a new mode, and
    with it a new tool, each time a graph is imported or opened in a window, and the tool is dropped when that window
    opens another graph, closes its file or closes. During that time it runs any number of sessions, one at a time,
    each a `GridTangentSession` object that exists only while it runs (`session` is None between them) and that knows
    what its kind does with Accept, Esc, Cancel and Done; the tool forwards those commands to it and keeps the gauge
    and the helpers the sessions use. What needs no session (the tangent hit test, editing a voltage, removing a
    tangent) works without one. The panel is the window's own
    (`MainWindow.grid_panel`, made by the window when the first session needs it); the tool binds its buttons to
    itself when its first session starts."""

    def __init__(
            self,
            host: MainWindow,
            line_tool: LoadLineTool,
            make_panel: Callable[..., Panel] | None = None) -> None:
        self.host = host
        self._line_tool = line_tool
        self.session: GridTangentSession | None = None  # the session that runs (None: none)
        self._make_panel = make_panel or self._qt_panel
        self.panel: Panel | None = None

    def _qt_panel(
            self,
            on_cancel: Callable[[], None],
            on_done: Callable[[], None],
            on_accept: Callable[[], None],
            on_step: StepHandler) -> Panel:
        panel = self.host.grid_panel
        panel.bind(
                on_cancel=on_cancel,
                on_done=on_done,
                on_accept=on_accept,
                on_step=on_step)
        return panel

    @property
    def active(self) -> bool:
        """A marking, moving or adding session is running: most commands are off, and clicks belong to the tool."""
        return self.session is not None

    @property
    def marking(self) -> bool:
        """A marking session runs (not adding or moving one tangent)."""
        return isinstance(self.session, MarkingSession)

    # ---- helpers
    @property
    def _current(self) -> GridTangentSession:
        """The session that runs (for code that only runs during one)."""
        assert self.session is not None
        return self.session

    def _target(self) -> LineWithTangents:
        return self._current.target

    def line_of(self, kind: LoadLineKind) -> LineWithTangents | None:
        """The line of this kind that can have tangents now (None if there is none: no load line, or no AC load line)."""
        return line_with_tangents(line=self.host.doc.load_line, kind=kind)

    def locked(self, kind: LoadLineKind) -> bool:
        """True while the tangents of this kind of line can't be changed (see `LoadLine.dc_tangents_locked`)."""
        line = self.host.doc.load_line
        return kind is LoadLineKind.DC and line is not None and line.dc_tangents_locked()

    def hidden_kind(self) -> LoadLineKind | None:
        """While a session runs, the kind of line that is hidden (with its tangents and labels) so that the one being
        marked shows clearly: the other one. None when no session runs."""
        if self.session is None:
            return None

        return LoadLineKind.AC if self.session.target.kind is LoadLineKind.DC else LoadLineKind.DC

    def nearest_tangent(self, here: ViewportPoint) -> TangentHit | None:
        """The grid tangent (on either line) whose line (along its slope, `tangent_length` long in image pixels) is
        within GRID_HIT_PIXELS (screen) of the viewport position `here` (the nearest one), if any."""
        axes, image = self.host.doc.axes, self.host.image
        if axes is None or image is None:
            return None

        half = tangent_length(image.height()) / 2
        best: NearestTangentHit | None = None
        for line in lines_with_tangents(self.host.doc.load_line):
            if not line.tangents_visible() and self.session is None:
                continue  # hidden tangents are not there to point at (a session shows them)

            for tangent in line.tangents():
                center = axes.to_image(line.point_at(tangent.plate_V))
                direction = tangent_direction(axes=axes, slope_mA_per_V=tangent.slope_mA_per_V)
                view = self.host.view
                start = view.viewport_point(center.moved(vector=direction, factor=-half))
                end = view.viewport_point(center.moved(vector=direction, factor=half))
                distance = point_segment_distance(point=here, start=start, end=end)
                if distance <= GRID_HIT_PIXELS and (best is None or distance < best.distance):
                    best = NearestTangentHit(distance=distance, hit=TangentHit(kind=line.kind, tangent=tangent))

        if best is None:
            return None

        return best.hit

    def _locate(self, tangent: GridTangent, kind: LoadLineKind) -> TangentLocation | None:
        """The tangent in the line of this kind, if it can be changed now: None if the line is gone, a session runs
        (RI#11), the tangents are locked or the tangent is not there any more."""
        line = self.line_of(kind)
        if line is None or self.session is not None or self.locked(kind):
            return None

        position = _position(line.tangents(), tangent)
        if position is None:
            return None

        return TangentLocation(line=line, position=position)

    # ---- marking
    def start_marking(self, here: ViewportPoint | None = None, kind: LoadLineKind = LoadLineKind.DC) -> None:
        """Mark grid tangents...: take clicks until Done or Cancel. With `here` (the viewport position of the
        right-click that brought up the menu) the first pin starts at the nearest point of the line and the view zooms
        in on it; otherwise it starts at the first guess, which the view slides to the middle at its zoom. `kind` is
        the line the tangents are marked on."""
        doc = self.host.doc
        line = self.line_of(kind)
        if line is None or doc.axes is None or line.visible_part(doc.axes) is None:
            return

        if self.session is not None or self.locked(kind):
            return

        session = MarkingSession(
                tool=self,
                target=line,
                saved=SavedGridTangents(tangents=list(line.tangents()), labels_shown=line.labels_visible()))
        self.session = session
        line.set_tangents([])
        clicked = None if here is None else self._line_tool.snapped_on(line=line, here=here)
        if clicked is None:
            session.center = session.next_center()
            self.show_center()
        else:
            session.center = clicked
            session.moved = True  # (the user chose the place)
            self.show_center(AUTO_ZOOM)
        self._open_session()

    def _open_session(self) -> None:
        """What every start does once `session` is set: clicks place the pin, the panel shows, the screen is redrawn."""
        self.host.view.set_picking(on=True, arrow_cursor=True)
        self._show_panel()
        self._current.refresh_done()
        self.host.redraw_overlays()
        self.host.update_menus()

    def _show_panel(self) -> None:
        """Show the panel for the session just started (its `panel_setup`), making it the first time."""
        if self.panel is None:
            self.panel = self._make_panel(
                    self.request_cancel,
                    self.finish,
                    self._accept,
                    self._panel_step)
        self.panel.show_panel(self._current.panel_setup)
        self.host.view.focus_view()  # (a menu item or a popup may have left the keyboard somewhere else)

    def on_click(self, here: ViewportPoint) -> None:
        """A mouse press at viewport position `here` while a session runs: the pin goes to the nearest point of the
        load line."""
        self._pin(here)

    def on_drag(self, here: ViewportPoint) -> None:
        """The pointer moved with the button down: the pin follows it along the load line."""
        self._pin(here)

    def _pin(self, here: ViewportPoint) -> None:
        if self.active:
            self._set_center(self._line_tool.snapped_on(line=self._target(), here=here))

    def position_problem(self) -> str | None:
        """What is wrong with the place of the gauge now (the text for the popup), or None if the place is fine."""
        session = self.session
        if session is None or session.center is None:
            return None

        plate_V = session.center
        return session.position_problem(tangents=session.tangents(), plate_V=plate_V)

    def update(self) -> None:
        """The gauge changed: redraw, and tell the panel (and the menus) what Done can do."""
        self.host.redraw_overlays()
        if self.session is not None:
            self.session.refresh_done()

    def _touched(self) -> bool:
        """True if the gauge was adjusted: moved or turned (marking), turned (adding, moving). Done places such a
        gauge; an untouched one is only a first guess."""
        return self._current.touched()

    def _accept(self, finish: bool = False) -> None:
        """Accept (Enter or the panel's button) in the session that runs: the grid tangent goes where the pin is. With
        `finish` (Done with an adjusted gauge) the marking session ends after the tangent is placed."""
        if self.session is not None:
            self.session.accept(finish=finish)

    # ---- the tangent gauge
    def gauge(self) -> Gauge | None:
        """The gauge to draw (None when no crossing is being picked or the pointer has not been over the view yet)."""
        session = self.session
        if session is None:
            return None

        theta = self.current_theta()
        if session.center is None or theta is None:
            return None

        extent = self.host.view.viewport_extent()
        return Gauge(
                center_plate_V=session.center,
                theta=theta,
                length=gauge_math.gauge_length(view=extent, fraction=GAUGE_FRACTION, least=GAUGE_LEAST),
                adjusted=self._touched(),
                line=self._target().kind)

    def _line_direction(self) -> ViewportVector | None:
        """A unit vector along the visible load line on the screen, pointing to the right."""
        ends = self._line_tool.ends_on(self._target())
        if ends is None:
            return None

        along = ends.start.vector_to(ends.end)
        if along.length == 0.0:
            return None

        sign = 1.0
        if along.x < 0 or (along.x == 0 and along.y < 0):
            sign = -1.0

        return along.scaled(sign / along.length)

    def current_theta(self) -> float | None:
        if self._current.theta is not None:
            return self._current.theta

        direction = self._line_direction()
        if direction is None:
            return None

        return gauge_math.perpendicular(direction)

    def _center_in_viewport(self) -> ViewportPoint:
        center = self._current.center
        assert center is not None
        return self._current.viewport_point(center)

    def _set_center(self, center: float | None, by_user: bool = True) -> None:
        session = self._current
        if center is not None and center != session.center:
            session.center = center
            if by_user:
                session.center_set_by_user()
            self.update()

    def _set_theta(self, theta: float) -> None:
        """The user turned the gauge: that makes the angle one to store."""
        axes = self.host.doc.axes
        assert axes is not None
        theta = gauge_math.clamp(axes=axes, theta=theta)
        session = self._current
        changed = theta != session.theta or not session.adjusted
        session.adjusted = True
        session.theta = theta
        if changed:
            self.update()

    def _ensure_center(self) -> None:
        """A gauge to work on when the pointer has not been over the view: the middle of the visible load line."""
        ends = self._line_tool.ends_on(self._target())
        if self._current.center is None and ends is not None:
            middle = ends.middle
            self._set_center(center=self._line_tool.snapped_on(line=self._target(), here=middle), by_user=False)

    def _slide(self, pixels: float) -> None:
        """Move the center along the load line, `pixels` to the right on the screen (negative: to the left)."""
        direction = self._line_direction()
        self._ensure_center()
        if self._current.center is None or direction is None:
            return

        here = self._center_in_viewport().moved(vector=direction, factor=pixels)
        self._set_center(self._line_tool.snapped_on(line=self._target(), here=here))

    def _rotate(self, degrees_ccw: float) -> None:
        """Turn the gauge counterclockwise (on the screen) by this many degrees (negative: clockwise)."""
        self._ensure_center()
        theta = self.current_theta()
        if self._current.center is not None and theta is not None:
            self._set_theta(theta - degrees_ccw)

    def step(self, kind: StepKind, direction: int, fast: bool) -> bool:
        """One arrow key or panel button press: `kind` (direction +1 is to the right for a slide, counterclockwise for a
        turn); `fast` (Shift) makes it FAST steps. Returns False if no crossing is being picked."""
        if not self.active:
            return False

        times = FAST if fast else 1
        if kind is StepKind.SLIDE:
            self._slide(direction * times * STEP_PIXELS)
        else:
            gauge = self.gauge()
            half = (gauge.length if gauge is not None else GAUGE_LEAST) / 2
            self._rotate(direction * times * STEP_PIXELS * gauge_math.end_step(half))

        return True

    def wheel(self, notches: float, fast: bool = False) -> bool:
        """Space + scroll: turn the gauge (counterclockwise for a positive amount; `fast` (Shift): FAST times as
        much). Returns False if no crossing is being picked."""
        if not self.active:
            return False

        if notches:
            self._rotate(notches * WHEEL_DEGREES * (FAST if fast else 1))

        return True

    def _panel_step(self, kind: StepKind, direction: int, fast: bool) -> None:
        self.step(kind=kind, direction=direction, fast=fast)

    def slope(self) -> float | None:
        """The slope to store with the grid tangent being placed (at right angles to the load line if the gauge was
        never turned)."""
        theta = self.current_theta()
        axes = self.host.doc.axes
        if theta is None or axes is None:
            return None

        return gauge_math.slope_of(axes=axes, theta=theta)

    def show_center(self, least_magnification: float = 0.0) -> None:
        """The view slides to put the gauge's pin in the middle, zooming in if it is zoomed less than
        `least_magnification` (see MainWindow.center_view_on)."""
        spot = self._center_in_scene()
        if spot is not None:
            self.host.center_view_on(scene_point=spot, least_magnification=least_magnification)

    def _center_in_scene(self) -> ImagePoint | None:
        """The gauge's pin on the image (None when there is no gauge position)."""
        axes, session = self.host.doc.axes, self.session
        if session is None or session.center is None or axes is None:
            return None

        return axes.to_image(session.target.point_at(session.center))

    def zoom_pivot(self) -> ImagePoint | None:
        """What the menu zoom commands keep still: the gauge's pin while a tangent is being marked, added or moved."""
        if not self.active:
            return None

        return self._center_in_scene()

    def ask_voltage(
            self,
            line: LineWithTangents,
            plate_V: float,
            tangents: list[GridTangent],
            default: str,
            extra_button: str | None,
            strict: bool = True) -> GridAnswer | None:
        """The popup for the grid voltage of the tangent of `line` at plate voltage `plate_V`, up and to the right of it.
        Returns (grid voltage, True if the extra button was used), or None if cancelled. Unless `strict` (editing a
        voltage) the voltage has to follow the rule for the neighbours."""

        def problem(values: list[float]) -> str | None:
            if not strict:
                return None

            return rules.grid_problem(tangents=tangents, plate_V=plate_V, grid_V=values[0])

        axes = self.host.doc.axes
        assert axes is not None
        at = axes.to_image(line.point_at(plate_V))
        answer = ask_numbers_or_extra(
                parent=self.host,
                title=STR.GRID_POPUP_TITLE,
                fields=[NumberField(label=STR.GRID_VOLTAGE_FIELD.format(unit=STR.UNIT_VOLT), text=default)],
                near=self.host.view.global_point(at),
                clearance=GRID_POPUP_CLEARANCE,
                check=problem,
                extra_button=extra_button)
        self.host.view.focus_view()  # (the popup is gone: the keys belong to the view again)
        if answer is None:
            return None

        return GridAnswer(grid_V=answer.numbers[0], done=answer.used_extra)

    def finish(self) -> None:
        """Done (button, Ctrl/Cmd + Enter or menu): only a marking session has it."""
        if self.session is not None:
            self.session.finish()

    def request_cancel(self) -> None:
        """Cancel asked for by the user (the panel's button or the menu): the tangents from before the session come
        back (a marking session that has tangents of its own asks first whether to discard them)."""
        if self.session is not None:
            self.session.request_cancel()

    def can_finish(self) -> bool:
        """True while marking with enough tangents for Done."""
        return self.session is not None and self.session.can_finish()

    def can_cancel(self) -> bool:
        """True while marking (Cancel is always possible)."""
        return self.session is not None and self.session.can_cancel()

    def cancel(self, message: str = STR.GRID_MSG_CANCELLED) -> None:
        """Cancel (button, Esc or menu): the tangents from before the session come back."""
        if not self.active:
            return

        self._restore()
        self.end_session()
        self.host.redraw_overlays()
        self.host.show_status_message(message)

    def _restore(self) -> None:
        """A session is dropped: a marking one gives its line back the tangents and label flag it had before."""
        self._current.restore()

    def end_session(self) -> None:
        self._close_session()
        self.host.update_menus()

    def _close_session(self) -> None:
        self.session = None  # (RI#11: nothing of the session is left, the line it worked on included)
        self.host.view.set_picking(on=False)
        if self.panel is not None:
            self.panel.hide_panel()

    def reset(self) -> None:
        """Drop a session without touching the scene (called before the scene is cleared and when the mode is
        left or the window closes): the earlier tangents come back."""
        if self.session is None:
            return

        self._restore()
        self._close_session()

    def handle_escape(self) -> bool:
        """Esc in the session that runs (marking steps back one level at a time, the others cancel). False if none
        runs."""
        if self.session is None:
            return False

        self.session.escape()
        return True

    def handle_enter(self, finish: bool = False) -> bool:
        """Enter accepts the gauge; Ctrl/Cmd + Enter (`finish`) ends a marking session (Done). False if no session
        runs."""
        if self.session is None:
            return False

        self.session.enter(finish=finish)
        return True

    # ---- one tangent at a time
    def start_adjust(self, tangent: GridTangent, kind: LoadLineKind = LoadLineKind.DC) -> None:
        """Adjust this grid tangent (one of the line of this kind): wait for the click that gives it its new place and
        angle (the view zooms in on the tangent); it keeps its grid voltage, which is not asked again."""
        location = self._locate(tangent=tangent, kind=kind)
        if location is None:
            return

        session = AdjustingSession(
                tool=self,
                target=location.line,
                adjusting=tangent,
                center=tangent.plate_V)
        self.session = session
        axes = self.host.doc.axes
        if axes is not None:
            session.theta = gauge_math.theta_of(axes=axes, slope_ma_per_v=tangent.slope_mA_per_V)
        self.show_center(AUTO_ZOOM)
        self._open_session()

    def edit_voltage(self, tangent: GridTangent, kind: LoadLineKind = LoadLineKind.DC) -> None:
        """Edit the grid voltage of this tangent: the popup starts with the voltage it has. Any number is accepted;
        if the grid voltages are then not in order (see grid_rules) the user is warned and can keep it or edit again,
        and whatever calculates from the tangents is off until the order is right."""
        location = self._locate(tangent=tangent, kind=kind)
        if location is None:
            return

        line, tangents = location.line, location.line.tangents()
        default = STR.significant(tangent.grid_V)
        while True:
            answer = self.ask_voltage(
                    line=line,
                    plate_V=tangent.plate_V,
                    tangents=tangents,
                    default=default,
                    extra_button=None,
                    strict=False)
            if answer is None:
                return

            changed = list(tangents)
            changed[location.position] = replace(tangent, grid_V=answer.grid_V)
            problem = rules.grid_order_problem(changed)
            if problem is None or ask_anyway(
                    parent=self.host,
                    title=STR.GRID_POPUP_TITLE,
                    message=STR.GRID_UNORDERED.format(lines=STR.LINE_DC if kind is LoadLineKind.DC else STR.LINE_AC),
                    anyway=STR.GRID_EDIT_KEEP,
                    keep=STR.GRID_EDIT_AGAIN):
                break

            default = STR.significant(answer.grid_V)
        line.set_tangents(changed)
        self.host.view.focus_view()
        self.host.commit(message=STR.GRID_MSG_VOLTAGE_EDITED)

    def remove_tangent(self, tangent: GridTangent, kind: LoadLineKind = LoadLineKind.DC) -> None:
        location = self._locate(tangent=tangent, kind=kind)
        if location is None:
            return

        line = location.line
        del line.tangents()[location.position]
        if not line.tangents():
            line.set_labels_visible(True)  # (back to the default)
        self.host.commit(message=STR.GRID_MSG_REMOVED_ONE)

    def start_add(self, here: ViewportPoint, kind: LoadLineKind = LoadLineKind.DC) -> None:
        """Add grid tangent here: wait for the click that places it (the gauge starts at viewport position `here` on
        the line of this kind, and the view zooms in on it); the popup for its grid voltage follows the click."""
        line = self.line_of(kind)
        if line is None or self.session is not None or self.locked(kind):
            return

        plate_V = self._line_tool.snapped_on(line=line, here=here)
        if plate_V is None:
            return

        self.session = AddingSession(tool=self, target=line, center=plate_V)
        self.show_center(AUTO_ZOOM)
        self._open_session()

