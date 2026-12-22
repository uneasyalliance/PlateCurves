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

"""Moving the operating point along the load line by press-and-hold on its dot, then drag (hold_drag.py).

Once the button has been held on the dot long enough, moving the pointer drags the dot along the load line (the readout
follows). Releasing the button leaves the point there, Esc puts it back.

`OperatingDrag(host)`: the host is the main window; besides what `HoldDrag` uses it provides `mode` with
`can_drag_operating`, `drag_operating_to`, `finish_operating_drag` and `cancel_operating_drag`. The view forwards the
left button presses, moves and releases as viewport positions (x, y); each method answers True if the event was used."""
from __future__ import annotations

from ...core.aliases import ViewportPoint
from .hold_drag import DragState, HoldDrag


class OperatingDrag(HoldDrag):
    # ---- the mouse
    def on_press(self, viewport_pt: ViewportPoint) -> bool:
        if self.active:
            return True  # (a second button pressed meanwhile)

        if not self._may_start() or not self.host.mode.can_drag_operating(viewport_pt):
            return False

        self._start_hold(viewport_pt)
        return True

    def on_move(self, viewport_pt: ViewportPoint) -> bool:
        return self._track(viewport_pt=viewport_pt, drag=lambda: self.host.mode.drag_operating_to(viewport_pt))

    def on_release(self, viewport_pt: ViewportPoint) -> bool:
        return self._release(lambda: self._drop(viewport_pt))

    # ---- the steps
    def _drop(self, viewport_pt: ViewportPoint) -> None:
        self.host.mode.drag_operating_to(viewport_pt)
        self.host.mode.finish_operating_drag()
        self._end()

    def _cancelled(self, state: DragState) -> None:
        if state is DragState.DRAGGING:
            self.host.mode.cancel_operating_drag()
