"""Tests that run the real application code against real Qt (PySide6), headless.

Run from the project folder:   python tests_qt/test_real_qt.py

The other tests (tests/) use a stand-in for Qt, so they cannot catch mistakes in how the program
calls Qt. This one builds the real MainWindow (offscreen, no window appears), opens an image,
defines the axes with real mouse clicks on the view, hovers, uses Select new, saves and reopens a
template and a load line graph. Message boxes and file dialogs are replaced so that nothing
waits for you; if one would have appeared, the test fails and says which. Settings (recent
files) go to a temporary file, so your own recent list is not touched. A watchdog stops the
test after 60 seconds if something hangs."""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QPointF, QSettings, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QGraphicsEllipseItem, QMenu, QMessageBox  # noqa: E402

import pcg.axis_tool as axis_tool  # noqa: E402
import pcg.load_line_tool as load_line_tool  # noqa: E402
import pcg.main_window as main_window  # noqa: E402
import pcg.recent as recent  # noqa: E402
from pcg.axis_calibration import AXIS_POINT_NAMES  # noqa: E402
from pcg.filekinds import GRAPH_FILE, IMAGE_FILE, TEMPLATE_FILE  # noqa: E402
from pcg.state import State  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
QTimer.singleShot(60_000, lambda: (print("TIMEOUT: the test hung"), os._exit(2)))
tmp = tempfile.mkdtemp()

# ---- nothing may wait for the user
boxes = []


def no_box(name):
    def fake(*args, **kwargs):
        boxes.append((name, args[1:3]))
        raise AssertionError(f"QMessageBox.{name} would have appeared: {args[1:3]}")
    return staticmethod(fake)


for _name in ("warning", "question", "information", "critical", "about"):
    setattr(QMessageBox, _name, no_box(_name))
recent.QSettings = lambda *a: QSettings(os.path.join(tmp, "settings.ini"), QSettings.Format.IniFormat)

menus_seen = []


class CaptureMenu(QMenu):
    def exec(self, *args):  # the right-click menu: record it instead of running it
        menus_seen.append([a.text() for a in self.actions() if not a.isSeparator()])


main_window.QMenu = CaptureMenu

answers = []
axis_tool.ask_numbers = lambda **k: answers.pop(0)
load_line_tool.ask_numbers = lambda **k: answers.pop(0)
save_to = []
main_window.ask_save_path = lambda parent, kind, default: save_to.pop(0)


def settle():
    for _ in range(3):
        app.processEvents()


def top_menus(win):
    return {a.text().replace("&", "") for a in win.menuBar().actions()}


def click_scene(win, x, y):
    """A real left click on the view at this scene position (the whole image is made visible first)."""
    win.view.stop_animation()
    win.fit_to_window()
    settle()
    pos = win.view.mapFromScene(QPointF(x, y))
    QTest.mouseClick(win.view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos)
    settle()
    win.view.stop_animation()


def circles(win):
    return sum(isinstance(i, QGraphicsEllipseItem) for i in win.scene.items())


# ---- an image to work on
image_path = os.path.join(tmp, "graph.png")
img = QImage(450, 450, QImage.Format.Format_RGB32)
img.fill(QColor("white"))
assert img.save(image_path)

# ================================================================ start-up and menus
win = main_window.MainWindow()
win.resize(900, 700)
win.show()
settle()
assert win.state == State.EMPTY and top_menus(win) == {"File", "Help"}, top_menus(win)
print("start-up: ok")

win.open_file(IMAGE_FILE, image_path)
settle()
assert win.state == State.TEMPLATE_EDIT and win.image_item is not None
assert top_menus(win) == {"File", "Template", "Load Line", "View", "Help"}, top_menus(win)
print("open image: ok")

# ================================================================ defining the axes with real clicks
answers[:] = [[0.0, 0.0], [300.0], [50.0]]
win.mode.axis_tool.start_define()
assert win.mode.axis_tool.picking
click_scene(win, 50, 400)  # origin
click_scene(win, 350, 400)  # X axis reference point
click_scene(win, 50, 50)  # Y axis reference point
a = win.doc.axes
assert a is not None and not win.mode.axis_tool.picking, "the three clicks did not define axes"
assert abs(a.ox - 50) < 3 and abs(a.oy - 400) < 3 and abs(a.angle) < 1.5, a
assert abs(a.x_len - 300) < 4 and abs(abs(a.y_len) - 350) < 4, a
assert (a.x0, a.y0, a.x1, a.y1) == (0.0, 0.0, 300.0, 50.0) and win.doc.modified
print("define axes: ok")

# ================================================================ hover circle and the right-click menu
before = circles(win)
win.mode.axis_tool.update_near(QPointF(a.ox + 10, a.oy - 10))
assert win.mode.axis_tool.near_point == "origin" and circles(win) == before + 1
win.mode.axis_tool.update_near(QPointF(200, 200))
assert win.mode.axis_tool.near_point is None and circles(win) == before
global_pos = win.view.viewport().mapToGlobal(win.view.mapFromScene(QPointF(a.ox + 5, a.oy - 5)))
win._show_context_menu(global_pos)
name = AXIS_POINT_NAMES["origin"]
assert f"Edit {name}" in menus_seen[-1] and f"Select new {name}" in menus_seen[-1], menus_seen
print("hover circle and context menu: ok")

# ================================================================ Select new (X point), with a real click
win.mode.axis_tool.select_new_axis_point("x")
assert win.mode.axis_tool.picking and win.mode.axis_tool.near_point is None
win.mode.axis_tool.on_pick_hover(QPointF(360, 380))
click_scene(win, 360, 380)
a2 = win.doc.axes
assert not win.mode.axis_tool.picking and 3.0 < a2.angle < 4.6, a2
assert "moved" in win.statusBar().currentMessage()
win.mode.axis_tool.select_new_axis_point("y")  # Esc cancels
QTest.keyClick(win, Qt.Key.Key_Escape)
assert not win.mode.axis_tool.picking and win.doc.axes == a2
print("select new: ok")

# ================================================================ save the template, reopen it
template_path = os.path.join(tmp, "t.pcg_tmpl")
save_to[:] = [template_path]
win.save_as()
assert os.path.isfile(template_path) and not win.doc.modified and "t.pcg_tmpl" in win.windowTitle()
print("save template: ok")

win2 = main_window.MainWindow()
win2.show()
win2.open_file(TEMPLATE_FILE, template_path)
settle()
assert win2.state == State.LOAD_LINE_EDIT and win2.doc.axes == a2
assert "Untitled load line graph" in win2.windowTitle() and not win2.doc.modified
assert top_menus(win2) == {"File", "Load Line", "View", "Help"}, top_menus(win2)
assert not hasattr(win2.mode, "axis_tool")  # no axis editing once the template is opened
assert len(win2.scene.items()) > 1  # the overlays were drawn
print("open template: ok")

# ================================================================ load line, save, reopen
answers[:] = [[2.0, 300.0]]
win2.draw_resistor_load_line()
assert win2.doc.load_line == {"kind": "resistor", "ra_kohm": 2.0, "b_plus_v": 300.0} and win2.doc.modified
graph_path = os.path.join(tmp, "g.pcg")
save_to[:] = [graph_path]
win2.save_as()
assert os.path.isfile(graph_path) and "g.pcg" in win2.windowTitle()

win3 = main_window.MainWindow()
win3.show()
win3.open_file(GRAPH_FILE, graph_path)
settle()
assert win3.state == State.LOAD_LINE_EDIT and win3.doc.load_line == win2.doc.load_line
assert "g.pcg" in win3.windowTitle()
win3.clear_load_line()
assert win3.doc.load_line is None
print("load line: ok")

# ================================================================ drawing from the template state, and closing
answers[:] = [[3.0]]
win.draw_constant_current_load_line()  # the saved template moves on to an untitled load line graph
assert win.state == State.LOAD_LINE_EDIT and "Untitled load line graph" in win.windowTitle()
assert win.doc.load_line == {"kind": "current", "current_ma": 3.0} and not hasattr(win.mode, "axis_tool")
assert top_menus(win) == {"File", "Load Line", "View", "Help"}, top_menus(win)
print("draw from template: ok")

win4 = main_window.MainWindow()
win4.show()
win4.open_file(IMAGE_FILE, image_path)
settle()
assert top_menus(win4) == {"File", "Template", "Load Line", "View", "Help"}
win4.close_file()
settle()
assert win4.state == State.EMPTY and top_menus(win4) == {"File", "Help"}, top_menus(win4)
print("close: ok")

assert not boxes, boxes
print("ALL OK")
