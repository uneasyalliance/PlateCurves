#
#  qt_stubs.py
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

"""Stand-ins for PySide6, so the program's logic can be tested without Qt (or a screen).

Import this module before anything from `pcg` that needs Qt. It puts fake PySide6 modules in
sys.modules, whatever is installed, and adds the project folder to the import path. A fake Qt
class accepts anything and does nothing; the tests replace the few names whose behavior they need
(for example `pcg.ui.tools.axis_tool.ask_numbers`, or the item classes the code draws with).

The modules that need no Qt (constants, axis_calibration, document, file_validation, geometry) can be
imported without this file; the Qt-free tests do that to check that they stay Qt-free.
"""
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


class _Meta(type):
    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return Dummy()


class Dummy(metaclass=_Meta):
    """Accepts any call and any attribute."""

    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        return Dummy()

    def __call__(self, *a, **k):
        return Dummy()

    def __iter__(self):
        return iter([])

    def __or__(self, other):  # Qt flags are combined with |
        return Dummy()

    __ror__ = __and__ = __rand__ = __or__

    def __int__(self):  # (a measured size)
        return 0

    def __lt__(self, other):  # (a measured value, as a color's lightness: neither less nor more than anything)
        return False

    __le__ = __gt__ = __ge__ = __lt__

    def __bool__(self):
        return False


def _make_module(name):
    module = types.ModuleType(name)

    def make_class(attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        cls = _Meta(attr, (Dummy,), {})
        setattr(module, attr, cls)
        return cls

    module.__getattr__ = make_class
    return module


for _name in ("PySide6", "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"):
    sys.modules[_name] = _make_module(_name)

QtCore, QtGui, QtWidgets = (sys.modules["PySide6." + n] for n in ("QtCore", "QtGui", "QtWidgets"))
QtCore.Signal = lambda *a, **k: Dummy()

MSGS = []  # (title, text) of every QMessageBox.warning shown


class QMessageBox(Dummy):
    class StandardButton:
        Yes, No, Save, Discard, Cancel = 1, 2, 3, 4, 5

    @staticmethod
    def warning(parent, title, text):
        MSGS.append((title, text))

    @staticmethod
    def question(*a, **k):
        return QMessageBox.StandardButton.Discard


QtWidgets.QMessageBox = QMessageBox


class FakeImage:
    """Stands in for a QImage (and for a QImageReader's result)."""

    def __init__(self, width=100, height=80):
        self._size = width, height

    def isNull(self):
        return False

    def width(self):
        return self._size[0]

    def height(self):
        return self._size[1]

    def convertToFormat(self, fmt):
        return self


class QImageReader(Dummy):
    def __init__(self, path):
        pass

    def read(self):
        return FakeImage()


class QImage(Dummy):
    class Format:
        Format_ARGB32 = 1


QtGui.QImageReader = QImageReader
QtGui.QImage = QImage


class QFileDialog(Dummy):
    result = ""

    @staticmethod
    def getSaveFileName(*a, **k):
        return (QFileDialog.result, "")

    @staticmethod
    def getOpenFileName(*a, **k):
        return (QFileDialog.result, "")


QtWidgets.QFileDialog = QFileDialog


# ------------------------------------------------------------------ small fakes
class PF:
    """A QPointF."""

    def __init__(self, x=0, y=0):
        self.x_, self.y_ = x, y

    def x(self):
        return self.x_

    def y(self):
        return self.y_


class FakeItem:
    """A graphics item (line, ellipse, ...): remembers what it was given."""

    def __init__(self, *a, **k):
        self.a, self.visible, self.line, self.pos = a, True, None, None
        if a and not isinstance(a[0], FakeItem):
            self.line = a[0]

    def setPen(self, p): self.pen = p
    def setBrush(self, p): pass
    def setFlag(self, *a): pass
    def setZValue(self, z): self.z = z
    def setVisible(self, v): self.visible = v
    def setLine(self, line): self.line = line
    def scene(self): return 1

    def setPos(self, x, y=None):
        if y is None:  # a point
            x, y = x.x(), x.y()
        self.pos = (round(x, 2), round(y, 2))


class FakeScene:
    def __init__(self):
        self.log = []

    def addItem(self, item): self.log.append(("item", type(item).__name__, getattr(item, "z", None)))
    def removeItem(self, item): self.log.append(("removed", type(item).__name__))

    def addLine(self, x1, y1, x2, y2, pen):
        self.log.append(("line", tuple(round(v, 2) for v in (x1, y1, x2, y2))))
        return FakeItem()


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))
