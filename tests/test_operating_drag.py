#
#  test_operating_drag.py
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

"""Tests of the press-and-hold drag of the operating point (pcg/ui/tools/operating_drag.py) with a fake timer and
host."""
from qt_stubs import close  # noqa: F401  (installs the fake PySide6)

import pcg.ui.tools.operating_drag as od
from pcg.core.aliases import ViewportPoint
from helpers import Checks


class Timer:
    def __init__(self, callback):
        self.callback, self.running = callback, False

    def start(self): self.running = True
    def stop(self): self.running = False

    def fire(self):
        assert self.running
        self.running = False
        self.callback()


class View:
    def __init__(self):
        self.moving, self.animating = False, False

    def set_moving_label(self, on): self.moving = on
    def is_animating(self): return self.animating


class Mode:
    def __init__(self):
        self.on_dot, self.log = True, []

    def can_drag_operating(self, p): return self.on_dot and p[0] < 50
    def drag_operating_to(self, p): self.log.append(("to", p))
    def finish_operating_drag(self): self.log.append("finish")
    def cancel_operating_drag(self): self.log.append("cancel")


check = Checks()


def make():
    host = type("Host", (), {})()
    host.image, host.view, host.mode = object(), View(), Mode()
    timers = []
    drag = od.OperatingDrag(host, make_timer=lambda cb: timers.append(Timer(cb)) or timers[-1],
                            drag_distance=lambda: 4)
    return host, drag, timers[0]


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  Operating point: drag, drawing, file
####################################################################################################
def test_held_then_dragged_and_released():
    # held, then dragged and released: the point follows and stays
    host, drag, timer = make()
    check(drag.on_press(ViewportPoint(10, 10)) and drag.active and timer.running, "press on the dot starts the hold")
    check(not host.view.moving, "not yet armed")
    timer.fire()
    check(host.view.moving, "armed: the move pointer")
    check(drag.on_move(ViewportPoint(20, 12)) and host.mode.log == [("to", (20, 12))], host.mode.log)
    check(drag.on_release(ViewportPoint(30, 12)) and host.mode.log[-2:] == [("to", (30, 12)), "finish"], host.mode.log)
    check(not drag.active and not host.view.moving, "idle again")


def test_released_early_or_moved_away():
    # released early or moved away before the hold time: nothing happens
    host, drag, timer = make()
    drag.on_press(ViewportPoint(10, 10))
    check(drag.on_release(ViewportPoint(10, 10)) and host.mode.log == [] and not timer.running, "early release")
    drag.on_press(ViewportPoint(10, 10))
    check(not drag.on_move(ViewportPoint(30, 10)) and not drag.active and host.mode.log == [], "moved away early")
    drag.on_press(ViewportPoint(10, 10))
    check(drag.on_move(ViewportPoint(12, 11)) and drag.active, "a small wobble is fine")


def test_armed_but_not_moved():
    # armed but not moved: released, nothing changes
    host, drag, timer = make()
    drag.on_press(ViewportPoint(10, 10))
    timer.fire()
    drag.on_release(ViewportPoint(10, 10))
    check(host.mode.log == [] and not host.view.moving, "armed, not moved")


def test_esc_while_dragging_cancels():
    # Esc while dragging cancels; before arming it does nothing
    host, drag, timer = make()
    drag.on_press(ViewportPoint(10, 10))
    check(not drag.handle_escape(), "Esc while waiting")
    timer.fire()
    drag.on_move(ViewportPoint(20, 10))
    check(drag.handle_escape() and host.mode.log[-1] == "cancel" and not drag.active, "Esc cancels")


def test_presses_off_the_dot():
    # presses that are not on the dot, or while the view animates, are not used
    host, drag, timer = make()
    host.mode.on_dot = False
    check(not drag.on_press(ViewportPoint(10, 10)) and not drag.active, "not on the dot")
    host.mode.on_dot, host.view.animating = True, True
    check(not drag.on_press(ViewportPoint(10, 10)), "animating")


test_held_then_dragged_and_released()
test_released_early_or_moved_away()
test_armed_but_not_moved()
test_esc_while_dragging_cancels()
test_presses_off_the_dot()
check.finish()
