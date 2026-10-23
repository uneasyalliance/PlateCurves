"""A smoke test of the wiring: build the whole window (with fake Qt), open an image, and run the
main commands through the real axis tool, overlay renderer, menus and recent files together.
It finds mistakes between the modules (a name, a call, an order of set-up) that the tests of the
single modules can't."""
import os
import tempfile

from qt_stubs import FakeImage

import pcg.main_window as mw
from pcg.filekinds import IMAGE_FILE
from pcg.mode_id import ModeId

mw.MainWindow._set_default_window = lambda self: None  # needs a real screen
w = mw.MainWindow()
assert w.mode_id == ModeId.EMPTY and w.overlay.scene is w.scene and w.recent.paths == []

shown = []
w.statusBar = lambda: type("Bar", (), {"showMessage": staticmethod(shown.append)})()
w.setWindowTitle = lambda t: shown.append(("title", t))

tmp = tempfile.mkdtemp()
img = os.path.join(tmp, "g.png")
open(img, "wb").write(b"fake")
mw.QPixmap = type("P", (), {"fromImage": staticmethod(lambda i: i)})
w.scene = type("S", (), {
    "clear": lambda s: None, "setSceneRect": lambda s, r: None,
    "addPixmap": lambda s, p: type(
        "I", (), {"setTransformationMode": lambda s, m: None, "setZValue": lambda s, z: None})()})()
w.view = type("V", (), {"resetTransform": lambda s: None, "fit_item": lambda s, i: None, "hide_tip": lambda s: None,
                          "set_picking": lambda s, on: None,
                          "set_corner_note": lambda s, text: None})()
w.overlay.scene = w.scene
mw.QRectF = lambda *a: a

w.open_file(IMAGE_FILE, img)  # the real loader, tool, renderer and recent list together
assert w.mode_id == ModeId.TEMPLATE and w.doc.title_name == "g.png" and w.recent.paths == [img]
assert "Image imported. Next: Graph > Define axes." in shown
w.image = FakeImage(450, 450)
w.redraw_overlays()  # nothing to draw without axes
w.mode.axis_tool.cancel(message="Axis definition cancelled.")
assert shown[-1] == "Axis definition cancelled."
assert w.mode.axis_tool.near_point is None and w.mode.axis_tool.picking is False
w.close_file()
assert w.mode_id == ModeId.EMPTY and w.image is None
print("ALL OK")
