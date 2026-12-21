#
#  operating_drag.py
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

"""Moving the operating point along the load line by press-and-hold on its dot, then drag.

Like the label drag (label_drag.py): the button has to be held on the dot for a moment (HOLD_MS) without the pointer
leaving the spot, so that a dot is not moved by accident. The pointer then turns into the four-arrow move pointer and
moving it drags the dot along the load line (the readout follows). Releasing the button leaves the point there, Esc
puts it back; a press released early, or moved away before the time is up, does nothing at all.

`OperatingDrag(host)`: the host is the main window (`image`, `view` with `set_moving_label(on)` and `is_animating()`,
`mode` with `can_drag_operating`, `drag_operating_to`, `finish_operating_drag` and `cancel_operating_drag`). The view
forwards the left button presses, moves and releases as scene and viewport positions (x, y); each method answers True
if the event was used."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QApplication

from ...core.aliases import ViewportPoint
from .label_drag import DragState, Timer, qt_timer

if TYPE_CHECKING:
    from ..main_window import MainWindow


class OperatingDrag:
    def __init__(
            self,
            host: MainWindow,
            make_timer: Callable[[Callable[[], None]], Timer] = qt_timer,
            drag_distance: Callable[[], int] = QApplication.startDragDistance) -> None:
        self.host = host
        self.state = DragState.IDLE
        self._drag_distance = drag_distance
        self._timer = make_timer(self._held)
        self._pressed_in_viewport = ViewportPoint(x=0.0, y=0.0)

    @property
    def active(self) -> bool:
        """True from the press on the dot until the button is released (or Esc)."""
        return self.state is not DragState.IDLE

    # ---- the mouse
    def on_press(self, viewport_pt: ViewportPoint) -> bool:
        host = self.host
        if self.active:
            return True  # (a second button pressed meanwhile)

        if host.image is None or host.view.is_animating() or not host.mode.can_drag_operating(viewport_pt):
            return False

        self.state = DragState.PENDING
        self._pressed_in_viewport = viewport_pt
        self._timer.start()
        return True

    def on_move(self, viewport_pt: ViewportPoint) -> bool:
        if self.state is DragState.PENDING:
            moved = max(
                    abs(viewport_pt[0] - self._pressed_in_viewport[0]),
                    abs(viewport_pt[1] - self._pressed_in_viewport[1]))
            if moved > self._drag_distance():  # moved away before the time was up: not a drag
                self._end()
                return False

            return True

        if self.state is DragState.ARMED:
            self.state = DragState.DRAGGING
        if self.state is DragState.DRAGGING:
            self.host.mode.drag_operating_to(viewport_pt)
            return True

        return False

    def on_release(self, viewport_pt: ViewportPoint) -> bool:
        state = self.state
        if state is DragState.IDLE:
            return False

        if state is DragState.DRAGGING:
            self.host.mode.drag_operating_to(viewport_pt)
            self.host.mode.finish_operating_drag()

        self._end()
        return True

    def handle_escape(self) -> bool:
        """Esc: the dot goes back. True if a drag was cancelled."""
        if self.state in (DragState.ARMED, DragState.DRAGGING):
            self.cancel()
            return True

        return False

    def cancel(self) -> None:
        """Stop without moving anything."""
        if not self.active:
            return  # (at shutdown the timer may already be deleted, so it must not be touched)

        if self.state is DragState.DRAGGING:
            self.host.mode.cancel_operating_drag()
        self._end()

    # ---- the steps
    def _held(self) -> None:
        """The hold time is up: show the move pointer."""
        if self.state is not DragState.PENDING:
            return

        self.state = DragState.ARMED
        self.host.view.set_moving_label(True)

    def _end(self) -> None:
        """Back to idle: stop the timer, restore the pointer."""
        self._timer.stop()
        if self.state in (DragState.ARMED, DragState.DRAGGING):
            self.host.view.set_moving_label(False)
        self.state = DragState.IDLE
