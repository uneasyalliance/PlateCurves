"""Tests of the press-and-hold drag of the operating point (pcg/ui/tools/operating_drag.py) with a fake timer and
host."""
from qt_stubs import close  # noqa: F401  (installs the fake PySide6)

import pcg.ui.tools.operating_drag as od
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


# held, then dragged and released: the point follows and stays
host, drag, timer = make()
check(drag.on_press((10, 10)) and drag.active and timer.running, "press on the dot starts the hold")
check(not host.view.moving, "not yet armed")
timer.fire()
check(host.view.moving, "armed: the move pointer")
check(drag.on_move((20, 12)) and host.mode.log == [("to", (20, 12))], host.mode.log)
check(drag.on_release((30, 12)) and host.mode.log[-2:] == [("to", (30, 12)), "finish"], host.mode.log)
check(not drag.active and not host.view.moving, "idle again")

# released early or moved away before the hold time: nothing happens
host, drag, timer = make()
drag.on_press((10, 10))
check(drag.on_release((10, 10)) and host.mode.log == [] and not timer.running, "early release")
drag.on_press((10, 10))
check(not drag.on_move((30, 10)) and not drag.active and host.mode.log == [], "moved away early")
drag.on_press((10, 10))
check(drag.on_move((12, 11)) and drag.active, "a small wobble is fine")

# armed but not moved: released, nothing changes
host, drag, timer = make()
drag.on_press((10, 10))
timer.fire()
drag.on_release((10, 10))
check(host.mode.log == [] and not host.view.moving, "armed, not moved")

# Esc while dragging cancels; before arming it does nothing
host, drag, timer = make()
drag.on_press((10, 10))
check(not drag.handle_escape(), "Esc while waiting")
timer.fire()
drag.on_move((20, 10))
check(drag.handle_escape() and host.mode.log[-1] == "cancel" and not drag.active, "Esc cancels")

# presses that are not on the dot, or while the view animates, are not used
host, drag, timer = make()
host.mode.on_dot = False
check(not drag.on_press((10, 10)) and not drag.active, "not on the dot")
host.mode.on_dot, host.view.animating = True, True
check(not drag.on_press((10, 10)), "animating")

check.finish()
