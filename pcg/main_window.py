"""The main window: the document and the application state, the commands, and the wiring between
the view, the menus, the axis tool, the overlay renderer and the file functions."""
import os
import sys

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGraphicsScene,
    QMainWindow,
    QMenu,
    QMessageBox,
)

from .axis_tool import AxisTool
from .axis_calibration import AXIS_POINT_NAMES
from .constants import OHM, VERSION, WINDOW_FRAME_HEIGHT
from .dialogs import ask_numbers, show_help_table
from .document import Document
from .files import (
    ask_save_path,
    load_image_document,
    load_saved_document,
    report_display_error,
    write_document,
)
from .filekinds import GRAPH_FILE, IMAGE_FILE, TEMPLATE_FILE, kind_for_path
from .geometry import default_window_size, fmt_fixed, reading_decimals
from .graph_view import GraphView
from .help_text import keyboard_help_rows, mouse_help_rows
from .menus import AppMenus, add_action
from .overlay import OverlayRenderer
from .recent import RecentFiles
from .state import State

EMPTY_MESSAGE = "File > Import graph image to begin, or File > Load graph template."

# Window title name of a load line graph that has not been saved yet
UNTITLED_GRAPH = "(Untitled load line graph)"
# Same, for a template made from an imported image
UNTITLED_TEMPLATE = "(Untitled template)"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.doc = Document()  # the data of the open file (axes, curves, image path, modified...)
        self.state = State.EMPTY
        self.image = None  # QImage of the graphics file being displayed
        self.image_item = None
        self._menu_open = False  # a context menu is open

        self._set_default_window()

        self.scene = QGraphicsScene(self)
        self.view = GraphView(self.scene)
        self.setCentralWidget(self.view)
        self.overlay = OverlayRenderer(self.scene)  # draws axes, load line and max power curve
        self.axis_tool = AxisTool(view=self.view, scene=self.scene, host=self)
        self.view.clicked.connect(self.axis_tool.on_click)
        self.view.hovered.connect(self._on_hover)
        self.view.pointer_left.connect(self.view.hide_tip)
        self.view.left_viewport.connect(self._on_left_viewport)
        self.view.setFocus()
        self.view.context_requested.connect(self._show_context_menu)

        self.recent = RecentFiles(self._recent_changed)  # remembered between runs
        self.menus = AppMenus(self)
        self.menus.rebuild_recent(self.recent.paths)
        self._update_menu_state()  # also decides which menus are on the menu bar
        self.statusBar().showMessage(EMPTY_MESSAGE)
        self._update_title()

    # ------------------------------------------------- What the axis tool uses (its "host")
    def show_message(self, text):
        self.statusBar().showMessage(text)

    def commit(self, message=None):
        """Finish an edit command: redraw the overlays, mark the document modified, and show
        an optional status message."""
        self.redraw_overlays()
        self._set_modified(True)
        if message:
            self.statusBar().showMessage(message)

    def redraw_overlays(self):
        self.overlay.redraw(
            doc=self.doc, image=self.image, axes_forced=self.axis_tool.near_point is not None
        )

    def animate_to_fit(self):
        """Smoothly zoom and pan back to the whole image."""
        bounds = self.image_item.sceneBoundingRect()
        self.view.animate_to(
            x=bounds.center().x(), y=bounds.center().y(), bounds=bounds, magnification=1.0
        )

    # ------------------------------------------------------------------ Menus and state
    def _add_action(self, menu, text, slot):
        add_action(parent=self, menu=menu, text=text, slot=slot)

    def _update_menu_state(self):
        self.menus.update(
            state=self.state, doc=self.doc, can_save=self._can_save(), can_save_as=self._can_save_as()
        )

    def _recent_changed(self):
        self.menus.rebuild_recent(self.recent.paths)

    def clear_recent(self):
        self.recent.clear()

    def open_recent(self, path):
        if not os.path.exists(path):
            QMessageBox.warning(self, "Open Recent", f"This file no longer exists:\n{path}")
            self.recent.remove(path)
            return
        self.open_file(kind=kind_for_path(path), path=path)

    def close_file(self):
        """File > Close: warn about unsaved changes, then return to the Empty state."""
        if self.state == State.EMPTY or not self._maybe_save():
            return
        self.axis_tool.cancel(message=None)
        self.overlay.forget()
        self.scene.clear()
        self.scene.setSceneRect(QRectF())
        self.view.hide_tip()
        self.image = None
        self.image_item = None
        self.doc = Document()
        self._set_state(State.EMPTY)
        self._update_title()
        self.statusBar().showMessage(EMPTY_MESSAGE)

    def _can_save_as(self):
        if self.state == State.EMPTY or self.image is None:
            return False
        if self.state == State.TEMPLATE_EDIT and self.doc.axes is None:
            return False  # a template must have its axes defined
        return True

    def _can_save(self):
        return self.doc.modified and self._can_save_as()

    def _set_state(self, state):
        self.state = state
        self._update_menu_state()

    def _set_modified(self, modified):
        self.doc.modified = modified
        if modified and self.state == State.TEMPLATE_EDIT and TEMPLATE_FILE.key not in self.doc.file_paths:
            # Changes to a freshly imported image: from now on this is an unsaved template
            self.doc.title_name = UNTITLED_TEMPLATE
        self._update_title()
        self._update_menu_state()

    def _update_title(self):
        name = f" — {self.doc.title_name}" if self.doc.title_name else ""
        suffix = " (modified)" if self.doc.modified else ""
        self.setWindowTitle(f"Plate Curve Grapher{name}{suffix}")

    def _maybe_save(self):
        """If the loaded file has unsaved changes, ask what to do.
        Returns True if it is OK to continue (saved, discarded, or nothing to save)."""
        if not self.doc.modified:
            return True
        name = self.doc.title_name or "The current file"
        if not self._can_save():
            # Modified, but it can't be saved (template without axes): only discard or cancel
            answer = QMessageBox.question(
                self,
                "Unsaved changes",
                f"{name} has been modified, but a template can't be saved without axes defined.\n"
                "Discard your changes?",
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            return answer == QMessageBox.StandardButton.Discard
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            f"{name} has been modified.\nDo you want to save your changes?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.Save:
            self.save()
            return not self.doc.modified  # still modified => save was cancelled or failed
        return True  # Discard

    def _set_default_window(self):
        """The window is always opened as a 4:3 window, as tall as the main screen allows, in
        the middle of it."""
        screen = QApplication.primaryScreen().availableGeometry()
        w, h = default_window_size(
            available_width=screen.width(), available_height=screen.height()
        )
        left = screen.x() + (screen.width() - w) // 2
        top = screen.y() + WINDOW_FRAME_HEIGHT + (screen.height() - WINDOW_FRAME_HEIGHT - h) // 2
        self.setGeometry(QRect(left, top, w, h))

    def closeEvent(self, event):
        if self._maybe_save():
            event.accept()
        else:
            event.ignore()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.axis_tool.handle_escape():
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------ View and Help
    def fit_to_window(self):
        if self.image_item is not None:
            self.view.fit_item(self.image_item)

    def zoom_in(self):
        self.view.zoom_by(1.25)

    def zoom_out(self):
        self.view.zoom_by(0.8)

    def show_about(self):
        QMessageBox.about(
            self,
            "About Plate Curve Grapher",
            f"Plate Curve Grapher {VERSION}\n\n"
            "Calibrate the axes of an image of an electronic device's plate characteristic "
            "graph, overlay a maximum power dissipation curve, draw DC load lines, and save "
            "the result as a re-usable template or a load line graph.\n\n"
            "Written by Claude, an AI assistant made by Anthropic, using Python and PySide6.",
        )

    def show_mouse_help(self):
        show_help_table(parent=self, title="Mouse", rows=mouse_help_rows(sys.platform))

    def show_keyboard_help(self):
        native = QKeySequence.SequenceFormat.NativeText
        show_help_table(
            parent=self,
            title="Keyboard",
            rows=keyboard_help_rows(key=lambda k: QKeySequence(k).toString(native)),
        )

    # ------------------------------------------------------- Opening files
    def _set_image(self, img):
        """Display a new image. self.doc must already be the new document."""
        self.axis_tool.cancel(message=None)
        self.overlay.forget()
        self.scene.clear()

        self.image = img
        pix = QPixmap.fromImage(img)
        self.image_item = self.scene.addPixmap(pix)
        self.image_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.image_item.setZValue(0)

        m = 0.15 * max(img.width(), img.height())
        self.scene.setSceneRect(QRectF(-m, -m, img.width() + 2 * m, img.height() + 2 * m))
        self.view.resetTransform()
        self.fit_to_window()
        self._update_title()

    def open_file(self, kind, path=None):
        """Open a file of the given kind (the file name is asked for if path is None)."""
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, kind.open_title, "", kind.open_filter)
        if not path:
            return
        if kind is IMAGE_FILE:
            self._open_image(path)
        else:
            self._open_saved(kind=kind, path=path)

    def _open_image(self, path):
        loaded = load_image_document(parent=self, path=path)
        if loaded is None:
            return
        doc, img = loaded
        if not self._maybe_save():  # offer to save the file being replaced
            return
        self.doc = doc
        self._set_image(img)
        self._set_state(IMAGE_FILE.open_state)  # a graphics file opens into TemplateEdit
        self.recent.add(path)
        self.statusBar().showMessage("Image imported. Next: Template > Define axes.")

    def _open_saved(self, kind, path):
        """Open a template or a .pcg graph file (kind says which)."""
        loaded = load_saved_document(parent=self, kind=kind, path=path)
        if loaded is None:
            return
        doc, img = loaded
        if not self._maybe_save():  # offer to save the file being replaced
            return
        if kind is TEMPLATE_FILE:
            doc.title_name = UNTITLED_GRAPH  # the new work is an untitled load line graph
        try:
            self.doc = doc
            self._set_image(img)  # the title shows the file just opened
            self.redraw_overlays()
            self._set_state(kind.open_state)  # templates and .pcg files open into LoadLineEdit
            self.recent.add(path)
            self.statusBar().showMessage(f"{kind.key.capitalize()} opened: {path}")
        except Exception as exc:  # a bug in the program, not a bad file: say where
            report_display_error(parent=self, kind=kind, path=path, exc=exc)

    # ------------------------------------------------------------------ Saving files
    def _save_kind(self):
        """The kind of file the current state saves: a template in TemplateEdit, a load line
        graph in LoadLineEdit."""
        return TEMPLATE_FILE if self.state == State.TEMPLATE_EDIT else GRAPH_FILE

    def save(self):
        """File > Save: write to the file this document already has a name for, without asking;
        an untitled document asks for a name first (like Save As)."""
        if not self._can_save():
            return
        path = self.doc.file_paths.get(self._save_kind().key)
        if path:
            self._save_to(path)
        else:
            self.save_as()

    def save_as(self):
        """File > Save As: ask for a file name (warning before replacing an existing file)."""
        if not self._can_save_as():
            return
        kind = self._save_kind()
        path = ask_save_path(parent=self, kind=kind, default=self.doc.file_paths.get(kind.key, ""))
        if path:
            self._save_to(path)

    def _save_to(self, path):
        kind = self._save_kind()
        if not write_document(parent=self, doc=self.doc, kind=kind, path=path):
            return
        self.doc.file_paths[kind.key] = path
        self.doc.title_name = os.path.basename(path)  # the file saved last is shown in the title
        if kind is TEMPLATE_FILE:
            self.doc.base_template = os.path.abspath(path)  # later .pcg files are based on it
        self.recent.add(path)  # a file you just saved goes on the recent list too
        self._set_modified(False)
        self.statusBar().showMessage(f"Saved: {path}")

    # ------------------------------------------------------------------ Pointer
    def _on_left_viewport(self):
        if not self._menu_open:  # the pointer "leaves" the view while a context menu is open
            self.axis_tool.set_near(None)

    def _on_hover(self, scene_pt, vp_pos):
        self.axis_tool.update_near(scene_pt)
        if self.axis_tool.picking:
            self.axis_tool.on_pick_hover(scene_pt)
            self.view.hide_tip()
            return
        a = self.doc.axes
        if a is None or self.image is None:
            self.view.hide_tip()
            return
        sx, sy = scene_pt.x(), scene_pt.y()
        if not a.contains(px=sx, py=sy):
            self.view.hide_tip()
            return
        volts, ma = a.to_data(px=sx, py=sy)
        dec_v = reading_decimals(a=a.x0, b=a.x1)
        dec_i = reading_decimals(a=a.y0, b=a.y1)
        text = f"{fmt_fixed(v=volts, decimals=dec_v)} V,  {fmt_fixed(v=ma, decimals=dec_i)} mA"
        self.view.show_tip(text=text, vp_pos=vp_pos)

    # ------------------------------------------------------ Max power curve and visibility
    def start_define_axes(self):
        self.axis_tool.start_define()

    def graph_max_power_curve(self):
        if self.state != State.TEMPLATE_EDIT or self.image is None or self.doc.axes is None:
            return
        vals = ask_numbers(
            parent=self,
            title="Graph max power curve",
            fields=[("Max plate dissipation (watts):", "")],
            positive=True,
        )
        if vals is None:
            return
        watts = vals[0]
        self.doc.power_watts = watts  # only one max power curve at a time; replaces any existing one
        self.doc.power_visible = True
        self.commit(message=f"Max power curve set to {watts:g} W.")

    def clear_power_curves(self):
        if self.state != State.TEMPLATE_EDIT or self.doc.power_watts is None:
            return
        self.doc.power_watts = None
        self.doc.power_visible = True
        self.commit()

    def toggle_axes_visible(self):
        """Right-click menu: show or hide the axes (and their ticks and labels)."""
        if self.state == State.EMPTY or self.doc.axes is None:
            return
        self.doc.axes_visible = not self.doc.axes_visible
        self.commit(message="Axes shown." if self.doc.axes_visible else "Axes hidden.")

    def toggle_power_visible(self):
        """Right-click menu: show or hide the max power curve."""
        if self.state == State.EMPTY or self.doc.power_watts is None:
            return
        self.doc.power_visible = not self.doc.power_visible
        self.commit(
            message="Max power curve shown." if self.doc.power_visible else "Max power curve hidden."
        )

    def _show_context_menu(self, global_pos):
        """Right-click menu, available anywhere on the image. Show / hide are offered in both
        TemplateEdit and LoadLineEdit; defining and editing the axes, and the max power curve
        commands, only in TemplateEdit."""
        tool = self.axis_tool
        if self.state == State.EMPTY or self.image is None or tool.picking:
            return
        d = self.doc
        menu = QMenu(self)
        if d.axes is not None:
            self._add_action(
                menu=menu, text="Hide axes" if d.axes_visible else "Show axes",
                slot=self.toggle_axes_visible,
            )
        if d.power_watts is not None:
            self._add_action(
                menu=menu, text="Hide max power curve" if d.power_visible else "Show max power curve",
                slot=self.toggle_power_visible,
            )
        if self.state == State.TEMPLATE_EDIT:
            if not menu.isEmpty():
                menu.addSeparator()
            if d.axes is None:
                self._add_action(menu=menu, text="Define Axes", slot=self.start_define_axes)
            else:
                near = tool.axis_point_near(global_pos)
                if near is not None:
                    name = AXIS_POINT_NAMES[near]
                    self._add_action(menu=menu, text=f"Edit {name}", slot=lambda: tool.edit_axis_point(near))
                    self._add_action(
                        menu=menu, text=f"Select new {name}", slot=lambda: tool.select_new_axis_point(near)
                    )
                menu.addSeparator()
                if d.power_watts is None:
                    self._add_action(
                        menu=menu, text="Graph max power curve", slot=self.graph_max_power_curve
                    )
                else:
                    self._add_action(
                        menu=menu, text="Remove max power curve", slot=self.clear_power_curves
                    )
        if not menu.isEmpty():
            self._menu_open = True  # the pointer may "leave" the view while the menu is open
            try:
                menu.exec(global_pos)
            finally:
                self._menu_open = False

    # ------------------------------------------------------------------ DC load lines
    def clear_load_line(self):
        if self.state != State.LOAD_LINE_EDIT or self.doc.load_line is None:
            return
        self.doc.load_line = None
        self.commit(message="DC load line cleared.")

    def _enter_load_line_edit(self):
        """Drawing a load line moves TemplateEdit -> LoadLineEdit (before any dialog is shown).
        Returns False if a load line can't be drawn in the current state."""
        if self.state == State.EMPTY or self.image is None or self.doc.axes is None:
            return False
        if self.state == State.TEMPLATE_EDIT and not self._leave_template_edit():
            return False
        return True

    def _leave_template_edit(self):
        """TemplateEdit -> LoadLineEdit. Offers to save a modified template first; from then on
        the document is an untitled load line graph until it is saved. Returns False if the
        user cancelled (or cancelled the save), in which case nothing changes."""
        unsaved = self.doc.modified
        if unsaved:
            answer = QMessageBox.question(
                self,
                "Save template?",
                f"{self.doc.title_name} has been modified.\n"
                "Do you want to save it as a template before drawing a load line?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return False
            if answer == QMessageBox.StandardButton.Save:
                self.save()
                if self.doc.modified:
                    return False  # the save was cancelled or failed
                unsaved = False
            else:
                self.doc.base_template = None  # the saved template (if any) no longer matches
        self.doc.title_name = UNTITLED_GRAPH
        self._set_state(State.LOAD_LINE_EDIT)
        # Template changes that weren't saved are carried into the new load line graph
        self._set_modified(unsaved)
        return True

    def _ask_and_set_load_line(self, title, fields, make_line, message):
        """Shared by both load line commands: enter LoadLineEdit, ask for the values, store the
        line built by make_line(values), and report message(values)."""
        if not self._enter_load_line_edit():
            return
        vals = ask_numbers(parent=self, title=title, fields=fields, positive=True)
        if vals is None:
            return
        self.doc.load_line = make_line(vals)
        self.commit(message=message(vals))

    def draw_resistor_load_line(self):
        self._ask_and_set_load_line(
            title="Resistor Loaded DC Load Line",
            fields=[(f"Ra (k{OHM}):", ""), ("B+ voltage (V):", "")],
            make_line=lambda v: {"kind": "resistor", "ra_kohm": v[0], "b_plus_v": v[1]},
            message=lambda v: f"DC load line drawn: Ra = {v[0]:g} k{OHM}, B+ = {v[1]:g} V.",
        )

    def draw_constant_current_load_line(self):
        self._ask_and_set_load_line(
            title="Constant Current DC Load Line",
            fields=[("Current (mA):", "")],
            make_line=lambda v: {"kind": "current", "current_ma": v[0]},
            message=lambda v: f"Constant current load line drawn at {v[0]:g} mA.",
        )
