#
#  test_label_drag.py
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

"""Tests of the press-and-hold label drag (pcg/ui/tools/label_drag.py) with a fake timer, window, view and scene."""
import contextlib
from qt_stubs import close  # noqa: F401  (installs the fake PySide6)

import types

import pcg.ui.tools.label_drag as ld
from helpers import patched, label_of
from pcg.core.aliases import ImagePoint, ImageVector, ViewportPoint
from pcg.core.display import Background
from pcg.core.document import Document
from pcg.core.load_line_model import LoadLine


class Rect:
    def __init__(self, left, top, width, height):
        self.l, self.t, self.w, self.h = left, top, width, height

    def left(self): return self.l
    def top(self): return self.t
    def right(self): return self.l + self.w
    def bottom(self): return self.t + self.h


class Item:
    """A text item at (x, y), 20 x 10 big."""

    def __init__(self, x, y):
        self.x, self.y = x, y

    def pos(self): return type("P", (), {"x": lambda s: self.x, "y": lambda s: self.y})()
    def setPos(self, x, y): self.x, self.y = x, y
    def sceneBoundingRect(self): return Rect(self.x, self.y, 20, 10)


class Outline:
    def __init__(self, rect):
        self.rect, self.z = rect, None

    def setZValue(self, z): self.z = z
    def setRect(self, rect): self.rect = rect


class Scene:
    def __init__(self):
        self.items = []

    def addRect(self, rect, pen):
        item = Outline(rect)
        self.items.append(item)
        return item

    def removeItem(self, item): self.items.remove(item)


class View:
    def __init__(self):
        self.moving, self.animating = False, False

    def set_moving_label(self, on): self.moving = on
    def is_animating(self): return self.animating


class Labels:
    def __init__(self, item, doc):
        self.item, self.doc, self.present = item, doc, True

    def label_at(self, p):
        if not (self.item.x <= p[0] <= self.item.x + 20 and self.item.y <= p[1] <= self.item.y + 10):
            return None

        return label_of(self.doc.load_line.label_settings)

    def drawn_label(self, settings):
        assert settings is self.doc.load_line.label_settings
        if not self.present:
            return None

        return types.SimpleNamespace(item=self.item, default=ImagePoint(100.0, 50.0))

    def pad(self): return 2.0


class Mode:
    editable = True

    def can_edit_labels(self): return self.editable


class Image:
    def width(self): return 400
    def height(self): return 300


class Timer:
    def __init__(self, callback):
        self.callback = callback  # what to call when the timer fires
        self.running = False  # started and not yet fired or stopped
        self.stops = 0  # how many times stop() was called

    def start(self): self.running = True

    def stop(self):
        self.running = False
        self.stops += 1

    def fire(self):
        assert self.running
        self.running = False
        self.callback()


class Host:
    def __init__(self):
        self.doc = Document(load_line=LoadLine.constant_current(current_mA=5.0))
        self.item = Item(110.0, 60.0)  # moved by (10, 10) from its default (100, 50)
        self.image, self.scene, self.view, self.mode = Image(), Scene(), View(), Mode()
        self.graph_labels = Labels(item=self.item, doc=self.doc)
        self.commits, self.redraws = [], 0

    def commit(self, message=None): self.commits.append(message)
    def redraw_overlays(self): self.redraws += 1


def make():
    host = Host()
    timers = []

    def make_timer(callback):
        timers.append(Timer(callback))
        return timers[-1]

    return host, ld.LabelDrag(host, make_timer=make_timer, drag_distance=lambda: 4), timers[0]


def offset(host):
    p = host.doc.load_line.label_settings
    return p.offset


@contextlib.contextmanager
def fakes():
    """The script's fakes in the program's modules, for the length of a test."""
    with patched(ld, QRectF=Rect):
        yield


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Labels: dragging
####################################################################################################
def test_press_on_nothing_or_where_editing():
    with fakes():
        # Press on nothing, or where editing is not allowed: ignored
        host, drag, timer = make()
        assert not drag.on_press(ImagePoint(0.0, 0.0), ViewportPoint(0.0, 0.0)) and not drag.active
        host.mode.editable = False
        assert not drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0)) and not drag.active
        host.mode.editable = True
        host.view.animating = True
        assert not drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0))
        host.view.animating = False

        # A quick release (before the hold time): nothing happens
        assert drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0)) and drag.active and timer.running
        assert drag.on_release(ImagePoint(115.0, 65.0)) and not drag.active and not timer.running
        assert not host.commits and not host.scene.items and not host.view.moving

        # Moving away during the hold cancels it (and the event goes on as an ordinary one)
        drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0))
        assert drag.on_move(ImagePoint(116.0, 66.0), ViewportPoint(7.0, 7.0))  # within the drag distance: still waiting
        assert drag.active
        assert not drag.on_move(ImagePoint(130.0, 70.0), ViewportPoint(30.0, 9.0)) and not drag.active and not timer.running

        # Held: outline, move pointer; releasing without moving changes nothing
        drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0))
        timer.fire()
        assert drag._state is ld.DragState.ARMED and host.view.moving
        assert len(host.scene.items) == 1 and host.scene.items[0].z is not None
        drag.on_release(ImagePoint(115.0, 65.0))
        assert not drag.active and not host.view.moving and not host.scene.items and not host.commits
        assert offset(host) == (0.0, 0.0)

        # Held, then dragged: the label follows and the outline with it; the release commits the new offset
        drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0))
        timer.fire()
        drag.on_move(ImagePoint(135.0, 75.0), ViewportPoint(25.0, 15.0))
        assert drag._state is ld.DragState.DRAGGING and (host.item.x, host.item.y) == (130.0, 70.0)
        assert host.scene.items[0].rect.l == 128.0  # 2 left of the label
        drag.on_release(ImagePoint(135.0, 75.0))
        assert not host.scene.items and not host.view.moving and not drag.active
        assert offset(host) == (30.0, 20.0)  # from the unmoved position (100, 50)
        assert host.commits == [None], host.commits  # (no status message)

        # The background is kept
        host.doc.load_line.label_settings.offset = ImageVector(30.0, 20.0)
        host.doc.load_line.label_settings.background = Background.OPAQUE
        drag.on_press(ImagePoint(135.0, 75.0), ViewportPoint(5.0, 5.0))
        timer.fire()
        drag.on_move(ImagePoint(125.0, 75.0), ViewportPoint(0.0, 15.0))
        drag.on_release(ImagePoint(125.0, 75.0))
        settings = host.doc.load_line.label_settings
        assert settings.background is Background.OPAQUE and settings.offset == (20.0, 20.0)


def test_label_stays_on_the_image():
    with fakes():
        # The label is kept on the image
        host, drag, timer = make()
        drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0))
        timer.fire()
        drag.on_move(ImagePoint(1115.0, 5065.0), ViewportPoint(900.0, 900.0))
        assert (host.item.x, host.item.y) == (380.0, 290.0)
        drag.on_move(ImagePoint(-1000.0, -1000.0), ViewportPoint(0.0, 0.0))
        assert (host.item.x, host.item.y) == (0.0, 0.0)
        drag.on_release(ImagePoint(-1000.0, -1000.0))
        assert offset(host) == (-100.0, -50.0)


def test_esc_cancels():
    with fakes():
        # Esc cancels (a pending press is not an armed drag, so Esc leaves it alone)
        host, drag, timer = make()
        drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0))
        assert not drag.handle_escape() and drag.active
        timer.fire()
        drag.on_move(ImagePoint(135.0, 75.0), ViewportPoint(25.0, 15.0))
        assert drag.handle_escape() and not drag.active and host.redraws == 1
        assert not host.scene.items and not host.view.moving and not host.commits and offset(host) == (0.0, 0.0)
        assert not drag.on_release(ImagePoint(135.0, 75.0))  # the late release is ignored


def test_cancel_while_pending_or_idle():
    with fakes():
        # cancel() (focus lost, file closed) while pending or idle
        host, drag, timer = make()
        drag.cancel()
        assert host.redraws == 0 and timer.stops == 0  # idle: the timer is not touched
        drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0))
        drag.cancel()
        assert not drag.active and not timer.running and host.redraws == 0


def test_label_removed_while_waiting():
    with fakes():
        # The label disappeared while waiting
        host, drag, timer = make()
        drag.on_press(ImagePoint(115.0, 65.0), ViewportPoint(5.0, 5.0))
        host.graph_labels.present = False
        timer.fire()
        assert not drag.active and not host.scene.items


test_press_on_nothing_or_where_editing()
test_label_stays_on_the_image()
test_esc_cancels()
test_cancel_while_pending_or_idle()
test_label_removed_while_waiting()
print("ALL OK")
