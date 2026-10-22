"""The main window: the document and the application mode, the commands, and the wiring between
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
        QMessageBox)

from .constants import VERSION, WINDOW_FRAME_HEIGHT
from .dialogs import show_help_table
from .document import Document
from .files import (
        ask_save_path,
        load_image_document,
        load_saved_document,
        report_display_error,
        write_document)
from .filekinds import IMAGE_FILE, TEMPLATE_FILE, kind_for_path
from .geometry import default_window_size
from .graph_view import GraphView
from .help_text import keyboard_help_rows, mouse_help_rows
from .menus import AppMenus, add_entries
from .modes import UNTITLED_GRAPH, EmptyMode, mode_for
from .overlay import OverlayRenderer
from .recent import RecentFiles
from .mode_id import ModeId

EMPTY_MESSAGE = "File > Import graph image to begin, or File > Load graph template."


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.doc = Document()  # the data of the open file (axes, curves, image path, modified...)
        self.mode = EmptyMode(self)  # what the program does now (see modes.py)
        self.image = None  # QImage of the graphics file being displayed
        self.image_item = None
        self._menu_open = False  # a context menu is open

        self._set_default_window()

        self.scene = QGraphicsScene(self)
        self.view = GraphView(self.scene)
        self.setCentralWidget(self.view)
        self.overlay = OverlayRenderer(self.scene)  # draws axes, load line and max power curve
        self.view.clicked.connect(self._on_click)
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

    # ------------------------------------------------- What the tools use (their "host")
    @property
    def mode_id(self):
        return self.mode.mode_id

    def show_message(self, text):
        self.statusBar().showMessage(text)

    def commit(self, message=None):
        """Finish an edit command: redraw the overlays, mark the document modified, and show
        an optional status message."""
        self.redraw_overlays()
        self.set_modified(True)
        if message:
            self.statusBar().showMessage(message)

    def redraw_overlays(self):
        self.overlay.redraw(
                doc=self.doc,
                image=self.image,
                axes_forced=self.mode.axes_forced(),
                load_line_highlighted=self.mode.load_line_highlighted())

    def animate_to_fit(self):
        """Smoothly zoom and pan back to the whole image."""
        bounds = self.image_item.sceneBoundingRect()
        self.view.animate_to(
                x=bounds.center().x(),
                y=bounds.center().y(),
                bounds=bounds,
                magnification=1.0)

    # ------------------------------------------------------------------ Menus and mode
    def _update_menu_state(self):
        self.menus.update(
                menu_state=self.mode.menu_state(),
                graph_entries=self.mode.graph_menu_entries(),
                can_save=self._can_save(),
                can_save_as=self._can_save_as())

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
        """File > Close: warn about unsaved changes, then return to Empty mode."""
        if self.mode_id == ModeId.EMPTY or not self._maybe_save():
            return

        self.mode.reset()
        self.overlay.forget()
        self.scene.clear()
        self.scene.setSceneRect(QRectF())
        self.view.hide_tip()
        self.image = None
        self.image_item = None
        self.doc = Document()
        self.set_mode(ModeId.EMPTY)
        self._update_title()
        self.statusBar().showMessage(EMPTY_MESSAGE)

    def _can_save_as(self):
        return self.mode.can_save_as()

    def _can_save(self):
        return self.doc.modified and self._can_save_as()

    def set_mode(self, mode_id):
        self.mode.leave()
        self.mode = mode_for(mode_id, self)
        self._update_menu_state()

    def set_modified(self, modified):
        self.doc.modified = modified
        if modified:
            self.mode.document_modified()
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
                    QMessageBox.StandardButton.Cancel)
            return answer == QMessageBox.StandardButton.Discard

        answer = QMessageBox.question(
                self,
                "Unsaved changes",
                f"{name} has been modified.\nDo you want to save your changes?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save)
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
                available_width=screen.width(),
                available_height=screen.height())
        left = screen.x() + (screen.width() - w) // 2
        top = screen.y() + WINDOW_FRAME_HEIGHT + (screen.height() - WINDOW_FRAME_HEIGHT - h) // 2
        self.setGeometry(
                QRect(
                        left,
                        top,
                        w,
                        h))

    def closeEvent(self, event):
        if self._maybe_save():
            event.accept()
        else:
            event.ignore()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.mode.handle_escape():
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
                "Written by Claude, an AI assistant made by Anthropic, using Python and PySide6.")

    def show_mouse_help(self):
        show_help_table(parent=self, title="Mouse", rows=mouse_help_rows(sys.platform))

    def show_keyboard_help(self):
        native = QKeySequence.SequenceFormat.NativeText
        show_help_table(
                parent=self,
                title="Keyboard",
                rows=keyboard_help_rows(key=lambda k: QKeySequence(k).toString(native)))

    # ------------------------------------------------------- Opening files
    def _set_image(self, img):
        """Display a new image. self.doc must already be the new document."""
        self.mode.reset()
        self.overlay.forget()
        self.scene.clear()

        self.image = img
        pix = QPixmap.fromImage(img)
        self.image_item = self.scene.addPixmap(pix)
        self.image_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.image_item.setZValue(0)

        m = 0.15 * max(img.width(), img.height())
        self.scene.setSceneRect(
                QRectF(
                        -m,
                        -m,
                        img.width() + 2 * m,
                        img.height() + 2 * m))
        self.view.resetTransform()
        self.fit_to_window()
        self._update_title()

    def open_file(self, kind, path=None):
        """Open a file of the given kind (the file name is asked for if path is None)."""
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                    self,
                    kind.open_title,
                    "",
                    kind.open_filter)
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
        self.set_mode(IMAGE_FILE.open_mode)  # a graphics file opens into Template mode
        self.recent.add(path)
        self.statusBar().showMessage("Image imported. Next: Graph > Define axes.")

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
            self.set_mode(kind.open_mode)  # templates and .pcg files open into Load Line mode
            self.recent.add(path)
            self.statusBar().showMessage(f"{kind.key.capitalize()} opened: {path}")
        except Exception as exc:  # a bug in the program, not a bad file: say where
            report_display_error(
                    parent=self,
                    kind=kind,
                    path=path,
                    exc=exc)

    # ------------------------------------------------------------------ Saving files
    def _save_kind(self):
        """The kind of file the current mode saves: a template or a load line graph."""
        return self.mode.save_kind()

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
        if not write_document(
                parent=self,
                doc=self.doc,
                kind=kind,
                path=path):
            return

        self.doc.file_paths[kind.key] = path
        self.doc.title_name = os.path.basename(path)  # the file saved last is shown in the title
        if kind is TEMPLATE_FILE:
            self.doc.base_template = os.path.abspath(path)  # later .pcg files are based on it
        self.recent.add(path)  # a file you just saved goes on the recent list too
        self.set_modified(False)
        self.statusBar().showMessage(f"Saved: {path}")

    # ------------------------------------------------------------------ Pointer
    def _on_left_viewport(self):
        if not self._menu_open:  # the pointer "leaves" the view while a context menu is open
            self.mode.pointer_left_viewport()

    def _on_click(self, pt):
        self.mode.on_click(pt)

    def _on_hover(self, scene_pt, vp_pos):
        text = self.mode.hover(scene_pt)
        if text is None:
            self.view.hide_tip()
        else:
            self.view.show_tip(text=text, vp_pos=vp_pos)

    # ------------------------------------------------------ Commands (what they do depends on the mode)
    def start_define_axes(self):
        self.mode.start_define_axes()

    def define_limit(self, limit):
        self.mode.define_limit(limit)

    def remove_limit(self, limit):
        self.mode.remove_limit(limit)

    def toggle_limit_visible(self, limit):
        self.mode.toggle_limit_visible(limit)

    def draw_resistor_load_line(self):
        self.mode.draw_resistor_load_line()

    def draw_constant_current_load_line(self):
        self.mode.draw_constant_current_load_line()

    def clear_load_line(self):
        self.mode.clear_load_line()

    def toggle_axes_visible(self):
        self.mode.toggle_axes_visible()

    def _show_context_menu(self, global_pos):
        """Right-click menu, available anywhere on the image; the mode says what is in it."""
        entries = self.mode.context_menu_entries(global_pos)
        if not entries:
            return

        menu = QMenu(self)
        add_entries(parent=self, menu=menu, entries=entries)
        self._menu_open = True  # the pointer may "leave" the view while the menu is open
        try:
            menu.exec(global_pos)
        finally:
            self._menu_open = False
