#
#  hold_drag.py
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

"""Press-and-hold, then drag: what the label drag (label_drag.py) and the operating point drag (operating_drag.py)
share. So that nothing is moved by accident, the button has to be held down for a moment (HOLD_MS) without the pointer
leaving the spot. The pointer then turns into the four-arrow move pointer and moving it drags the thing; releasing the
button leaves it there and Esc puts it back. A press that is released early, or that moves away before the time is up,
does nothing at all.

The host is the main window: here `image`, `view` (`set_moving_label(on)`, `is_animating()`)."""
from __future__ import annotations

from collections.abc import Callable
from enum import Enum, auto
from typing import TYPE_CHECKING, Protocol

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from ...core.aliases import ViewportPoint

if TYPE_CHECKING:
    from ..main_window import MainWindow

HOLD_MS = 350  # how long the button has to be held before a drag can start


class Timer(Protocol):
    def start(self) -> None: ...

    def stop(self) -> None: ...


def qt_timer(callback: Callable[[], None]) -> Timer:
    """A one-shot timer that calls `callback` HOLD_MS after start()."""
    timer = QTimer()  # RI#23: no Qt parent (kept alive by its owner, a HoldDrag)
    timer.setSingleShot(True)
    timer.setInterval(HOLD_MS)
    timer.timeout.connect(callback)
    return timer


class DragState(Enum):
    IDLE = auto()
    PENDING = auto()  # the button is down on the thing; waiting for the hold time to pass
    ARMED = auto()  # held long enough: the pointer is the move pointer, a move starts the drag
    DRAGGING = auto()


class HoldDrag:
    """The steps of a press-and-hold drag. A subclass has `on_press`, `on_move` and `on_release` (what they are given
    differs), built on `_start_hold`, `_track` and `_release`."""

    def __init__(
            self,
            host: MainWindow,
            make_timer: Callable[[Callable[[], None]], Timer] = qt_timer,
            drag_distance: Callable[[], int] = QApplication.startDragDistance) -> None:
        self.host = host
        self._state = DragState.IDLE
        self._drag_distance = drag_distance
        self._timer = make_timer(self._held)
        self._pressed_in_viewport = ViewportPoint(x=0.0, y=0.0)

    @property
    def active(self) -> bool:
        """True from the press until the button is released (or Esc)."""
        return self._state is not DragState.IDLE

    def handle_escape(self) -> bool:
        """Esc: what was dragged goes back. True if a drag was cancelled."""
        if self._state in (DragState.ARMED, DragState.DRAGGING):
            self.cancel()
            return True

        return False

    def cancel(self) -> None:
        """Stop without moving anything."""
        if not self.active:
            return  # (nothing to undo; at shutdown the timer may already be deleted, so it must not be touched)

        state = self._state
        self._end()
        self._cancelled(state)

    # ---- the steps
    def _may_start(self) -> bool:
        """True if a press can start a drag as far as the window goes."""
        return self.host.image is not None and not self.host.view.is_animating()

    def _start_hold(self, viewport_pt: ViewportPoint) -> None:
        self._state = DragState.PENDING
        self._pressed_in_viewport = viewport_pt
        self._timer.start()

    def _track(self, viewport_pt: ViewportPoint, drag: Callable[[], None]) -> bool:
        """The pointer moved: `drag` moves the thing along. True if the event was used."""
        if self._state is DragState.PENDING:
            moved = max(
                    abs(viewport_pt.x - self._pressed_in_viewport.x),
                    abs(viewport_pt.y - self._pressed_in_viewport.y))
            if moved > self._drag_distance():  # moved away before the time was up: not a drag
                self._end()
                return False

            return True

        if self._state is DragState.ARMED:
            self._state = DragState.DRAGGING
        if self._state is DragState.DRAGGING:
            drag()
            return True

        return False

    def _release(self, drop: Callable[[], None]) -> bool:
        """The button was released: after a drag, `drop` leaves the thing where it is (and calls `_end`). True if the
        event was used."""
        if self._state is DragState.IDLE:
            return False

        if self._state is DragState.DRAGGING:
            drop()
        else:
            self._end()

        return True

    def _held(self) -> None:
        """The timer's call: the hold time is up."""
        if self._state is DragState.PENDING:
            self._arm()

    def _arm(self) -> None:
        """Held long enough: show the move pointer."""
        self._state = DragState.ARMED
        self.host.view.set_moving_label(True)

    def _cancelled(self, state: DragState) -> None:
        """Put back what a drag that was at `state` changed."""

    def _end(self) -> None:
        """Back to idle: stop the timer, restore the pointer."""
        self._timer.stop()
        if self._state in (DragState.ARMED, DragState.DRAGGING):
            self.host.view.set_moving_label(False)
        self._state = DragState.IDLE
