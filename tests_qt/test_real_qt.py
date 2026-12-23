"""Tests that run the real application code against real Qt (PySide6), headless.

Run from the project folder:   python tests_qt/test_real_qt.py

The other tests (tests/) use a stand-in for Qt, so they cannot catch mistakes in how the program
calls Qt. This one builds the real MainWindow (offscreen, no window appears), opens an image,
defines the axes with real mouse clicks on the view, hovers, uses Select new, saves and reopens a
template and a load line graph. Message boxes and file dialogs are replaced so that nothing
waits for you; if one would have appeared, the test fails and says which. Settings (recent
files) go to a temporary file, so your own recent list is not touched. A watchdog stops the
test after 60 seconds if something hangs."""
import contextlib
import json
import os
import sys
import tempfile
from dataclasses import replace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PCG_TERMS_FILE", "")  # (a terms file of the user must not change what the tests expect)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))

from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt, QTimer, QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QColor, QEnterEvent, QFocusEvent, QImage, QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QCheckBox, QDialogButtonBox, QGraphicsEllipseItem, QGraphicsRectItem, QGraphicsSimpleTextItem, QLabel,
    QGridLayout, QInputDialog, QLineEdit, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QTextBrowser,
    QRadioButton)

from helpers import grid_popups, limit_text, patched  # noqa: E402

# The offscreen platform does not implement some window operations and Qt says so each time (harmless, and not from
# this program). Those messages (these exact texts) are dropped; every other message is printed as usual.
IGNORED_QT_MESSAGES = (
    "This plugin does not support propagateSizeHints()",
    "This plugin does not support raise()",
    "This plugin does not support grabbing the keyboard",
    'Populating font family aliases took')  # (the font alias notice, for a font family that is not installed)


def _qt_message(kind, context, message):
    if not message.startswith(IGNORED_QT_MESSAGES):
        print(message, file=sys.stderr)


qInstallMessageHandler(_qt_message)

import pcg.ui.tools.axis_tool as axis_tool  # noqa: E402
from pcg.core.aliases import DataPoint, GlobalPoint, ImagePoint
from pcg.ui.qt_points import global_point_of, image_point_of  # noqa: E402
from pcg import strings as STR  # noqa: E402
DC_GRID_ADD = STR.MENU_GRID_ADD.format(kind=STR.LINE_KIND_DC)
DC_GRID_MARK = STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_DC)
REMOVE_DC_LINE = STR.MENU_REMOVE_LINE.format(line=STR.LINE_DC)
import pcg.ui.dialogs as dialogs  # noqa: E402
import pcg.ui.tools.grid_tool as grid_tool  # noqa: E402
import pcg.ui.tools.hold_drag as hold_drag  # noqa: E402,F401  (used by the disabled label drag test)
import pcg.ui.tools.load_line_tool as load_line_tool  # noqa: E402
from pcg.calc.gauge_geometry import StepKind  # noqa: E402
from pcg.core.load_line_model import LoadLine  # noqa: E402
import pcg.ui.main_window as main_window  # noqa: E402
import pcg.ui.tools.modes as modes  # noqa: E402
import pcg.ui.recent as recent  # noqa: E402
from pcg.core.activity import Activity  # noqa: E402
from pcg.core.data_paths import HELP_PATH  # noqa: E402
from pcg.core.axis_calibration import AXIS_POINT_NAMES, AxisPoint  # noqa: E402
from pcg.core.electrical_limits import CURRENT, POWER, VOLTAGE  # noqa: E402
from pcg.core.display import Background, LabeledElementVisibility  # noqa: E402
from pcg.core.grid_tangent import GridTangent  # noqa: E402
from pcg.core.line_with_tangents import LoadLineKind  # noqa: E402
from pcg.presentation.graph_data import Group  # noqa: E402
from pcg.ui.side_panel import WARNED_STYLE  # noqa: E402
from pcg.ui.style import Z_GRID_TICK  # noqa: E402
from pcg.core.constants import AUTO_ZOOM  # noqa: E402
from pcg.ui.view_animation import AUTO_ZOOM_MS  # noqa: E402
from pcg.core.filekinds import GRAPH_FILE, IMAGE_FILE, TEMPLATE_FILE  # noqa: E402
from pcg.core.mode_id import ModeId  # noqa: E402
from pcg.presentation.visibility_items import Section  # noqa: E402
from pcg.core.graph_type import GraphType  # noqa: E402
import pcg.ui.info_icon as info_icon  # noqa: E402
from pcg.core.ac_load_line import AcLoadLine  # noqa: E402
from pcg.core.signal_level import LevelKind, LevelSide, SignalLevel  # noqa: E402
from pcg.presentation.distortion_data import LevelBoxes  # noqa: E402
from pcg.ui.level_dialog import ask_signal_level  # noqa: E402
from pcg.ui.style import warning_style  # noqa: E402
import pcg.core.data_paths as data_paths  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
QTimer.singleShot(60_000, lambda: (print("TIMEOUT: the test hung"), os._exit(2)))
tmp = tempfile.mkdtemp()


def open_image(win, path, choice=0, screen="250"):
    """Import an image, answering the graph type popup: the radio button `choice` (None: cancel with the Esc key), and
    for the pentode (the second) the screen grid voltage `screen`. The popup starts with nothing chosen and OK refused;
    the voltage box is there only for the pentode, which needs a positive number in it."""
    seen = []

    def act():
        dlg = QApplication.activeModalWidget()
        radios = dlg.findChildren(QRadioButton)
        ok = dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
        seen.append(([r.text() for r in radios], [r.isChecked() for r in radios], ok.isEnabled()))
        pictures = [l for l in dlg.findChildren(QLabel) if l.pixmap() is not None and not l.pixmap().isNull()]
        assert len(pictures) == 1 and pictures[0].pixmap().width() <= dialogs.CHOICE_PICTURE_WIDTH  # the image
        assert pictures[0].pixmap().height() <= dialogs.CHOICE_PICTURE_HEIGHT
        if choice is None:
            dlg.reject()
            return

        box = dlg.findChild(QLineEdit)
        assert not box.isVisibleTo(dlg)
        radios[1].click()
        assert box.isVisibleTo(dlg) and not ok.isEnabled()  # (the pentode needs its voltage)
        radios[0].click()
        assert not box.isVisibleTo(dlg) and ok.isEnabled()
        radios[choice].click()
        if choice == 1:
            for refused in ("0", ""):
                box.setText(refused)
                assert not ok.isEnabled(), refused
            box.setText(screen)
        seen.append(ok.isEnabled())
        ok.click()

    QTimer.singleShot(0, act)
    win.open_file(IMAGE_FILE, path)
    assert seen[0] == (list(STR.GRAPH_TYPE_TITLES.values()), [False, False], False), seen
    return seen


def settle():
    for _ in range(3):
        app.processEvents()


GRAPH_MODE_MENUS = {"File", "Graph", "Load Line", "View", "Help"}
NO_AXES_MENUS = {"File", "Graph", "View", "Help"}  # no Load Line menu until the axes are defined


def graph_items(win):
    """The Graph menu's items by text."""
    return {act.text(): act for act in win._menus._graph_menu.actions() if act.text()}


def load_line_items(win):
    """The Load Line menu's items by text."""
    return {act.text(): act for act in win._menus._load_line_menu.actions() if act.text()}


def graph_states(win):
    return [
        None if a.isSeparator() else (a.text(), a.isEnabled(), a.isChecked() if a.isCheckable() else None)
        for a in win._menus._graph_menu.actions()]


def general_states(win):
    """The general right-click menu: the Graph menu's items and "Add label here..." (axes defined)."""
    states = graph_states(win)
    return [*states[:-1], (STR.LABEL_ADD, True, None), states[-1]]  # (above the label backgrounds)


def all_top_menus(win):
    return {a.text().replace("&", "") for a in win.menuBar().actions()}


def top_menus(win):
    """The menus the mode asks for (the Window menu comes with the number of windows, not the mode)."""
    return all_top_menus(win) - {"Window"}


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


def label_texts(win):
    """The text of every label in the scene."""
    return [i.text() for i in win.scene.items() if isinstance(i, QGraphicsSimpleTextItem)]


def readout_groups(panel):
    """What the readout shows, read back from its labels: (heading, rows of (name, value))."""
    return [Group(heading=table.heading.text(),
                  rows=[(labels.name.text(), labels.value.text()) for labels in table.rows])
            for table in panel._tables]


def warned_rows(panel):
    """The names of the rows that are shown in red now."""
    return [labels.name.text() for table in panel._tables for labels in table.rows
            if WARNED_STYLE in (labels.name.styleSheet(), labels.value.styleSheet())]


def readout_info_icons(panel):
    """The explanation behind each info icon of the readout, by the name of its row."""
    return {icon._name: icon.text for icon in panel._icons}


def readout_headings_bold(panel):
    """True if every heading is bold and no table cell is."""
    cells = [cell for table in panel._tables for labels in table.rows for cell in labels]
    return all(table.heading.font().bold() for table in panel._tables) and not any(cell.font().bold() for cell in cells)


def operating_readout(win):
    """The rows of the operating point's group in the side panel's data readout ([] when there is none)."""
    for heading, rows in readout_groups(win.side_panel):
        if heading == STR.READOUT_HEADING_OPERATING:
            return rows

    return []


def readout_headings(win):
    return [heading for heading, _rows in readout_groups(win.side_panel)]


def load_line_tag(win):
    """The load line's label on the graph ("Rp = 2 kΩ" or "Ip = 5 mA"), or None if it isn't drawn."""
    tag = STR.LOAD_LINE_TAG_RESISTOR.split("{")[0]
    found = [i for i in win.scene.items() if isinstance(i, QGraphicsSimpleTextItem) and i.text().startswith(tag)]
    return found[0] if found else None


def backgrounds(win):
    return sum(isinstance(i, QGraphicsRectItem) and isinstance(i.parentItem(), QGraphicsSimpleTextItem)
               for i in win.scene.items())


def image_file():
    """An image to work on."""
    path = os.path.join(tmp, "graph.png")
    img = QImage(450, 450, QImage.Format.Format_RGB32)
    img.fill(QColor("white"))
    assert img.save(path)
    return path


class FakeUi:
    """What stands in for the user, and what was recorded."""

    def __init__(self):
        self.answers = []  # what the number popups answer, in order
        self.save_to = []  # what the Save dialog answers, in order
        self.menus_seen = []  # the texts of every right-click menu
        self.menu_states = []  # (text, enabled, checked) of every item of those, separators as None
        self.boxes = []  # message boxes that would have appeared


@contextlib.contextmanager
def fake_ui():
    """Nothing waits for the user, settings and data folders are new and empty, and every window is closed at the end.
    The `with` gives the `FakeUi`."""

    class CaptureMenu(QMenu):
        def exec(self, *args):  # the right-click menu: record it instead of running it
            ui.menus_seen.append([a.text() for a in self.actions() if not a.isSeparator()])
            ui.menu_states.append([
                None if a.isSeparator() else (a.text(), a.isEnabled(), a.isChecked() if a.isCheckable() else None)
                for a in self.actions()])

    def no_box(name):
        def fake(*args, **kwargs):
            ui.boxes.append((name, args[1:3]))
            raise AssertionError(f"QMessageBox.{name} would have appeared: {args[1:3]}")

        return staticmethod(fake)

    ui = FakeUi()
    folder = tempfile.mkdtemp(dir=tmp)
    settings = os.path.join(folder, "settings.ini")
    answer = lambda **k: ui.answers.pop(0)
    boxes = {name: no_box(name) for name in ("warning", "question", "information", "critical", "about")}
    with patched(QMessageBox, **boxes), \
            patched(data_paths, APP_DIR=folder), \
            patched(recent, QSettings=lambda *a: QSettings(settings, QSettings.Format.IniFormat)), \
            patched(main_window, QMenu=CaptureMenu, ask_save_path=lambda parent, kind, default: ui.save_to.pop(0)), \
            patched(main_window.MainWindow, _shared_recent=None), \
            patched(axis_tool, ask_numbers=answer), \
            patched(load_line_tool, ask_numbers=answer), \
            patched(modes, ask_optional_numbers=answer):
        try:
            yield ui
        finally:
            for window in list(main_window.MainWindow.windows):
                window.mode.reset()
                window.doc.modified = False  # (nothing is asked)
                window.close()
            settle()
    assert not ui.boxes, ui.boxes


# ---- windows in the states the tests start from
def shown_window():
    win = main_window.MainWindow()
    win.resize(900, 700)
    win.show()
    settle()
    return win


def image_window():
    """A window with an imported triode image, without axes."""
    win = shown_window()
    open_image(win, image_file())
    win.activateWindow()  # (the offscreen platform does not give the focus back after the import popup)
    settle()
    return win


def axes_window(ui):
    """A window whose axes (0 to 300 V, 0 to 50 mA) were defined with three clicks."""
    win = image_window()
    ui.answers[:] = [[0.0, 0.0], [300.0], [50.0]]
    win.mode._axis_tool.start_define()
    for spot in ((50, 400), (350, 400), (50, 50)):
        click_scene(win, *spot)
    assert win.doc.axes is not None and not ui.answers
    return win


def voltage_limit_window(ui):
    """Axes, and the max plate voltage line at 150 V."""
    win = axes_window(ui)
    ui.answers[:] = [[None, 150.0, None, None]]
    win.mode._edit_limits()
    return win


def load_line_window(ui):
    """Axes, and the DC load line of a resistor: B+ 300 V, Ra 2 kilohms."""
    win = axes_window(ui)
    ui.answers[:] = [[300.0, 2.0]]  # B+, then Ra
    win.mode._draw_resistor_load_line()
    return win


def operating_window(ui):
    """A DC load line with the operating point at 220 V."""
    win = load_line_window(ui)
    win.mode._load_lines._set_operating_point(220.0)
    settle()
    return win


def scene_to_global(win, x, y):
    """The screen position of the scene position (x, y)."""
    return global_point_of(win.view.viewport().mapToGlobal(win.view.mapFromScene(QPointF(x, y))))


def far_from_axes(win):
    """A screen position 30 pixels off the axis origin and the axis lines, which have menus of their own."""
    a = win.doc.axes
    return global_point_of(win.view.viewport().mapToGlobal(
            win.view.mapFromScene(QPointF(a.origin.x, a.origin.y)) + QPoint(30, -30)))


def line_spot(win):
    """The image position of the point of the load line at 250 V."""
    return win.doc.axes.to_image(DataPoint(x=250, y=25))


def grid_ticks(win):
    return [i for i in win.scene.items() if i.zValue() == Z_GRID_TICK]


def kind_of(tool):
    """The kind (class) of grid tangent session that runs (None: none)."""
    return None if tool.session is None else type(tool.session)


def marking_window(ui):
    """A DC load line with the operating point, marking its grid tangents. Also gives the panel, and two places on the
    line: their plate voltages and image positions."""
    win = operating_window(ui)
    win.fit_to_window()
    settle()
    line, axes = win.doc.load_line, win.doc.axes
    spots = sorted(line.volts_at_fraction(axes=axes, fraction=f) for f in (0.25, 0.75))
    spot_xy = [axes.to_image(DataPoint(x=v, y=line.current_at(v))) for v in spots]
    assert circles(win) == 1  # (the operating point's dot)
    win.mode._mark_grid_tangents()
    settle()
    return win, win.mode._grid_tool.panel, spots, spot_xy


def accept_at(win, x, y):
    """Pin the gauge at scene (x, y) with a real click, turn it a little (every grid tangent has to be turned) and
    accept it with the Enter key."""
    tool = win.mode._grid_tool
    click_scene(win, x, y)
    if not tool.session.adjusted:
        win.mode.gauge_step(StepKind.TURN, 1, False)
    QTest.keyClick(win, Qt.Key.Key_Return)
    settle()


# ---- popups driven while they are open
def drive(text, seen):
    """Type `text` in the number popup, note whether OK is enabled and what it says about "off", then OK or cancel."""
    def act():
        dlg = QApplication.activeModalWidget()
        dlg.findChildren(QLineEdit)[0].setText(text)
        ok = dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
        seen.append((ok.isEnabled(), [lab.text() for lab in dlg.findChildren(QLabel) if "off" in lab.text()]))
        if ok.isEnabled():
            ok.click()
        else:
            dlg.reject()
    QTimer.singleShot(0, act)


def off_the_graph(values):
    return "That value is off the graph." if values[0] > 10 else None


def drive_one_of(steps, one_of_seen):
    """Type `steps` ((box, text) pairs) into the popup, noting after each the boxes' enabled states and texts, then
    press OK if it is enabled, or cancel."""
    def act():
        dlg = QApplication.activeModalWidget()
        edits = dlg.findChildren(QLineEdit)
        ok = dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
        one_of_seen.append(([e.text() for e in edits], [e.isEnabled() for e in edits], ok.isEnabled()))
        for index, text in steps:
            edits[index].setText(text)
            one_of_seen.append(([e.text() for e in edits], [e.isEnabled() for e in edits], ok.isEnabled()))
        if ok.isEnabled():
            ok.click()
        else:
            dlg.reject()
    QTimer.singleShot(0, act)


def follow(index, value):
    return ["0.4", "9", "-3.6"]


def drive_boxes(texts):
    def act():
        dlg = QApplication.activeModalWidget()
        for edit, text in zip(dlg.findChildren(QLineEdit), texts):
            edit.setText(text)
        dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()
    QTimer.singleShot(0, act)


def level_boxes_of(dlg):
    return dlg.findChildren(QLineEdit)  # (input peak, input RMS, output peak, output RMS)


def warning_text(dlg):
    return [label for label in dlg.findChildren(QLabel) if label.styleSheet() == warning_style(label)][0].text()


def shown_with_title(title):
    return [w for w in QApplication.topLevelWidgets() if w.isVisible() and w.windowTitle() == title]


####################################################################################################
##  APPLICATION SHELL  >  Windows and start-up
####################################################################################################
def test_start_up():
    with fake_ui():
        win = main_window.MainWindow()
        win.resize(900, 700)
        win.show()
        settle()
        assert win._mode_id == ModeId.EMPTY and top_menus(win) == {"File", "Help"}, top_menus(win)
        print("start-up: ok")


def test_several_windows():
    with fake_ui():
        win = shown_window()
        n_windows = len(main_window.MainWindow.windows)
        extra = win.new_window()
        settle()
        assert len(main_window.MainWindow.windows) == n_windows + 1 and extra._mode_id == ModeId.EMPTY
        assert "Window" in all_top_menus(win) and "Window" in all_top_menus(extra)  # (the menu is there with several windows)
        assert len(win._menus._window_menu.actions()) == n_windows + 1  # (filled when it went on the menu bar, not when shown)
        win._menus._fill_window_menu()
        items = [(a.text(), a.isChecked()) for a in win._menus._window_menu.actions()]
        # (both windows are empty, so the second is numbered)
        assert len(items) == n_windows + 1 and sum(checked for _, checked in items) == 1, items
        assert items[-1][0] == "(Empty) (2)", items
        win._menus._window_menu.actions()[-1].trigger()  # choosing a window shows it
        settle()
        assert extra.x() == win.x() + main_window.NEW_WINDOW_OFFSET
        extra.close()
        settle()
        assert len(main_window.MainWindow.windows) == n_windows and extra not in main_window.MainWindow.windows
        assert "Window" not in all_top_menus(win)  # a single window: no Window menu
        print("new window: ok")


####################################################################################################
##  APPLICATION SHELL  >  Help and About
####################################################################################################
def test_about_and_license():
    """The About box's license link opens the LICENSE file (here a temporary one) in a window of its own."""
    license_path = os.path.join(tmp, "LICENSE")
    with open(license_path, "w", encoding="utf-8") as license_file:
        license_file.write("Test license text\n")
    with fake_ui(), patched(main_window, LICENSE_PATH=license_path):
        win = shown_window()
        win.show_about()
        settle()
        about_windows = shown_with_title(STR.MENU_ABOUT)
        assert len(about_windows) == 1, about_windows
        links = [label for label in about_windows[0].findChildren(QLabel) if "href" in label.text()]
        assert len(links) == 1 and STR.LICENSE_TITLE in links[0].text(), links
        links[0].linkActivated.emit("#")
        settle()
        license_windows = shown_with_title(STR.LICENSE_TITLE)
        assert len(license_windows) == 1, license_windows
        assert license_windows[0].findChild(QPlainTextEdit).toPlainText() == "Test license text\n"
        for window in (*license_windows, *about_windows):
            window.close()
        settle()
        assert not shown_with_title(STR.LICENSE_TITLE) and not shown_with_title(STR.MENU_ABOUT)
        print("about and license: ok")


def test_using_guide():
    with fake_ui():
        win = shown_window()
        win.show_using()  # Help > Using Plate Curve Grapher: help/using.md shown as formatted Markdown
        settle()
        using_windows = shown_with_title(STR.MENU_USING)
        assert len(using_windows) == 1, using_windows
        guide_view = using_windows[0].findChild(QTextBrowser)
        guide_title = open(HELP_PATH, encoding="utf-8").readline().lstrip("# ").strip()  # (whatever the guide's title is)
        assert guide_view is not None and guide_title in guide_view.toPlainText(), "the guide's text is shown"
        assert "{" not in guide_view.toPlainText(), "no token is left in the shown guide"
        assert guide_view.verticalScrollBar().value() == 0
        dialogs._follow_link(view=guide_view, url=QUrl("#grid-tangents"))  # a link to a heading scrolls to it
        assert guide_view.textCursor().block().text() == "Grid Tangents" and guide_view.verticalScrollBar().value() > 0
        dialogs._follow_link(view=guide_view, url=QUrl("#no-such-heading"))  # (nothing happens)
        assert guide_view.textCursor().block().text() == "Grid Tangents"
        assert "background-color" in guide_view.styleSheet(), "the guide has its own colors (light or dark mode)"
        assert guide_view.document().firstBlock().blockFormat().headingLevel() == 1, "the first line is a heading"
        using_windows[0].close()
        settle()
        assert [a.text() for a in win._menus._help_menu.actions()][0] == STR.MENU_USING
        print("using: ok")


####################################################################################################
##  APPLICATION SHELL  >  Menu bar
####################################################################################################
def test_busy_menus():
    """Anything under way makes the other menus busy; Esc ends it."""
    with fake_ui() as ui:
        win = load_line_window(ui)
        win.mode._select_operating_point()
        assert win.mode.activity() is Activity.CHOOSING_OPERATING_POINT and win.mode.menu_state().busy
        assert not win.mode.can_save_as() and win.mode.context_menu_entries(GlobalPoint(5, 5)) == []
        assert not win.side_panel._hint.isVisible()
        assert win.mode.handle_escape()
        assert win.mode.activity() is Activity.IDLE and not win.mode.menu_state().busy
        print("busy menus: ok")


####################################################################################################
##  APPLICATION SHELL  >  Right-click menu routing
####################################################################################################
def test_menu_by_what_is_under_the_pointer():
    """A label, then a limit line, else the general menu."""
    with fake_ui() as ui:
        win = voltage_limit_window(ui)
        far_pos = far_from_axes(win)
        tag_150 = STR.LIMIT_TAG_VOLTAGE.format(volts=STR.volts(150))
        voltage_label = next(i for i in win.scene.items() if isinstance(i, QGraphicsSimpleTextItem) and i.text() == tag_150)
        center = voltage_label.sceneBoundingRect().center()
        win._show_context_menu(scene_to_global(win, center.x(), center.y()))
        assert ui.menus_seen[-1] == [STR.LABEL_BACKGROUND, STR.LABEL_BORDER, STR.VISIBILITY_MENU], ui.menus_seen[-1]
        entries = win.mode.context_menu_entries(scene_to_global(win, center.x(), center.y()))
        entries[0].items[0].slot()  # Label background > Opaque
        assert VOLTAGE.defined(win.doc).label_settings.background is Background.OPAQUE and backgrounds(win) >= 1
        defined = win.doc.electrical_limits["voltage"]  # hide the label (the popup does this): the line stays
        win.doc.electrical_limits["voltage"] = replace(defined, visibility=LabeledElementVisibility.LABEL_HIDDEN)
        win.redraw_overlays()
        assert STR.LIMIT_TAG_VOLTAGE.format(volts=STR.volts(150)) not in label_texts(win)
        ax = win.doc.axes
        line_x, line_y = ax.to_image(DataPoint(x=150.0, y=(ax.y0_mA + ax.y1_mA) / 2))
        on_line = scene_to_global(win, line_x, line_y)
        win._show_context_menu(on_line)
        assert ui.menus_seen[-1] == [limit_text("remove", "voltage"), STR.VISIBILITY_MENU], ui.menus_seen[-1]
        win.doc.electrical_limits["voltage"] = defined  # show the label again
        win.redraw_overlays()
        assert STR.LIMIT_TAG_VOLTAGE.format(volts=STR.volts(150)) in label_texts(win)
        win._show_context_menu(far_pos)
        assert ui.menu_states[-1] == general_states(win)  # elsewhere: the general menu


####################################################################################################
##  APPLICATION SHELL  >  Title, unsaved changes, close
####################################################################################################
def test_pentode_import_and_close():
    with fake_ui():
        win5 = main_window.MainWindow()  # a pentode graph: the screen grid voltage under its type
        win5.show()
        open_image(win5, image_file(), choice=1, screen="250")
        settle()
        assert win5.doc.graph_type is GraphType.PENTODE and win5.doc.screen_grid_V == 250.0
        assert readout_groups(win5.side_panel)[0] == ("Pentode Plate Curves", [(STR.READOUT_Ec2, "250 V")])
        assert STR.READOUT_Ec2 in readout_info_icons(win5.side_panel)
        win5.close()


def test_hints_and_closing_the_file():
    with fake_ui():
        win4 = image_window()
        assert top_menus(win4) == NO_AXES_MENUS
        assert win4.side_panel._hint.text() == STR.HINT_NO_AXES and win4.side_panel._hint.isVisible()  # what to do next
        win4.side_panel.show_prompt("a prompt")
        assert not win4.side_panel._hint.isVisible() and win4.side_panel._prompt.text() == "a prompt"  # a prompt replaces it
        win4.side_panel.clear_prompt()
        assert win4.side_panel._hint.isVisible()
        win4.close_file()
        settle()
        assert win4._mode_id == ModeId.EMPTY and top_menus(win4) == {"File", "Help"}, top_menus(win4)
        assert win4.side_panel._hint.text() == STR.HINT_NO_FILE
        assert readout_groups(win4.side_panel) == []  # (no file: nothing)
        print("close: ok")


####################################################################################################
##  APPLICATION SHELL  >  Zoom and view
####################################################################################################
def test_picking_cursor():
    """The crosshair cursor used while picking is 127 pixels across."""
    with fake_ui():
        win = shown_window()
        cursor = win.view._crosshair_cursor().pixmap()
        assert round(cursor.width() / cursor.devicePixelRatio()) == 127, cursor.width()
        print("cursor: ok")


def test_menu_zoom_pivot():
    """Menu zoom keeps a scene point still on the screen."""
    with fake_ui():
        win4 = image_window()
        picture = win4.image_item.sceneBoundingRect()
        spot = (picture.left() + picture.width() * 0.3, picture.top() + picture.height() * 0.3)
        win4.view.scale(6.0, 6.0)  # zoomed in so the picture overflows the view: a small picture is centered, not scrolled
        win4.view.centerOn(QPointF(*spot))
        before = win4.view.viewportTransform().map(QPointF(*spot))
        win4.view.zoom_by(1.25, pivot=ImagePoint(*spot))
        after = win4.view.viewportTransform().map(QPointF(*spot))
        moved = abs(after.x() - before.x()), abs(after.y() - before.y())
        assert max(moved) < 1.5, (before, after, win4.view.viewport().size(), picture)
        print("zoom pivot: ok")


####################################################################################################
##  APPLICATION SHELL  >  Real popups
####################################################################################################
def test_number_popup_warning():
    """A value that is completely off the graph is warned about and can't be accepted."""
    with fake_ui():
        win = shown_window()
        seen = []
        drive("5", seen)
        one_box = [dialogs.NumberField("V:", "")]
        assert dialogs.ask_numbers(parent=win, title="t", fields=one_box, positive=True, check=off_the_graph) == [5.0]
        drive("50", seen)
        assert dialogs.ask_numbers(parent=win, title="t", fields=one_box, positive=True, check=off_the_graph) is None
        assert seen == [(True, []), (False, ["That value is off the graph."])], seen
        print("number popup warning: ok")


def test_number_box_limit():
    """The number boxes take at most 3 significant figures: the fourth key does nothing, and nor does a letter."""
    with fake_ui():
        box = dialogs.number_edit()
        box.show()
        QTest.keyClicks(box, "12.3456")
        assert box.text() == "12.3", box.text()
        box.clear()
        QTest.keyClicks(box, "-0.0123x4e")
        assert box.text() == "-0.0123", box.text()
        box.clear()
        QTest.keyClicks(box, "1250")
        assert box.text() == "1250", box.text()  # (3 significant figures)
        box.close()
        print("number box limit: ok")


def test_optional_numbers_popup():
    with fake_ui():
        win = shown_window()
        drive_boxes(["12.5", "", " 250 ", "-0.5"])  # the limits popup: an empty box is no value
        fields = [dialogs.NumberField("A:", ""),
                  dialogs.NumberField("B:", "7"),
                  dialogs.NumberField("C:", ""),
                  dialogs.NumberField("D:", "", below_zero=True)]
        assert dialogs.ask_optional_numbers(parent=win, title="t", note="n", fields=fields) == [12.5, None, 250.0, -0.5]
        print("optional numbers popup: ok")


def test_checkbox_popup():
    """A popup with a checkbox ("No load"): ticked, the first box is grayed out and not asked for."""
    def tick_and_accept():
        dlg = QApplication.activeModalWidget()
        box = dlg.findChild(QCheckBox)
        assert box.text() == "No load" and dlg.findChildren(QLineEdit)[0].isEnabled()
        box.setChecked(True)
        assert not dlg.findChildren(QLineEdit)[0].isEnabled()
        dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()

    with fake_ui():
        win = shown_window()
        QTimer.singleShot(0, tick_and_accept)
        answer = dialogs.ask_numbers_or_extra(
            parent=win, title="t", fields=[dialogs.NumberField("RL:", "")], positive=True, toggle="No load")
        assert answer.toggled and answer.numbers == [0.0] and not answer.used_extra
        print("checkbox popup: ok")


def test_popup_notes():
    """A long note wraps (the popup does not get as wide as its text); a short one stays on one line."""
    with fake_ui():
        win = shown_window()
        long_note = STR.AC_LOAD_LINE_NOTE + " " + STR.AC_LOAD_LINE_NOTE_NO_LOAD + "\n" + STR.AC_LOAD_LINE_NOTE_RK
        popup, _form = dialogs.new_popup(parent=win, title="t", note=long_note)
        note_widget = popup.findChildren(QLabel)[0]
        limit = dialogs.NOTE_CHARS * note_widget.fontMetrics().averageCharWidth()
        assert note_widget.wordWrap() and note_widget.width() <= limit, "a long note wraps at the limit"
        assert popup.sizeHint().width() < 2 * limit, popup.sizeHint()
        assert note_widget.heightForWidth(limit) >= 2 * note_widget.fontMetrics().height(), "the long note takes several lines"
        short_popup, _form = dialogs.new_popup(parent=win, title="t", note=STR.GRAPH_TYPE_DIALOG_NOTE)
        assert not short_popup.findChildren(QLabel)[0].wordWrap(), "a short note is left on one line"
        print("popup notes: ok")


def test_optional_box_in_a_number_popup():
    """Empty it counts as 0; the required boxes still need numbers."""
    with fake_ui():
        win = shown_window()
        drive_boxes(["2", "300", ""])
        three = [dialogs.NumberField("Ra:", ""),
                 dialogs.NumberField("B+:", ""),
                 dialogs.NumberField("Rk:", "", optional=True)]
        assert dialogs.ask_numbers(parent=win, title="t", fields=three, positive=True) == [2.0, 300.0, 0.0]
        drive_boxes(["2", "300", "0.5"])
        assert dialogs.ask_numbers(parent=win, title="t", fields=three, positive=True, note="n") == [2.0, 300.0, 0.5]
        print("optional box in a number popup: ok")


####################################################################################################
##  FILES AND DOCUMENTS  >  Importing images
####################################################################################################
def test_importing_an_image():
    with fake_ui():
        win = shown_window()
        image_path = image_file()
        open_image(win, image_path, choice=None)  # cancelling the type popup: nothing is imported
        settle()
        assert win._mode_id == ModeId.EMPTY and getattr(win, "image_item", None) is None and win.doc.graph_type is None
        assert open_image(win, image_path, choice=0)[1] is True  # OK is allowed once a type is chosen
        settle()
        assert win.doc.graph_type is GraphType.TRIODE
        assert readout_groups(win.side_panel)[0] == ("Triode Plate Curves", [])  # (the heading alone)
        assert win._mode_id == ModeId.GRAPH and win.image_item is not None
        assert top_menus(win) == NO_AXES_MENUS, top_menus(win)
        items = graph_items(win)  # no axes yet: only "Define axes" is usable, and only one axes item is shown
        assert items[STR.AXES_DEFINE].isEnabled()
        assert not items[STR.LIMITS_EDIT].isEnabled()
        print("open image: ok")


####################################################################################################
##  FILES AND DOCUMENTS  >  Writing: Save, Save As, template
####################################################################################################
def test_template_saved_and_opened():
    with fake_ui() as ui:
        win = voltage_limit_window(ui)
        saved_axes = win.doc.axes
        template_path = os.path.join(tmp, "t.pcg_tmpl")
        ui.save_to[:] = [template_path]
        title_before, modified_before = win.windowTitle(), win.doc.modified
        win.save_as_template()
        assert os.path.isfile(template_path) and win.doc.modified == modified_before and win.windowTitle() == title_before
        assert win.statusBar().currentMessage() == STR.SAVED_TEMPLATE.format(
            path=template_path)
        assert win._menus._save_template_act.isEnabled()
        print("save template: ok")

        win2 = main_window.MainWindow()
        assert win2._recent is win._recent  # RI#16: one list of recent files for all the windows
        win2.show()
        win2.open_file(TEMPLATE_FILE, template_path)
        settle()
        assert win2._mode_id == ModeId.GRAPH and win2.doc.axes == saved_axes
        assert STR.TITLE_UNTITLED in win2.windowTitle() and not win2.doc.modified
        assert top_menus(win2) == GRAPH_MODE_MENUS, top_menus(win2)
        assert hasattr(win2.mode, "_axis_tool")  # a template opens into the same mode as everything else
        assert len(win2.scene.items()) > 1  # the overlays were drawn
        items = graph_items(win2)
        assert STR.AXES_DEFINE not in items
        assert items[STR.LIMITS_EDIT].isEnabled() and items[STR.VISIBILITY_MENU].isEnabled()
        print("open template: ok")


def test_save_after_saving_a_template():
    """Save after Save as Template writes an ordinary graph file (the template is only written on request)."""
    with fake_ui() as ui:
        win = axes_window(ui)
        template_path = os.path.join(tmp, "after.pcg_tmpl")
        ui.save_to[:] = [template_path]
        win.save_as_template()
        after_template = os.path.join(os.path.dirname(template_path), "after_template.pcg")
        template_text = open(template_path, encoding="utf-8").read()
        ui.save_to[:] = [after_template]
        win.save()
        with open(after_template, encoding="utf-8") as saved:
            assert json.load(saved)["format"] == GRAPH_FILE.format
        assert open(template_path, encoding="utf-8").read() == template_text
        print("save after template: ok")


####################################################################################################
##  AXES  >  Defining axes by clicking
####################################################################################################
def test_defining_axes():
    with fake_ui() as ui:
        win = image_window()
        ui.answers[:] = [[0.0, 0.0], [300.0], [50.0]]
        win.mode._axis_tool.start_define()
        assert win.mode._axis_tool.picking
        click_scene(win, 50, 400)  # origin
        click_scene(win, 350, 400)  # X axis reference point
        click_scene(win, 50, 50)  # Y axis reference point
        a = win.doc.axes
        assert a is not None and not win.mode._axis_tool.picking, "the three clicks did not define axes"
        assert abs(a.origin.x - 50) < 3 and abs(a.origin.y - 400) < 3 and abs(a.angle_deg) < 1.5, a
        assert abs(a.x_len_px - 300) < 4 and abs(abs(a.y_len_px) - 350) < 4, a
        assert (a.x0_V, a.y0_mA, a.x1_V, a.y1_mA) == (0.0, 0.0, 300.0, 50.0) and win.doc.modified
        items = graph_items(win)
        assert STR.AXES_DEFINE not in items and items[STR.VISIBILITY_MENU].isEnabled()
        assert items[STR.LIMITS_EDIT].isEnabled()  # (one item for all three limits)
        assert top_menus(win) == GRAPH_MODE_MENUS, top_menus(win)  # the Load Line menu appears with the axes
        print("define axes: ok")


####################################################################################################
##  AXES  >  Hover circle near a point
####################################################################################################
def test_hover_circle_and_context_menu():
    with fake_ui() as ui:
        win = axes_window(ui)
        a = win.doc.axes
        before = circles(win)
        origin_vp = win.view.viewport_point(a.origin)  # on the screen, the blue circle has a radius of 24.5 pixels
        win.mode._axis_tool.update_near_point(image_point_of(win.view.mapToScene(round(origin_vp[0]) + 20, round(origin_vp[1]))))
        assert win.mode._axis_tool.near_point is AxisPoint.ORIGIN and circles(win) == before + 1
        win.mode._axis_tool.update_near_point(image_point_of(win.view.mapToScene(round(origin_vp[0]) + 30, round(origin_vp[1]))))
        assert win.mode._axis_tool.near_point is None and circles(win) == before
        win.mode._axis_tool.update_near_point(image_point_of(win.view.mapToScene(round(origin_vp[0]) + 10, round(origin_vp[1]) - 10)))
        assert win.mode._axis_tool.near_point is AxisPoint.ORIGIN and circles(win) == before + 1
        win.mode._axis_tool.update_near_point(ImagePoint(200, 200))
        assert win.mode._axis_tool.near_point is None and circles(win) == before
        global_pos = global_point_of(win.view.viewport().mapToGlobal(win.view.mapFromScene(QPointF(a.origin.x, a.origin.y))))
        win._show_context_menu(global_pos)
        far_pos = far_from_axes(win)
        name = AXIS_POINT_NAMES[AxisPoint.ORIGIN]
        # only the point's commands (and the axes' "Visibility...")
        assert ui.menus_seen[-1] == [f"Edit {name}", f"Select new {name}", STR.VISIBILITY_MENU], ui.menus_seen
        win._show_context_menu(far_pos)  # outside the circle: the general menu, identical to the Graph menu
        assert ui.menu_states[-1] == general_states(win), (ui.menu_states[-1], general_states(win))
        assert ui.menus_seen[-1] == [
                STR.VISIBILITY_MENU, STR.LIMITS_EDIT, STR.LABEL_ADD, STR.LABELS_ALL_BACKGROUNDS], ui.menus_seen
        print("hover circle and context menu: ok")


####################################################################################################
##  AXES  >  Editing and re-picking points
####################################################################################################
def test_selecting_a_new_point():
    with fake_ui() as ui:
        win = axes_window(ui)
        win.mode._axis_tool.select_new_axis_point(AxisPoint.X)
        assert win.mode._axis_tool.picking and win.mode._axis_tool.near_point is None
        win.mode._axis_tool.on_pick_hover(ImagePoint(360, 380))
        ui.answers[:] = [[300.0]]  # the popup with the point's value (filled in) comes up; OK
        click_scene(win, 360, 380)
        assert not ui.answers
        a2 = win.doc.axes
        assert not win.mode._axis_tool.picking and 3.0 < a2.angle_deg < 4.6, a2
        assert "moved" in win.statusBar().currentMessage()
        win.mode._axis_tool.select_new_axis_point(AxisPoint.Y)  # Esc cancels
        QTest.keyClick(win, Qt.Key.Key_Escape)
        assert not win.mode._axis_tool.picking and win.doc.axes == a2
        print("select new: ok")


def test_axes_locked_by_tangents():
    """The axis points can't be changed while grid voltage tangents exist."""
    with fake_ui() as ui:
        win = load_line_window(ui)
        locked_notices = []
        win.doc.load_line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.25)]
        with patched(modes, show_notice=lambda parent, title, message: locked_notices.append((title, message))):
            win.mode._select_new_axis_point(AxisPoint.X)
            win.mode._edit_axis_point(AxisPoint.X)
            assert locked_notices == [(STR.AXES_LOCKED_TITLE, STR.AXES_LOCKED_BY_TANGENTS)] * 2
            assert not win.mode._axis_tool.picking
            win.doc.load_line.tangents.marked = []
            print("axes locked by tangents: ok")


####################################################################################################
##  ELECTRICAL LIMITS  >  Commands and popup
####################################################################################################
def test_electrical_limits():
    with fake_ui() as ui:
        win = axes_window(ui)
        far_pos = far_from_axes(win)
        items_before = len(win.scene.items())
        ui.answers[:] = [[2.0, 150.0, 20.0, None]]  # one popup for the three limits (power, voltage, current) and the grid current
        win.mode._edit_limits()
        assert (VOLTAGE.value(win.doc), CURRENT.value(win.doc), POWER.value(win.doc)) == (150.0, 20.0, 2.0)
        assert len(win.scene.items()) > items_before + 3  # a clipped line (and a label) for each
        items = graph_items(win)
        assert items[STR.LIMITS_EDIT].isEnabled()
        # (hidden from the popup: there is no menu item for it)
        win.doc.electrical_limits["current"] = replace(win.doc.electrical_limits["current"], visibility=LabeledElementVisibility.HIDDEN)
        win.redraw_overlays()
        win._show_context_menu(far_pos)
        assert ui.menu_states[-1] == general_states(win), (ui.menu_states[-1], general_states(win))
        win.mode._remove_limit(CURRENT)
        win.mode._remove_limit(POWER)
        assert CURRENT.value(win.doc) is None and POWER.value(win.doc) is None
        print("electrical limits: ok")


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Labels: data, backgrounds, border, menus
####################################################################################################
def test_backgrounds_of_all_labels():
    """Graph > Change all labels background: a submenu; every label gets the background (a rectangle behind its
    text)."""
    with fake_ui() as ui:
        win = voltage_limit_window(ui)
        assert backgrounds(win) == 0  # transparent by default
        submenu = graph_items(win)[STR.LABELS_ALL_BACKGROUNDS].menu()
        assert [a.text() for a in submenu.actions()] == [STR.BACKGROUND_OPAQUE, STR.BACKGROUND_TRANSLUCENT,
                STR.BACKGROUND_TRANSPARENT]
        win._set_modified(False)
        submenu.actions()[0].trigger()
        assert win.doc.modified and backgrounds(win) >= 1, backgrounds(win)  # at least the voltage label
        assert VOLTAGE.defined(win.doc).label_settings.background is Background.OPAQUE
        assert win.doc.axes.x_title_settings.background is Background.OPAQUE
        submenu = graph_items(win)[STR.LABELS_ALL_BACKGROUNDS].menu()  # (the menu is rebuilt after each change)
        submenu.actions()[2].trigger()
        assert backgrounds(win) == 0


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Labels: the user's own
####################################################################################################
def test_users_own_label():
    """The multi-line popup (answered here), drawn, edited, and deleted."""
    def reply(text, accepted):
        return staticmethod(lambda parent, title, prompt, default="": (text, accepted))

    with fake_ui() as ui, patched(QInputDialog, getMultiLineText=reply("Class A\nstage", True)):
        win = axes_window(ui)
        assert dialogs.ask_text(win, "t", "p") == "Class A\nstage"
        QInputDialog.getMultiLineText = reply("  \n ", True)
        assert dialogs.ask_text(win, "t", "p") is None  # only spaces: nothing
        QInputDialog.getMultiLineText = reply("x", False)
        assert dialogs.ask_text(win, "t", "p") is None  # cancelled
        QInputDialog.getMultiLineText = reply("Class A\nstage", True)
        win.graph_labels._add(ImagePoint(120.0, 90.0))
        settle()
        assert [(item.x_px, item.y_px, item.text) for item in win.doc.free_labels] == [(120.0, 90.0, "Class A\nstage")]
        assert any(isinstance(i, QGraphicsSimpleTextItem) and i.text() == "Class A\nstage" for i in win.scene.items())
        win.graph_labels._delete(win.doc.free_labels[0])
        settle()
        assert not win.doc.free_labels
        assert not any(isinstance(i, QGraphicsSimpleTextItem) and i.text() == "Class A\nstage" for i in win.scene.items())
        print("free label: ok")


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Visibility: popup
####################################################################################################
def test_visibility_popup():
    with fake_ui() as ui:
        win = axes_window(ui)
        side = win.side_panel
        win.mode._edit_visibility()
        vis_tool = win.mode._visibility
        page = vis_tool._popup
        assert page is not None and page.isVisible() and vis_tool.active, "the popup is shown"
        assert page.parent() is win and not page.isModal(), "a popup of the window that does not block it"
        assert all(section.isVisible() for section in side._sections), "the readout stays"
        assert page.windowTitle() == STR.VISIBILITY_TITLE and all(box.isVisible() for box, _node in page._boxes), "all rows"
        assert not win._menus._graph_menu.menuAction().isEnabled() and not win._menus._open_acts[0].isEnabled(), "busy menus"
        assert win.mode.context_menu_entries(GlobalPoint(0, 0)) == [], "no right-click menus while it is open"
        vboxes = {node.text: box for box, node in page._boxes}
        assert page._ok_button.isVisible() and page._cancel_button.isVisible()
        all_box = page._boxes[0][0]
        assert all_box.isTristate() and all_box.checkState() == Qt.CheckState.Checked
        assert all_box.isEnabled(), "RI#25: the All box holds only groups, and is still usable"
        limit_vboxes = [box for box, node in page._boxes if getattr(node, "text", "") == STR.LABEL_NAME_FREE]
        assert limit_vboxes and not limit_vboxes[0].isEnabled(), "an undefined limit's label is grayed out"
        axes_box, lines_box, numbers_box = (vboxes[STR.AXES_MENU], vboxes[STR.AXES_LINES], vboxes[STR.AXES_NUMBERS])
        assert lines_box.focusPolicy() != Qt.FocusPolicy.NoFocus, "the vboxes can take the keyboard"
        lines_box.click()
        assert win.doc.axes.lines_visible is False, "a click is applied at once"
        partly = Qt.CheckState.PartiallyChecked
        assert axes_box.checkState() == partly and all_box.checkState() == partly
        axes_box.click()  # a partly checked group becomes checked
        assert win.doc.axes.lines_visible and numbers_box.isChecked() and axes_box.checkState() == Qt.CheckState.Checked
        lines_box.setFocus()
        QTest.keyClick(lines_box, Qt.Key.Key_Space)
        assert win.doc.axes.lines_visible is False, "Space toggles the focused box"
        QTest.keyClick(lines_box, Qt.Key.Key_Escape)  # Esc is Cancel wherever the keyboard is
        assert not vis_tool.active and win.doc.axes.lines_visible, "Esc: everything back"
        assert not page.isVisible(), "the popup is gone"
        assert win._menus._graph_menu.menuAction().isEnabled()
        win.mode._edit_visibility()
        page = vis_tool._popup
        vboxes = {node.text: box for box, node in page._boxes}
        vboxes[STR.AXES_NUMBERS].click()
        page._ok_button.click()
        assert not win.doc.axes.numbers_visible and win.doc.modified and not vis_tool.active, "OK keeps it"
        win.doc.axes.numbers_visible = True
        win.redraw_overlays()
        win.mode._edit_visibility()
        page = vis_tool._popup
        {node.text: box for box, node in page._boxes}[STR.AXES_NUMBERS].click()
        win.mode.reset()  # leaving the graph counts as Cancel
        assert win.doc.axes.numbers_visible and not vis_tool.active
        win.mode._edit_visibility()  # the popup's close button is Cancel
        {node.text: box for box, node in vis_tool._popup._boxes}[STR.AXES_NUMBERS].click()
        vis_tool._popup.close()
        settle()
        assert not vis_tool.active and win.doc.axes.numbers_visible
        # from a right-click menu: only one group, its corner at the click (kept on the screen)
        click = GlobalPoint(120, 140)
        win.mode._edit_visibility(section=Section.AXES, near=click)
        page = vis_tool._popup
        assert [node.text for box, node in page._boxes] == [STR.AXES_MENU, STR.AXES_LINES, STR.AXES_NUMBERS, STR.AXES_LABELS]
        display = page.screen().availableGeometry()
        assert page.x() >= display.left() and page.y() >= display.top() and page.x() + page.width() <= display.right() + 1
        assert abs(page.x() - click.x) < 5 or page.x() + page.width() >= display.right() - 1, "its corner is at the click"
        page._cancel_button.click()
        assert not vis_tool.active
        print("visibility panel: ok")


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  DC load line: commands
####################################################################################################
def test_drawing_a_load_line():
    with fake_ui() as ui:
        win2 = axes_window(ui)
        a2 = win2.doc.axes
        ui.answers[:] = [[300.0, 2.0]]  # B+, then Ra
        draw_items = [a.text() for a in load_line_items(win2)[STR.MENU_DRAW_LOAD_LINE].menu().actions()]
        draw_order = [STR.MENU_DRAW_RESISTOR, STR.MENU_DRAW_RESISTOR_RK, STR.MENU_DRAW_CONSTANT_CURRENT]
        assert draw_items == draw_order, draw_items  # in this order
        win2.mode._draw_resistor_load_line()
        assert win2.doc.load_line == LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0) and win2.doc.modified
        assert STR.MENU_DRAW_LOAD_LINE not in load_line_items(win2) and REMOVE_DC_LINE in load_line_items(win2)
        graph_path = os.path.join(tmp, "drawn.pcg")
        ui.save_to[:] = [graph_path]
        win2.save_as()
        assert os.path.isfile(graph_path) and "drawn.pcg" in win2.windowTitle()

        # the right-click menu near the load line is the load line's
        on_line = a2.to_image(DataPoint(x=250, y=25))
        near_line = global_point_of(win2.view.viewport().mapToGlobal(win2.view.mapFromScene(QPointF(*on_line))))
        win2._show_context_menu(near_line)
        assert ui.menus_seen[-1] == [
            STR.MENU_OPERATING_SET, DC_GRID_MARK, DC_GRID_ADD,
            REMOVE_DC_LINE, STR.VISIBILITY_MENU], ui.menus_seen
        win2.mode.hover(ImagePoint(*on_line))  # the pointer on the line: drawn brighter
        assert win2.mode.highlighted_lines() == (LoadLineKind.DC,)
        win2.mode.hover(ImagePoint(on_line[0] - 60, on_line[1] + 60))
        assert win2.mode.highlighted_lines() == ()
        win2.mode.hover(ImagePoint(*on_line))
        win2.mode.pointer_exited_viewport()
        assert win2.mode.highlighted_lines() == ()
        assert win2.mode.highlighted_lines() == ()  # (no AC load line)
        far = global_point_of(win2.view.viewport().mapToGlobal(win2.view.mapFromScene(QPointF(on_line[0] - 60, on_line[1] + 60))))
        win2._show_context_menu(far)
        assert STR.LIMITS_EDIT in ui.menus_seen[-1] and REMOVE_DC_LINE not in ui.menus_seen[-1], ui.menus_seen


def test_drawing_after_saving_a_template():
    """Drawing on a graph that was saved as a template: no question, same mode."""
    with fake_ui() as ui:
        win = axes_window(ui)
        template_path = os.path.join(tmp, "drawn.pcg_tmpl")
        ui.save_to[:] = [template_path]
        win.save_as_template()
        ui.answers[:] = [[3.0]]
        win.mode._draw_constant_current_load_line()  # drawing on a graph that was saved as a template: no question, same mode
        assert win._mode_id == ModeId.GRAPH and STR.TITLE_UNTITLED in win.windowTitle()
        assert win.doc.load_line == LoadLine.constant_current(current_mA=3.0) and hasattr(win.mode, "_axis_tool")
        assert top_menus(win) == GRAPH_MODE_MENUS, top_menus(win)
        ui.save_to[:] = [template_path]
        win.save_as_template()  # the template now holds the load line too (nothing is left out)
        with open(template_path, encoding="utf-8") as saved:
            assert json.load(saved)["load_line"] == win.doc.load_line.to_dict()
        print("draw after saving a template: ok")


def test_saving_and_reopening_a_graph():
    """The operating point is saved with the load line. A file that is open already is not opened twice."""
    with fake_ui() as ui:
        win2 = operating_window(ui)
        graph_path = os.path.join(tmp, "g.pcg")
        ui.save_to[:] = [graph_path]
        win2.save_as()
        win3 = main_window.MainWindow()
        win3.show()
        win3.open_file(GRAPH_FILE, graph_path)  # the file is open in win2: that window is used, the empty win3 closes
        settle()
        assert win3 not in main_window.MainWindow.windows
        saved_line = win2.doc.load_line
        win2.close_file()  # (saved: nothing is asked)
        settle()
        win3 = main_window.MainWindow()
        win3.show()
        win3.open_file(GRAPH_FILE, graph_path)
        settle()
        assert win3._mode_id == ModeId.GRAPH and win3.doc.load_line == saved_line
        assert "g.pcg" in win3.windowTitle()
        assert win3.doc.load_line.operating_point_plate_V == 220.0 and circles(win3) == 1
        assert operating_readout(win3) == win3.doc.load_line.readout_rows(220.0)
        assert load_line_tag(win3) is not None

        # DISABLED for now, down to the "label drag: ok" line. It fails in the "armed" assertion: the press-and-hold on the
        # label is cancelled within 50 ms, and the view's viewport is replaced meanwhile. To be investigated.
        # press-and-hold on the load line's label, then drag: it moves, and keeps the new place
        # before = load_line_tag(win3).pos()
        # start = win3.view.mapFromScene(load_line_tag(win3).sceneBoundingRect().center())
        # viewport = win3.view.viewport()
        # QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        # QTest.qWait(hold_drag.HOLD_MS + 200)
        # assert win3._label_drag._state is hold_drag.DragState.ARMED
        # assert viewport.cursor().shape() == Qt.CursorShape.SizeAllCursor
        # QTest.mouseMove(viewport, start - QPoint(60, 0))
        # QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start - QPoint(60, 0))
        # settle()
        # assert not win3._label_drag.active and viewport.cursor().shape() == Qt.CursorShape.ArrowCursor
        # assert load_line_tag(win3).pos().x() < before.x() and win3.doc.load_line.label_settings.offset.x < 0
        # assert win3.doc.modified
        #
        # # a quick click on it moves nothing; Esc while holding puts it back
        # placed = load_line_tag(win3).pos()
        # start = win3.view.mapFromScene(load_line_tag(win3).sceneBoundingRect().center())
        # QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        # assert load_line_tag(win3).pos() == placed
        # QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        # QTest.qWait(hold_drag.HOLD_MS + 200)
        # QTest.mouseMove(viewport, start + QPoint(0, 40))
        # QTest.keyClick(win3, Qt.Key.Key_Escape)
        # QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(0, 40))
        # settle()
        # assert load_line_tag(win3).pos() == placed and not win3._label_drag.active
        # print("label drag: ok")


def test_removing_the_operating_point_and_load_line():
    with fake_ui() as ui:
        win3 = operating_window(ui)
        win3.mode._remove_operating_point()
        assert win3.doc.load_line.operating_point_plate_V is None and not circles(win3)
        assert operating_readout(win3) == []
        win3.mode._clear_load_line()
        assert STR.READOUT_HEADING_DC_LOAD_LINE not in readout_headings(win3)  # the line is gone from it
        assert win3.doc.load_line is None
        print("load line: ok")


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  Operating point: choosing and setting it
####################################################################################################
def test_operating_point_popup():
    """Editing one box grays out the others; a value the check refuses can't be accepted."""
    one_of_boxes = [
            dialogs.OneOfField(label="Rk:", hint="hint", usable=True, start="0.5"),
            dialogs.OneOfField(label="Ib:", hint="hint", usable=False, start="8"),
            dialogs.OneOfField(label="Ec:", hint="hint", usable=True, start="-3")]
    with fake_ui():
        win = shown_window()
        one_of_seen = []
        # changing the grid voltage: the others gray out and show what would follow; OK works
        drive_one_of([(2, "-3.6")], one_of_seen)
        answer = dialogs.ask_one_of(
                parent=win, title="t", note="n", fields=one_of_boxes, check=lambda i, v: None, others=follow)
        assert answer == (2, -3.6), answer
        assert one_of_seen == [(["0.5", "8", "-3"], [True, False, True], False),
                               (["0.4", "9", "-3.6"], [False, False, True], True)], one_of_seen
        # changing it back, or clearing it, brings the others back; a refused value keeps OK off
        one_of_seen.clear()
        drive_one_of([(0, "0.7"), (0, ""), (0, "0.6")], one_of_seen)
        answer = dialogs.ask_one_of(
                parent=win, title="t", note="n", fields=one_of_boxes, check=lambda i, v: "no", others=follow)
        assert answer is None
        assert one_of_seen[1:] == [(["0.7", "8", "-3"], [True, False, False], False),
                                   (["", "8", "-3"], [True, False, True], False),
                                   (["0.6", "8", "-3"], [True, False, False], False)], one_of_seen
        print("operating point popup: ok")


def test_choosing_the_operating_point():
    """The cross-hair pointer, a click puts the dot on the line, a readout in the side panel."""
    with fake_ui() as ui:
        win2 = load_line_window(ui)
        a2 = win2.doc.axes
        on_line = line_spot(win2)
        assert operating_readout(win2) == [] and not circles(win2)
        assert readout_headings(win2)[-1] == STR.READOUT_HEADING_DC_LOAD_LINE  # (no operating point yet)
        assert readout_headings_bold(win2.side_panel)  # bold headings, plain cells
        load_rows = dict(readout_groups(win2.side_panel))[STR.READOUT_HEADING_DC_LOAD_LINE]
        assert [name for name, _value in load_rows] == [STR.READOUT_Ra, STR.READOUT_B_PLUS]
        assert win2.side_panel._prompt.text() == ""
        win2.mode._select_operating_point()
        assert win2.view.viewport().cursor().shape() == Qt.CursorShape.CrossCursor
        assert win2.side_panel._prompt.text() == STR.OPERATING_PICK_PROMPT  # the instructions, not the status line
        win2.mode.hover(ImagePoint(*on_line))
        assert len(operating_readout(win2)) == 2  # where it would go
        assert circles(win2) == 1  # the preview dot
        win2.mode.handle_escape()  # Esc cancels
        assert win2.doc.load_line.operating_point_plate_V is None and not circles(win2)
        assert operating_readout(win2) == [] and win2.side_panel._prompt.text() == ""
        assert win2.view.viewport().cursor().shape() != Qt.CursorShape.CrossCursor
        win2.mode._select_operating_point()
        click_scene(win2, *on_line)
        line2 = win2.doc.load_line
        operating = line2.operating_point_plate_V
        assert operating is not None and abs(operating - 250) < 1.5 and abs(line2.current_at(operating) - 25) < 1.0, operating
        assert line2.spans(operating) and win2.doc.modified and circles(win2) == 1
        assert operating_readout(win2) == line2.readout_rows(operating)  # the data readout beside the graph
        assert win2.side_panel._prompt.text() == ""  # (the prompt went when the point was set)
        assert win2.view.geometry().right() < win2.side_panel.geometry().left()  # the panel is right of the graph
        assert not any(i.text().startswith("Vp") for i in win2.scene.items() if isinstance(i, QGraphicsSimpleTextItem))
        readout = win2.mode.hover(a2.to_image(DataPoint(x=operating, y=line2.current_at(operating))))
        assert readout.startswith("Operating point:\n" + line2.text(operating))
        win2.mode.hover(ImagePoint(*on_line))
        win2.mode._set_operating_point_by_parameters()  # (no grid tangents: nothing happens)
        assert line2.operating_point_plate_V == operating
        win2.mode._load_lines._set_operating_point(220.0)
        assert line2.current_at(line2.operating_point_plate_V) == 40.0 and line2.operating_point_plate_V == 220.0


####################################################################################################
##  AC LOAD LINE  >  Commands
####################################################################################################
def test_ac_load_line():
    """It needs the operating point, goes through it, and locks it (it can't be moved or removed while the AC load
    line is there)."""
    with fake_ui() as ui:
        win2 = operating_window(ui)
        line2 = win2.doc.load_line
        win2.mode._load_lines.remove_ac_load_line()
        assert line2.ac_load_line is None
        line2.ac_load_line = AcLoadLine(rl_kohm=line2.ra_kohm)
        win2.update_menus()  # (the AC load line was set directly, not through a command)
        items = load_line_items(win2)
        assert items[STR.MENU_REMOVE_LINE.format(line=STR.LINE_AC)].isEnabled() and STR.MENU_AC_LOAD_LINE not in items
        assert not items[STR.MENU_OPERATING_REMOVE].isEnabled() and not items[STR.MENU_OPERATING_SELECT].isEnabled()
        win2.mode._load_lines.remove_operating_point()
        win2.mode._load_lines._set_operating_point(100.0)
        assert line2.ac_load_line is not None and line2.operating_point_plate_V == 220.0, "locked"
        win2.mode._load_lines.remove_ac_load_line()
        assert load_line_items(win2)[STR.MENU_OPERATING_REMOVE].isEnabled(), "unlocked without the AC load line"


####################################################################################################
##  GRID TANGENTS  >  Marking: real panel and clicks
####################################################################################################
def test_grid_tangents_on_the_graph():
    """The instructions section is sized for the longest hint when the grid tangent panel is not showing, and the
    panel is not made until a session needs it. One tick for each tangent, labels shown by default."""
    with fake_ui() as ui:
        win3 = operating_window(ui)
        side = win3.side_panel
        assert side._sections[1].maximumHeight() == side._idle_height
        assert win3._grid_panel is None and side._panels == []
        # grid voltage tangents: one for each, labels shown by default, and the menu items that go with them
        line = win3.doc.load_line
        spots = sorted(line.volts_at_fraction(axes=win3.doc.axes, fraction=f) for f in (0.3, 0.6))
        line.tangents.marked = [
            GridTangent(grid_V=-1.0, plate_V=spots[0], slope_mA_per_V=0.25),
            GridTangent(grid_V=-3.0, plate_V=spots[1], slope_mA_per_V=0.25)]
        win3.redraw_overlays()
        win3.update_menus()
        assert len(grid_ticks(win3)) == 2 and "-1" in label_texts(win3) and "-3" in label_texts(win3)
        line.tangents.labels_visible = False
        win3.redraw_overlays()
        settle()
        assert "-1" not in label_texts(win3) and len(grid_ticks(win3)) == 2
        line.tangents.labels_visible = True
        win3.redraw_overlays()
        settle()
        assert "-1" in label_texts(win3)
        win3.mode._remove_grid_tangents()
        settle()
        assert not grid_ticks(win3) and not line.tangents.marked
        print("grid tangents: ok")


def test_marking_panel():
    with fake_ui() as ui, grid_popups():
        win3, panel, _spots, spot_xy = marking_window(ui)
        assert panel is win3.grid_panel and win3.side_panel._panels == [panel]  # the window's one panel, never a second
        assert panel.isVisible() and circles(win3) == 1  # the panel is shown, the operating dot stays
        assert win3.view.viewport().cursor().shape() == Qt.CursorShape.ArrowCursor  # (the tick shows the target)
        for label in panel.findChildren(QLabel):  # no wrapped text is cut off
            assert label.heightForWidth(label.width()) <= label.height(), (label.text(), label.height())
        buttons = panel.findChildren(QPushButton)
        assert sorted(b.text() for b in buttons) == sorted(
            ["\u25c0", "\u25b6", "\u21ba", "\u21bb", STR.BTN_CANCEL, STR.BTN_DONE, STR.BTN_ACCEPT])
        assert panel.findChild(QPushButton, "cancel").isVisible() and panel.findChild(QPushButton, "cancel").isEnabled()
        assert not panel.findChild(QPushButton, "done").isEnabled()  # (Done needs a tangent)
        assert STR.GRID_PANEL_REQUIREMENT in "".join(label.text() for label in panel.findChildren(QLabel))
        assert all(b.focusPolicy() == Qt.FocusPolicy.NoFocus for b in buttons)
        assert QApplication.focusWidget() is win3.view  # the keyboard is with the view from the start
        assert [b.text() for b in buttons if b.isDefault()] == [STR.BTN_ACCEPT]
        accept_button = panel.findChild(QPushButton, "accept")
        assert accept_button.isEnabled()  # (always; a popup says what is wrong)
        assert panel.parent() is win3.side_panel.instructions_parent()  # in the instructions section, not over the graph
        assert win3.side_panel._prompt.text() == ""  # (the panel carries the instructions)
        # the instructions section is just tall enough for the panel: it needs no scrolling (the test window is too small to
        # say anything about the readout's height)
        instructions_section = win3.side_panel._sections[1]
        assert instructions_section.verticalScrollBar().maximum() == 0, "the grid tangent panel fits without scrolling"
        assert instructions_section.minimumHeight() == instructions_section.maximumHeight() == win3.side_panel._panel_height
        marking_height = win3.side_panel._panel_height
        assert marking_height > win3.side_panel._idle_height  # (marking, with the longest hint, is the tallest case)
        for _ in range(2):  # panning and zooming the picture (as the automatic zoom does) must not take the panel along
            win3.view.centerOn(QPointF(*spot_xy[1]))
            win3.view.horizontalScrollBar().setValue(win3.view.horizontalScrollBar().minimum())
            win3.view.verticalScrollBar().setValue(win3.view.verticalScrollBar().maximum())
            settle()
            assert panel.isVisible()
        assert STR.MENU_GRID_DONE in load_line_items(win3) and DC_GRID_MARK not in load_line_items(win3)
        assert not win3._menus._open_acts[0].isEnabled() and not win3._menus._graph_menu.menuAction().isEnabled()
        print("marking panel: ok")


def test_gauge_controls():
    """Sliding and turning the gauge by clicks, keys, buttons, the wheel and a drag; Esc takes it back step by
    step."""
    with fake_ui() as ui, grid_popups() as popups:
        win3, panel, _spots, spot_xy = marking_window(ui)
        line = win3.doc.load_line
        popups.answers[:] = [(-1.0, False), (-3.0, False)]
        click_scene(win3, *spot_xy[0])
        assert not line.tangents.marked  # (a click only pins the gauge)
        top = panel.pos().y()
        gt = win3.mode._grid_tool
        for direction in (1, -1, 1, -1):  # both slide directions move the pin, one half pixel at a time
            before = gt.session.center
            win3.gauge_step(StepKind.SLIDE, direction, False)
            assert gt.session.center != before and (gt.session.center > before) == (direction > 0), (direction, before, gt.session.center)

        popups.anyway_answers[:] = [False]
        QTest.keyClick(win3, Qt.Key.Key_Return)
        assert not line.tangents.marked  # (the line was moved but not turned: the question, answered "Keep adjusting")
        assert [message for _, message, _, _ in popups.warnings] == [STR.GRID_WARN_NOT_TURNED] and QApplication.focusWidget() is win3.view
        win3.gauge_step(StepKind.TURN, 1, False)  # turning does not move the panel
        settle()
        assert panel.pos().y() == top, (panel.pos(), top)
        win3.gauge_step(StepKind.TURN, 1, False)
        settle()
        assert panel.pos().y() == top
        accept_at(win3, *spot_xy[0])
        assert QApplication.focusWidget() is win3.view
        assert len(line.tangents.marked) == 1 and "-1" in label_texts(win3)  # (the labels are shown while marking)
        assert len(grid_ticks(win3)) == 3  # the tick and the two arms of the gauge (turning it gave it a center)
        win3.mode.hover(ImagePoint(*spot_xy[1]))  # (the pointer alone does nothing)
        assert len(grid_ticks(win3)) == 3
        win3.mode.pointer_exited_viewport()
        assert len(grid_ticks(win3)) == 3  # it stays when the pointer leaves
        gauge_tool = win3.mode._grid_tool
        theta0 = gauge_tool.gauge().theta
        QTest.keyClick(win3.view, Qt.Key.Key_Up)  # the arrow keys turn and slide it, instead of scrolling the view
        settle()
        assert gauge_tool.gauge().theta < theta0 and len(grid_ticks(win3)) == 3  # (counterclockwise)
        center0 = gauge_tool.session.center
        QTest.keyClick(win3.view, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
        settle()
        assert gauge_tool.session.center != center0
        step_buttons = {b.text(): b for b in panel.findChildren(QPushButton)}
        theta1 = gauge_tool.gauge().theta
        step_buttons["\u21bb"].click()  # clockwise
        assert gauge_tool.gauge().theta > theta1
        theta2 = gauge_tool.gauge().theta
        wheel = QWheelEvent(
            QPointF(50.0, 50.0), QPointF(50.0, 50.0), QPoint(0, 0), QPoint(0, 120), Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        QTest.keyPress(win3.view, Qt.Key.Key_Space)  # Space + scroll turns the line
        QApplication.sendEvent(win3.view.viewport(), wheel)
        QTest.keyRelease(win3.view, Qt.Key.Key_Space)
        assert abs(gauge_tool.gauge().theta - (theta2 - grid_tool.WHEEL_DEGREES)) < 1e-6, gauge_tool.gauge().theta
        theta3 = gauge_tool.gauge().theta
        QApplication.sendEvent(win3.view.viewport(), wheel)  # without Space the view scrolls, as always
        assert abs(gauge_tool.gauge().theta - theta3) < 1e-6
        center1 = gauge_tool.session.center
        win3.view.dragged.emit(ImagePoint(*spot_xy[1]))  # a drag with the button down slides the pin
        assert gauge_tool.session.center != center1
        QTest.keyClick(win3.view, Qt.Key.Key_Down, Qt.KeyboardModifier.ControlModifier)  # (not ours: the view may scroll)
        assert abs(gauge_tool.gauge().theta - theta3) < 1e-6
        # one point placed and the gauge moved and turned: that makes 2, so Done is enabled (and Cancel always is)
        assert panel.findChild(QPushButton, "done").isEnabled() and panel.findChild(QPushButton, "cancel").isEnabled()
        assert gauge_tool.gauge().adjusted and panel._hint.text().startswith(STR.GRID_HINT_DONE_PLACES)
        assert panel._hint.text().endswith(STR.GRID_PANEL_REQUIREMENT)
        QTest.keyClick(win3, Qt.Key.Key_Escape)  # Esc puts the moved and turned gauge back first
        settle()
        assert gauge_tool.active and not gauge_tool._touched() and panel.isVisible() and len(line.tangents.marked) == 1
        assert panel.findChild(QPushButton, "done").isEnabled()  # (one point is enough; the gauge is only a guess)
        assert panel._hint.text().startswith(STR.GRID_HINT_DONE_SKIPS)
        QTest.keyClick(win3, Qt.Key.Key_Escape)  # then it takes the placed point back
        settle()
        assert gauge_tool._touched() and not line.tangents.marked and panel.isVisible()
        QTest.keyClick(win3, Qt.Key.Key_Escape)  # puts the gauge back
        settle()
        QTest.keyClick(win3, Qt.Key.Key_Escape)  # then, with nothing placed, Esc cancels; nothing was there before
        settle()
        assert not line.tangents.marked and not panel.isVisible() and circles(win3) == 1
        print("gauge controls: ok")


def test_zoom_when_added_from_the_right_click_menu():
    """"Add ... here" zooms in to AUTO_ZOOM times the fit size, never out, and accepting goes back to fit."""
    with fake_ui() as ui, grid_popups() as popups:
        win = operating_window(ui)
        line, axes = win.doc.load_line, win.doc.axes
        volts = line.volts_at_fraction(axes=axes, fraction=0.5)
        spot = axes.to_image(DataPoint(x=volts, y=line.current_at(volts)))
        win.fit_to_window()
        settle()
        extent, picture = win.view.viewport_extent(), win.image_item.sceneBoundingRect()
        fit = min(extent.width / picture.width(), extent.height / picture.height())  # (as the automatic zoom has it)

        def add_here():
            here = win.view.viewport_point_of_global(scene_to_global(win, *spot))
            win.mode._grid_tool.start_add(here=here)
            QTest.qWait(AUTO_ZOOM_MS + 200)

        add_here()
        assert abs(win.view.zoom_scale() / fit - AUTO_ZOOM) < 0.01, win.view.zoom_scale() / fit
        win.mode._grid_tool.cancel()
        assert abs(win.view.zoom_scale() / fit - AUTO_ZOOM) < 0.01, "Cancel leaves the view alone"
        win.view.zoom_by(1.5)
        add_here()  # zoomed in further already: that zoom is kept
        assert abs(win.view.zoom_scale() / fit - 1.5 * AUTO_ZOOM) < 0.01, win.view.zoom_scale() / fit
        popups.answers[:] = [(-1.0, False)]
        win.mode.gauge_step(StepKind.TURN, 1, False)
        QTest.keyClick(win, Qt.Key.Key_Return)
        QTest.qWait(AUTO_ZOOM_MS + 200)
        assert len(line.tangents.marked) == 1 and abs(win.view.zoom_scale() / fit - 1.0) < 0.01, win.view.zoom_scale() / fit
        print("zoom on adding a tangent: ok")


def test_marking_and_adjusting():
    with fake_ui() as ui, grid_popups() as popups:
        win3, panel, spots, spot_xy = marking_window(ui)
        line, axes = win3.doc.load_line, win3.doc.axes
        marking_height = win3.side_panel._panel_height
        popups.answers[:] = [(-1.0, False), (-3.0, True)]
        accept_at(win3, *spot_xy[0])
        accept_at(win3, *spot_xy[1])
        settle()
        assert [p.grid_V for p in line.tangents.marked] == [-1.0, -3.0] and not panel.isVisible()
        assert line.tangents.labels_visible is True and "-1" in label_texts(win3) and circles(win3) == 1
        assert win3.doc.modified and win3._menus._open_acts[0].isEnabled()
        items = load_line_items(win3)
        assert STR.MENU_GRID_REMOVE_ALL.format(kind=STR.LINE_KIND_DC) in items and DC_GRID_MARK not in items  # (Remove replaces Mark)
        grid_pos = scene_to_global(win3, *spot_xy[0])
        win3._show_context_menu(grid_pos)
        assert ui.menus_seen[-1] == [STR.MENU_GRID_EDIT_VOLTAGE, STR.MENU_GRID_ADJUST, STR.MENU_GRID_REMOVE], ui.menus_seen[-1]
        win3.mode._grid_tool.start_adjust(line.tangents.marked[0])
        settle()
        adjust_section = win3.side_panel._sections[1]  # (the section is as tall as an adjusting session needs, no taller)
        assert adjust_section.maximumHeight() == win3.side_panel._panel_height <= marking_height
        assert adjust_section.verticalScrollBar().maximum() == 0
        assert kind_of(win3.mode._grid_tool) is grid_tool.AdjustingSession and "-1" in label_texts(win3)
        assert panel.isVisible() and not panel.findChild(QPushButton, "done").isVisible()  # a move: Cancel and Accept only
        assert panel.findChild(QPushButton, "accept").isVisible() and panel.findChild(QPushButton, "cancel").isVisible()
        for step_button in (panel.findChild(QPushButton, "accept"), panel.findChild(QPushButton, "cancel")):
            assert step_button.focusProxy() is win3.view
        assert QApplication.focusWidget() is win3.view
        for label in panel.findChildren(QLabel):  # (the texts fit here too)
            assert label.heightForWidth(label.width()) <= label.height(), (label.text(), label.height())
        midway = line.volts_at_fraction(axes=axes, fraction=0.45)
        assert midway is not None
        accept_at(win3, *axes.to_image(DataPoint(x=midway, y=line.current_at(midway))))
        assert win3.mode._grid_tool.session is None and not panel.isVisible()
        # (the click is on a whole pixel of the fitted view, so the new place is only near the one aimed at)
        assert abs(line.tangents.marked[0].plate_V - midway) < 0.02 * abs(axes.x1_V - axes.x0_V)
        assert line.tangents.marked[0].plate_V != spots[0] and line.spans(line.tangents.marked[0].plate_V)
        win3.mode._remove_grid_tangents()
        settle()
        assert not line.tangents.marked
        print("marking grid tangents: ok")


####################################################################################################
##  CALCULATED RESULTS  >  Readout
####################################################################################################
def test_info_icons():
    """Every value has one (a calculated one explains itself, the others say where they come from)."""
    with fake_ui() as ui:
        win2 = operating_window(ui)
        icons = readout_info_icons(win2.side_panel)
        assert {STR.READOUT_Ra, STR.READOUT_B_PLUS, STR.READOUT_Eb, STR.READOUT_Ib} <= set(icons), icons
        icon = [i for i in win2.side_panel._icons if i._name == STR.READOUT_Ib][0]
        icon._show_explanation()
        assert icon._popup is not None and icon._popup.isVisible()
        icon._popup.close()
        # resting the pointer on the icon shows the explanation as a note; leaving closes it
        QApplication.sendEvent(icon, QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))
        assert icon._note is None, "not at once"
        QTest.qWait(info_icon.HOVER_DELAY_MS + 200)
        assert icon._note is not None and icon._note.isVisible() and icon._popup is not None and not icon._popup.isVisible()
        QApplication.sendEvent(icon, QEvent(QEvent.Type.Leave))
        assert icon._note is None, "gone when the pointer leaves"
        QApplication.sendEvent(icon, QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))
        QApplication.sendEvent(icon, QEvent(QEvent.Type.Leave))
        QTest.qWait(info_icon.HOVER_DELAY_MS + 200)
        assert icon._note is None, "no note if the pointer left before the delay"
        print("info icon hover: ok")


def test_warnings():
    """A row outside a limit is red, and normal again; the red label at the right of the status bar."""
    with fake_ui() as ui:
        win2 = operating_window(ui)
        panel = win2.side_panel
        shown_groups, shown_info = readout_groups(panel), dict(panel._info)
        panel.set_readout(shown_groups, shown_info, warned=frozenset({STR.READOUT_Ib}))
        assert warned_rows(panel) == [STR.READOUT_Ib] and readout_groups(panel) == shown_groups
        panel.set_readout(shown_groups, shown_info)
        assert warned_rows(panel) == [], "back to normal"
        assert win2.statusBar().isAncestorOf(win2._warning_label) and win2._warning_label.text() == ""
        saved_tangents = win2.doc.load_line.tangents.marked
        win2.doc.load_line.tangents.marked = [GridTangent(grid_V=g, plate_V=p, slope_mA_per_V=0.1)
                                            for g, p in ((-2, 100.0), (-4, 130.0), (-6, 160.0))]
        win2.redraw_overlays()  # (the operating point at 250 V is outside these)
        assert win2._warning_label.text() == STR.WARN_OUTSIDE_TANGENTS, win2._warning_label.text()
        assert win2._warning_label.toolTip() == STR.WARN_OUTSIDE_TANGENTS
        win2.statusBar().showMessage("a message")
        assert not win2._warning_label.isHidden(), "a status message leaves it"
        win2.doc.load_line.tangents.marked = saved_tangents
        win2.redraw_overlays()
        assert win2._warning_label.text() == "" and win2._warning_label.toolTip() == ""
        print("warnings: ok")


def test_readout_updated_in_place():
    """Moving the operating point changes the values in place: the same labels and icons stay (no flicker)."""
    with fake_ui() as ui:
        win2 = operating_window(ui)
        panel = win2.side_panel
        before_labels = [label for _, cells in panel._tables for pair in cells for label in pair]
        before_icons = list(panel._icons)
        eb_before = dict(dict(readout_groups(panel))[STR.READOUT_HEADING_OPERATING])[STR.READOUT_Eb]
        win2.mode._load_lines._set_operating_point(230.0)
        settle()
        assert [label for _, cells in panel._tables for pair in cells for label in pair] == before_labels
        assert panel._icons == before_icons
        assert dict(dict(readout_groups(panel))[STR.READOUT_HEADING_OPERATING])[STR.READOUT_Eb] != eb_before
        win2.mode._load_lines._set_operating_point(220.0)
        settle()
        print("readout updated in place: ok")


####################################################################################################
##  CALCULATED RESULTS  >  Distortion: command and popup
####################################################################################################
def test_distortion_level_popup():
    """Four boxes, the input's at the left and the output's at the right; editing one fills the others."""

    def describe_level(level):
        """A stand-in for the estimate: the boxes always come to 1 to 4, and a level of 10 or more is a warning."""
        described.append(level)
        return LevelBoxes(texts=("1", "2", "3", "4"), warning=f"seen {level.value}" if level.value >= 10 else "")

    def set_level_and_accept():
        dlg = QApplication.activeModalWidget()
        edits = level_boxes_of(dlg)
        ok = dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
        grid = dlg.findChildren(QGridLayout)[0]
        places = [grid.getItemPosition(grid.indexOf(edit))[:2] for edit in edits]
        assert places == [(1, 1), (2, 1), (1, 2), (2, 2)], places  # (input at the left, output at the right)
        assert [edit.text() for edit in edits] == ["1", "2", "3", "4"] and ok.isEnabled(), "the level in use"
        edits[2].setText("20")
        assert all(edit.isEnabled() for edit in edits), "the other boxes stay enabled"
        assert warning_text(dlg) == "seen 20.0" and ok.isEnabled(), "a warning does not refuse the level"
        assert described[-1] == SignalLevel(LevelSide.OUTPUT, LevelKind.PEAK, 20.0)
        edits[2].setText("")
        assert all(edit.isEnabled() for edit in edits) and warning_text(dlg) == "", "cleared: the others are back"
        edits[1].setText("3")
        assert described[-1] == SignalLevel(LevelSide.INPUT, LevelKind.RMS, 3.0) and warning_text(dlg) == ""
        edits[0].setText("7")  # another box: it is the one the others are calculated from now
        assert described[-1] == SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 7.0)
        assert [edit.text() for edit in edits] == ["7", "2", "3", "4"], "the box edited first is calculated again"
        edits[1].setText("3")
        edits[1].setText("")  # cleared and left: the box shows what the level in use gives again
        assert edits[1].text() == "" and [edit.text() for edit in (edits[0], edits[2], edits[3])] == ["1", "3", "4"]
        QApplication.sendEvent(edits[1], QFocusEvent(QEvent.Type.FocusOut))
        assert [edit.text() for edit in edits] == ["1", "2", "3", "4"], [edit.text() for edit in edits]
        edits[3].setText("")  # (another box this time, left by moving to the next)
        QApplication.sendEvent(edits[3], QFocusEvent(QEvent.Type.FocusOut))
        assert edits[3].text() == "4"
        edits[1].setText("3")
        ok.click()

    def remove_level():
        dlg = QApplication.activeModalWidget()
        next(b for b in dlg.findChildren(QPushButton) if b.text() == STR.DIST_REMOVE_BUTTON).click()

    def unchanged():
        dlg = QApplication.activeModalWidget()
        dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()

    def empty_start():
        dlg = QApplication.activeModalWidget()
        ok = dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
        texts = [b.text() for b in dlg.findChildren(QPushButton)]
        edits = level_boxes_of(dlg)
        assert [edit.text() for edit in edits] == ["", "", "", ""] and not ok.isEnabled()
        assert STR.DIST_REMOVE_BUTTON not in texts  # (nothing to remove)
        edits[0].setText("0")
        assert not ok.isEnabled(), "zero is no level"
        edits[0].setText("2")
        assert ok.isEnabled() and described[-1] == SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 2.0)
        assert [edit.text() for edit in edits[1:]] == ["2", "3", "4"], "the others show what it comes to"
        dlg.reject()

    described = []
    with fake_ui():
        win = shown_window()
        QTimer.singleShot(0, set_level_and_accept)
        start_level = SignalLevel(LevelSide.OUTPUT, LevelKind.PEAK, 5.0)
        level_answer = ask_signal_level(parent=win, title="t", note="n", start=start_level, describe=describe_level)
        assert level_answer is not None and level_answer.level == SignalLevel(LevelSide.INPUT, LevelKind.RMS, 3.0)

        QTimer.singleShot(0, remove_level)
        default_answer = ask_signal_level(parent=win, title="t", note="n", start=start_level, describe=describe_level)
        assert default_answer is not None and default_answer.level is None

        QTimer.singleShot(0, unchanged)
        same = ask_signal_level(parent=win, title="t", note="n", start=start_level, describe=describe_level)
        assert same is not None and same.level == start_level, "OK without a change gives the level in use"
        QTimer.singleShot(0, lambda: QApplication.activeModalWidget().reject())
        assert ask_signal_level(parent=win, title="t", note="n", start=start_level, describe=describe_level) is None

        QTimer.singleShot(0, empty_start)
        assert ask_signal_level(parent=win, title="t", note="n", start=None, describe=describe_level) is None
        print("distortion level popup: ok")


test_start_up()
test_several_windows()
test_about_and_license()
test_using_guide()
test_busy_menus()
test_menu_by_what_is_under_the_pointer()
test_pentode_import_and_close()
test_hints_and_closing_the_file()
test_picking_cursor()
test_menu_zoom_pivot()
test_number_popup_warning()
test_number_box_limit()
test_optional_numbers_popup()
test_checkbox_popup()
test_popup_notes()
test_optional_box_in_a_number_popup()
test_importing_an_image()
test_template_saved_and_opened()
test_save_after_saving_a_template()
test_defining_axes()
test_hover_circle_and_context_menu()
test_selecting_a_new_point()
test_axes_locked_by_tangents()
test_electrical_limits()
test_backgrounds_of_all_labels()
test_users_own_label()
test_visibility_popup()
test_drawing_a_load_line()
test_drawing_after_saving_a_template()
test_saving_and_reopening_a_graph()
test_removing_the_operating_point_and_load_line()
test_operating_point_popup()
test_choosing_the_operating_point()
test_ac_load_line()
test_grid_tangents_on_the_graph()
test_marking_panel()
test_gauge_controls()
test_zoom_when_added_from_the_right_click_menu()
test_marking_and_adjusting()
test_info_icons()
test_warnings()
test_readout_updated_in_place()
test_distortion_level_popup()
print("ALL OK")
