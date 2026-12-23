#
#  test_view_animation.py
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

"""Tests of the automatic zoom / pan (pcg/ui/view_animation.py) with a fake view and a fake animation."""
import contextlib
import types

from qt_stubs import PF  # noqa: F401  (also installs the fake PySide6)

import pcg.ui.view_animation as va
from helpers import patched


class FakeSignal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, *a):
        for s in self.slots:
            s(*a)


class FakeAnimation:
    made = []

    def __init__(self, parent):
        self.valueChanged, self.finished = FakeSignal(), FakeSignal()
        self.started = self.stopped = self.deleted = False
        self.duration = None
        FakeAnimation.made.append(self)

    def setStartValue(self, v): pass  # noqa: E704
    def setEndValue(self, v): pass  # noqa: E704
    def setEasingCurve(self, c): pass  # noqa: E704
    def setDuration(self, ms): self.duration = ms  # noqa: E704
    def start(self): self.started = True  # noqa: E704
    def stop(self): self.stopped = True  # noqa: E704
    def deleteLater(self): self.deleted = True  # noqa: E704


@contextlib.contextmanager
def fakes():
    """The script's fakes in the program's modules, for the length of a test."""
    with patched(va, QVariantAnimation=FakeAnimation, QEasingCurve=types.SimpleNamespace(Type=types.SimpleNamespace(InOutCubic=1)), qpointf=lambda p: PF(p.x, p.y), QTransform=types.SimpleNamespace(fromScale=lambda sx, sy: ("scale", sx))):
        yield


####################################################################################################
##  APPLICATION SHELL  >  Zoom and view
####################################################################################################
def test_view_animation():
    with fakes():
        calls = []
        size = types.SimpleNamespace(width=lambda: 800, height=lambda: 600)
        rect = types.SimpleNamespace(center=lambda: "c")
        view = types.SimpleNamespace(
            viewport=lambda: types.SimpleNamespace(size=lambda: size, rect=lambda: rect),
            zoom_scale=lambda: 1.0,
            mapToScene=lambda c: PF(225.0, 225.0),
            setTransform=lambda t: calls.append(t),
            centerOn=lambda p: calls.append(("center", p.x(), p.y())))
        finished = []
        anim = va.ViewAnimator(view, on_finished=lambda: finished.append(1))
        bounds = types.SimpleNamespace(
            isEmpty=lambda: False, width=lambda: 450, height=lambda: 450,
            left=lambda: 0, right=lambda: 450, top=lambda: 0, bottom=lambda: 450)

        assert not anim.is_running()
        anim.start(x=200, y=250, bounds=bounds, magnification=2.0)
        a1 = FakeAnimation.made[-1]
        assert anim.is_running() and a1.started and a1.duration == va.AUTO_ZOOM_MS

        a1.valueChanged.emit(1.0)  # the end: twice the fit scale (600 / 450 * 2), centered on (200, 250)
        scale = calls[0][1]
        assert abs(scale - 600 / 450 * 2) < 1e-9 and calls[1] == ("center", 200.0, 250.0), calls

        anim.start(x=0, y=0, bounds=bounds, magnification=1.0)  # starting another one stops the first
        a2 = FakeAnimation.made[-1]
        assert a1.stopped and a1.deleted and a2 is not a1 and anim.is_running()
        a1.finished.emit()  # a stopped one finishing late does nothing
        assert finished == [] and anim.is_running()

        a2.finished.emit()  # finishing by itself reports it
        assert finished == [1] and not anim.is_running() and a2.deleted

        anim.start(x=0, y=0, bounds=bounds, magnification=1.0)
        a3 = FakeAnimation.made[-1]
        anim.stop()  # stopping reports nothing
        assert a3.stopped and not anim.is_running() and finished == [1]

        n = len(FakeAnimation.made)  # nothing to animate to: no animation is made
        anim.start(x=0, y=0, bounds=types.SimpleNamespace(isEmpty=lambda: True), magnification=1.0)
        assert len(FakeAnimation.made) == n and not anim.is_running()
        print("view animation: ok")


test_view_animation()
print("ALL OK")
