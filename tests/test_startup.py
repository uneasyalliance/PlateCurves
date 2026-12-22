#
#  test_startup.py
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

"""A smoke test of the wiring: build the whole window (with fake Qt), open an image, and run the
main commands through the real axis tool, overlay renderer, menus and recent files together.
It finds mistakes between the modules (a name, a call, an order of set-up) that the tests of the
single modules can't."""
import os
import tempfile

from qt_stubs import FakeImage

import pcg.ui.main_window as mw
from pcg import strings as STR
from pcg.ui.dialogs import ChoiceAnswer
from pcg.core.aliases import ViewportSize
from pcg.core.filekinds import IMAGE_FILE
from pcg.core.graph_type import GraphType
from pcg.core.mode_id import ModeId
from helpers import patched

tmp = tempfile.mkdtemp()


####################################################################################################
##  APPLICATION SHELL  >  Windows and start-up
####################################################################################################
def test_start_up():
    fake_pixmap = type("P", (), {"fromImage": staticmethod(lambda i: i)})
    first_choice = lambda **k: ChoiceAnswer(option=0, number=None)  # (the graph type popup: the first choice)
    with patched(mw.MainWindow, _set_default_window=lambda self: None), patched(  # (needs a real screen)
            mw, QPixmap=fake_pixmap, QRectF=lambda *a: a, ask_choice=first_choice):
        w = mw.MainWindow()
        assert w._mode_id == ModeId.EMPTY and w._overlay._scene is w.scene and w._recent.paths == []

        shown = []
        w.statusBar = lambda: type("Bar", (), {"showMessage": staticmethod(shown.append)})()
        w.setWindowTitle = lambda t: shown.append(("title", t))
        img = os.path.join(tmp, "g.png")
        open(img, "wb").write(b"fake")
        w.scene = type("S", (), {
            "clear": lambda s: None, "setSceneRect": lambda s, r: None,
            "addPixmap": lambda s, p: type(
                "I", (), {"setTransformationMode": lambda s, m: None, "setZValue": lambda s, z: None})()})()
        w.view = type("V", (), {"resetTransform": lambda s: None, "fit_item": lambda s, i: None, "hide_tip": lambda s: None,
                                  "stop_animation": lambda s: None,
                                  "viewport_extent": lambda s: ViewportSize(900, 600), "set_picking": lambda s, on: None})()
        w._overlay._scene = w.scene

        w.open_file(IMAGE_FILE, img)  # the real loader, tool, renderer and recent list together
        assert w._mode_id == ModeId.GRAPH and w.doc.title_name == "g.png" and w._recent.paths == [img]
        assert STR.MSG_IMAGE_IMPORTED in shown and w.doc.graph_type is GraphType.TRIODE
        w.image = FakeImage(450, 450)
        w.redraw_overlays()  # nothing to draw without axes
        w.mode._axis_tool.cancel(message=STR.AXES_MSG_CANCELLED)
        assert shown[-1] == STR.AXES_MSG_CANCELLED
        assert w.mode._axis_tool.near_point is None and w.mode._axis_tool.picking is False
        w.close_file()
        assert w._mode_id == ModeId.EMPTY and w.image is None


test_start_up()
print("ALL OK")
