#
#  main_window.py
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

"""The main window: the document and the application mode, the commands, and the wiring between
the view, the menus, the axis tool, the overlay renderer and the file functions."""
from __future__ import annotations

import os
import sys
from collections.abc import Callable

from PySide6.QtCore import (
        QRect,
        QRectF,
        Qt)
from PySide6.QtGui import (
        QCloseEvent,
        QImage,
        QKeyEvent,
        QKeySequence,
        QPixmap)
from PySide6.QtWidgets import (
        QApplication,
        QFileDialog,
        QGraphicsPixmapItem,
        QGraphicsScene,
        QLabel,
        QMainWindow,
        QMenu,
        QMessageBox)

from .. import strings as STR

from ..calc.gauge_geometry import StepKind
from ..core import grid_rules
from ..core.constants import WINDOW_FRAME_HEIGHT
from ..core.data_paths import HELP_PATH, LICENSE_PATH, existing_folder
from ..core.document import Document
from ..core.version import VERSION
from ..core.electrical_limits import ElectricalLimit
from ..core.geometry import default_window_size
from ..core.graph_type import GraphType
from ..core.aliases import GlobalPoint, ImagePoint, ViewportPoint
from ..core.activity import Activity
from ..core.mode_id import ModeId
from ..core.filekinds import (
        GRAPH_FILE,
        IMAGE_FILE,
        TEMPLATE_FILE,
        FileKind,
        kind_for_path)

from ..presentation.graph_data import graph_data_groups, readout_info, readout_warnings, warning_summary
from ..presentation.help_text import keyboard_help_rows, mouse_help_rows, using_guide
from ..presentation.idle_hint import IDLE_HINTS, idle_hint

from .graph_view import GraphView
from .tools.axis_tool import all_prompts
from .tools.label_drag import LabelDrag
from .tools.operating_drag import OperatingDrag
from .tools.modes import EmptyMode, mode_for
from .menus import AppMenus, add_entries, qt_key_sequence
from .overlay import OverlayRenderer
from .recent import RecentFiles
from .graph_labels import GraphLabels
from .grid_panel import GridTangentPanel
from .side_panel import SIDE_PANEL_WIDTH, SidePanel, with_side_panel
from .qt_points import qpoint_of
from .style import Z_IMAGE, warning_style
from .dialogs import (
        ChoiceNumber,
        ask_anyway,
        ask_choice,
        show_about,
        show_help_table,
        show_markdown,
        show_notice,
        show_text)
from .files import (
    ask_save_path,
    load_image_document,
    load_saved_document,
    report_display_error,
    write_document)

MIN_GRAPH_WIDTH = 400  # narrowest the graph area can get when the window is made narrower
NEW_WINDOW_OFFSET = 30  # screen pixels a new window is moved right and down from the one it was made from
MENU_ZOOM_STEP = 1.25  # View > Zoom in multiplies the zoom by this, Zoom out divides by it


def instruction_texts() -> list[str]:
    """Every hint and prompt that is shown in the instructions section (it is made tall enough for the longest)."""
    return [*IDLE_HINTS, *all_prompts(), STR.OPERATING_PICK_PROMPT]


class MainWindow(QMainWindow):
    windows: list[MainWindow] = []  # every open window (each has its own graph); keeps them alive
    shared_recent: RecentFiles | None = None  # RI#16: one list of recent files for all the windows

    def __init__(self) -> None:
        super().__init__()
        MainWindow.windows.append(self)
        self.doc = Document()  # the data of the open file (axes, curves, image path, modified...)
        self.mode = EmptyMode(self)  # what the program does now (see modes.py)
        self.image: QImage | None = None  # the graphics file being displayed
        self.image_item: QGraphicsPixmapItem | None = None
        self._menu_open = False  # a context menu is open

        self._set_default_window()

        self.scene = QGraphicsScene(self)
        self.view = GraphView(self.scene)
        self.side_panel = SidePanel()  # the data readout and the instructions, right of the graph
        self.view.setMinimumWidth(MIN_GRAPH_WIDTH)
        self.setCentralWidget(with_side_panel(view=self.view, side=self.side_panel))
        self._grid_panel: GridTangentPanel | None = None  # made when the first session needs it (`grid_panel`)
        self._fit_instructions()
        self.warning_label = QLabel()  # at the right of the status bar: what is outside a limit, in red
        self.warning_label.setStyleSheet(warning_style(self))  # RI#38
        self.statusBar().addPermanentWidget(self.warning_label)
        self.graph_labels = GraphLabels(scene=self.scene, host=self)
        self.overlay = OverlayRenderer(scene=self.scene, graph_labels=self.graph_labels)  # draws the graph
        self.label_drag = LabelDrag(self)  # moving a label by press-and-hold, then drag
        self.view.label_drag = self.label_drag
        self.operating_drag = OperatingDrag(self)  # moving the operating point by press-and-hold on its dot
        self.view.operating_drag = self.operating_drag
        self.view.gauge_input = self  # the keys and the wheel that slide and turn the tangent gauge
        self.view.clicked.connect(self._on_click)
        self.view.dragged.connect(self._on_drag)
        self.view.hovered.connect(self._on_hover)
        self.view.pointer_exited.connect(self.view.hide_tip)
        self.view.viewport_exited.connect(self._on_viewport_exited)
        self.view.setFocus()
        self.view.context_requested.connect(self._show_context_menu)

        if MainWindow.shared_recent is None:
            MainWindow.shared_recent = RecentFiles(MainWindow.refresh_recent_menus)  # remembered between runs
        self.recent = MainWindow.shared_recent
        self.menus = AppMenus(self)
        self.menus.rebuild_recent(self.recent.paths)
        self.update_menus()  # also decides which menus are on the menu bar
        self.statusBar().showMessage(STR.MSG_EMPTY)
        self._update_title()
        self._update_side_panel()
        MainWindow.refresh_window_menus()  # (the Window menu appears with the second window)

    @staticmethod
    def refresh_recent_menus() -> None:
        """RI#16: the recent files changed: rebuild File > Open Recent in every window."""
        recent = MainWindow.shared_recent
        assert recent is not None
        for win in MainWindow.windows:
            menus = getattr(win, "menus", None)
            if menus is not None:
                menus.rebuild_recent(recent.paths)

    @staticmethod
    def refresh_window_menus() -> None:
        """Show or hide the Window menu of every window (it is there while there are several windows)."""
        for win in MainWindow.windows:
            menus = getattr(win, "menus", None)
            if menus is not None:
                menus.refresh_window_menu()

    def window_name(self) -> str:
        """What the Window menu calls this window: its graph's name, marked when modified."""
        name = self.doc.title_name or (STR.WINDOW_EMPTY if self.mode_id == ModeId.EMPTY else STR.TITLE_UNTITLED)
        return name + (STR.TITLE_MODIFIED if self.doc.modified else "")

    def bring_forward(self) -> None:
        """Show this window on top of the others and give it the keyboard."""
        self.show()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------- What the tools use (their "host")
    @property
    def mode_id(self) -> ModeId:
        return self.mode.mode_id

    def show_status_message(self, text: str) -> None:
        """An informational message (what happened, what is wrong): on the status line."""
        self.statusBar().showMessage(text)

    def show_prompt(self, text: str) -> None:
        """What the user is asked to do now (click here, Esc cancels): in the instructions section of the side panel."""
        self.side_panel.show_prompt(text)

    def clear_prompt(self) -> None:
        self.side_panel.clear_prompt()

    @property
    def grid_panel(self) -> GridTangentPanel:
        """The window's one grid tangent panel, in the instructions section: made when the first session needs it, then
        used by every GridTool (one per opened graph), each binding its buttons to itself."""
        if self._grid_panel is None:
            self._grid_panel = GridTangentPanel(
                    parent=self.side_panel.instructions_parent(),
                    view=self.view,
                    set_height=self.side_panel.set_panel_height)
            self.side_panel.add_instructions(self._grid_panel)

        return self._grid_panel

    def _fit_instructions(self) -> None:
        """Set the height of the side panel's instructions section for the longest hint or prompt (a tool's own panel
        sets its height when it is shown)."""
        self.side_panel.fit_instructions(instruction_texts())

    def commit(self, message: str | None = None) -> None:
        """Finish an edit command: redraw the overlays, mark the document modified, and show
        an optional status message."""
        self.clear_prompt()
        self.redraw_overlays()
        self.set_modified(True)
        if message:
            self.statusBar().showMessage(message)

    def _update_side_panel(self) -> None:
        """The data readout, and the hint for what to do next (shown when no tool is running)."""
        preview = self.mode.operating_preview()
        warnings = readout_warnings(doc=self.doc, operating_preview=preview)
        self.side_panel.set_readout(
                groups=graph_data_groups(doc=self.doc, operating_preview=preview),
                info=readout_info(doc=self.doc, operating_preview=preview),
                warned=frozenset(warning.row for warning in warnings if warning.row is not None))
        self.warning_label.setText(warning_summary(warnings))
        self.warning_label.setToolTip("\n".join(warning.text for warning in warnings))
        idle = self.mode.activity() is Activity.IDLE
        hint = idle_hint(doc=self.doc, image_open=self.image is not None) if idle else ""
        self.side_panel.set_hint(hint)

    def redraw_overlays(self) -> None:
        preview = self.mode.operating_preview()
        self._update_side_panel()
        self.overlay.redraw(
                doc=self.doc,
                image=self.image,
                axes_forced=self.mode.axes_forced(),
                load_line_highlighted=self.mode.load_line_highlighted(),
                ac_line_highlighted=self.mode.ac_line_highlighted(),
                operating_preview=preview,
                grid_labels_forced=self.mode.grid_labels_forced(),
                gauge=self.mode.grid_gauge(),
                fit_scale=self._fit_scale(),
                load_line_forced=self.mode.activity() in (Activity.CHOOSING_OPERATING_POINT, Activity.GRID_SESSION),
                hidden_line=self.mode.grid_hidden_line())

    def _fit_scale(self) -> float:
        """The zoom at which the whole image fits the view (screen pixels per image pixel); 1 if not known."""
        image = self.image
        if image is None or image.width() <= 0 or image.height() <= 0:
            return 1.0

        extent = self.view.viewport_extent()
        if extent.width <= 0 or extent.height <= 0:
            return 1.0

        return min(extent.width / image.width(), extent.height / image.height())

    def center_view_on(self, scene_point: ImagePoint) -> None:
        """Smoothly pan, keeping the zoom, to put this scene point in the middle of the view (as far as the image
        allows)."""
        if self.image_item is None:
            return

        bounds = self.image_item.sceneBoundingRect()
        extent = self.view.viewport_extent()
        if bounds.isEmpty() or extent.width <= 0 or extent.height <= 0:
            return

        fit = min(extent.width / bounds.width(), extent.height / bounds.height())
        self.view.animate_to(
                x=scene_point.x,
                y=scene_point.y,
                bounds=bounds,
                magnification=self.view.zoom_scale() / fit)

    def animate_to_fit(self) -> None:
        """Smoothly zoom and pan back to the whole image."""
        assert self.image_item is not None
        bounds = self.image_item.sceneBoundingRect()
        self.view.animate_to(
                x=bounds.center().x(),
                y=bounds.center().y(),
                bounds=bounds,
                magnification=1.0)

    # ------------------------------------------------------------------ Menus and mode
    def update_menus(self) -> None:
        """Bring the menus up to date with the mode (the tools call this when their state changes)."""
        self.menus.update(
                menu_state=self.mode.menu_state(),
                graph_entries=self.mode.graph_menu_entries(),
                can_save=self._can_save(),
                can_save_as=self._can_save_as())

    def clear_recent(self) -> None:
        self.recent.clear()

    def open_recent(self, path: str) -> None:
        if not os.path.exists(path):
            QMessageBox.warning(self, STR.MENU_OPEN_RECENT, STR.OPEN_RECENT_MISSING.format(path=path))
            self.recent.remove(path)
            return

        self.open_file(kind=kind_for_path(path), path=path)

    def new_window(self) -> MainWindow:
        """File > New Window: another, empty window, a little down and right of this one."""
        win = MainWindow()
        win.move(self.x() + NEW_WINDOW_OFFSET, self.y() + NEW_WINDOW_OFFSET)
        win.show()
        return win

    def quit_all(self) -> None:
        """File > Quit: close every window (each asks about its own unsaved changes)."""
        QApplication.closeAllWindows()

    def _graph_window(self) -> MainWindow:
        """The window a graph that is being opened goes in: this one if it is empty, otherwise a new one."""
        if self.mode_id == ModeId.EMPTY:
            return self

        return self.new_window()

    def _window_with_file(self, path: str) -> MainWindow | None:
        """The window that has the saved graph file `path` open (None if there is none)."""
        here = os.path.realpath(path)
        for win in MainWindow.windows:
            opened = win.doc.file_paths.get(GRAPH_FILE.key)
            if win.mode_id != ModeId.EMPTY and opened and os.path.realpath(opened) == here:
                return win

        return None

    def close_file(self) -> None:
        """File > Close: warn about unsaved changes, then return to Empty mode."""
        if self.mode_id == ModeId.EMPTY or not self._maybe_save():
            return

        self.mode.reset()
        self.label_drag.cancel()
        self.operating_drag.cancel()
        self.view.stop_animation()  # RI#15: a zoom or pan under way would go on with the old graph's targets
        self.overlay.forget()
        self.scene.clear()
        self.scene.setSceneRect(QRectF())
        self.view.hide_tip()
        self.image = None
        self.image_item = None
        self.doc = Document()
        self.set_mode(ModeId.EMPTY)
        self._update_title()
        self.statusBar().showMessage(STR.MSG_EMPTY)

    def _can_save_as(self) -> bool:
        return self.mode.can_save_as()

    def _can_save(self) -> bool:
        return self.doc.modified and self._can_save_as()

    def set_mode(self, mode_id: ModeId) -> None:
        self.mode.leave()
        self.clear_prompt()
        self.mode = mode_for(mode_id=mode_id, host=self)
        self.update_menus()
        self._update_side_panel()

    def set_modified(self, modified: bool) -> None:
        self.doc.modified = modified
        if modified:
            self.mode.document_modified()
        self._update_title()
        self.update_menus()

    def _update_title(self) -> None:
        name = STR.TITLE_NAME.format(name=self.doc.title_name) if self.doc.title_name else ""
        suffix = STR.TITLE_MODIFIED if self.doc.modified else ""
        self.setWindowTitle(STR.APP_TITLE.format(app=STR.APP_NAME, name=name, suffix=suffix))

    def _maybe_save(self, before_save: Callable[[], None] | None = None) -> bool:
        """If the loaded file has unsaved changes, ask what to do.
        Returns True if it is OK to continue (saved, discarded, or nothing to save). `before_save` is called just
        before saving, when the answer is Save."""
        if not self.doc.modified:
            return True

        name = self.doc.title_name or STR.UNSAVED_CURRENT_FILE
        answer = QMessageBox.question(
                self,
                STR.UNSAVED_TITLE,
                STR.UNSAVED_ASK_SAVE.format(name=name),
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save)
        if answer == QMessageBox.StandardButton.Cancel:
            return False

        if answer == QMessageBox.StandardButton.Save:
            if before_save is not None:
                before_save()
            self.save()
            return not self.doc.modified  # still modified => save was cancelled or failed

        return True  # Discard

    def _set_default_window(self) -> None:
        """The window is always opened as a 4:3 window, as tall as the main screen allows, in
        the middle of it."""
        screen = QApplication.primaryScreen().availableGeometry()
        size = default_window_size(
                available_width=screen.width(),
                available_height=screen.height(),
                side_width=SIDE_PANEL_WIDTH)
        left = screen.x() + (screen.width() - size.width) // 2
        top = screen.y() + WINDOW_FRAME_HEIGHT + (screen.height() - WINDOW_FRAME_HEIGHT - size.height) // 2
        self.setGeometry(QRect(left, top, round(size.width), round(size.height)))

    def closeEvent(self, event: QCloseEvent) -> None:
        # RI#12: a session in progress (grid tangents being marked, a point being picked) is dropped only on the way
        # out: before saving, so that it is not saved half done, and when the window closes. Cancel keeps it.
        if self._maybe_save(before_save=self.mode.reset):
            self.mode.reset()
            if self in MainWindow.windows:
                MainWindow.windows.remove(self)
            MainWindow.refresh_window_menus()
            event.accept()
        else:
            event.ignore()

    def gauge_step(self, kind: StepKind, direction: int, fast: bool) -> bool:
        return self.mode.gauge_step(kind=kind, direction=direction, fast=fast)

    def gauge_wheel(self, notches: float, fast: bool = False) -> bool:
        return self.mode.gauge_wheel(notches=notches, fast=fast)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        escape_used = event.key() == Qt.Key.Key_Escape and (
                self.label_drag.handle_escape() or self.operating_drag.handle_escape() or self.mode.handle_escape())
        if escape_used:
            event.accept()
            return

        finish = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)  # (Cmd on macOS)
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.mode.handle_enter(finish=finish):
            event.accept()
            return

        super().keyPressEvent(event)

    # ------------------------------------------------------------------ View and Help
    def fit_to_window(self) -> None:
        if self.image_item is not None:
            self.view.fit_item(self.image_item)

    def zoom_in(self) -> None:
        self.view.zoom_by(factor=MENU_ZOOM_STEP, pivot=self.mode.zoom_pivot())

    def zoom_out(self) -> None:
        self.view.zoom_by(factor=1 / MENU_ZOOM_STEP, pivot=self.mode.zoom_pivot())

    def show_using(self) -> None:
        """Help > Using Plate Curve Grapher: the user guide (help/using.md), in a window of its own."""
        try:
            text = using_guide(HELP_PATH)
        except OSError as error:
            show_notice(
                    parent=self,
                    title=STR.MENU_USING,
                    message=STR.USING_UNREADABLE.format(path=HELP_PATH, error=error))
            return

        show_markdown(parent=self, title=STR.MENU_USING, text=text)

    def show_about(self) -> None:
        show_about(
                parent=self,
                title=STR.MENU_ABOUT,
                text=STR.ABOUT_TEXT.format(version=VERSION),
                link_text=STR.LICENSE_TITLE,
                on_link=self.show_license)

    def show_license(self) -> None:
        """The About box's license link: the LICENSE file of the program folder, in a window of its own."""
        try:
            with open(LICENSE_PATH, encoding="utf-8", errors="replace") as file:
                text = file.read()
        except OSError as error:
            show_notice(
                    parent=self,
                    title=STR.LICENSE_TITLE,
                    message=STR.LICENSE_UNREADABLE.format(path=LICENSE_PATH, error=error))
            return

        show_text(parent=self, title=STR.LICENSE_TITLE, text=text)

    def show_mouse_help(self) -> None:
        show_help_table(parent=self, title=STR.MOUSE, rows=mouse_help_rows(sys.platform))

    def show_keyboard_help(self) -> None:
        native = QKeySequence.SequenceFormat.NativeText
        show_help_table(
                parent=self,
                title=STR.KEYBOARD,
                rows=keyboard_help_rows(key=lambda k: qt_key_sequence(k).toString(native)))

    # ------------------------------------------------------- Opening files
    def _set_image(self, img: QImage) -> None:
        """Display a new image. self.doc must already be the new document."""
        self.mode.reset()
        self.label_drag.cancel()
        self.operating_drag.cancel()
        self.view.stop_animation()  # RI#15
        self.overlay.forget()
        self.scene.clear()

        self.image = img
        pix = QPixmap.fromImage(img)
        self.image_item = item = self.scene.addPixmap(pix)
        item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        item.setZValue(Z_IMAGE)

        m = 0.15 * max(img.width(), img.height())
        self.scene.setSceneRect(
                QRectF(-m,
                       -m,
                       img.width() + 2 * m,
                       img.height() + 2 * m))
        self.view.resetTransform()
        self.fit_to_window()
        self._update_title()

    def open_file(self, kind: FileKind, path: str | None = None) -> None:
        """Open a file of the given kind (the file name is asked for if path is None)."""
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                    self,
                    kind.open_title,
                    existing_folder(kind.key),
                    kind.open_filter)
        if not path:
            return

        if kind is IMAGE_FILE:
            self._open_image(path)
        else:
            self._open_saved(kind=kind, path=path)

    def _open_image(self, path: str) -> None:
        loaded = load_image_document(parent=self, path=path)
        if loaded is None:
            return

        doc, img = loaded
        kinds = list(GraphType)
        chosen = ask_choice(  # (the type has to be chosen: cancelling leaves everything as it was)
                parent=self,
                title=STR.GRAPH_TYPE_DIALOG_TITLE,
                note=STR.GRAPH_TYPE_DIALOG_NOTE,
                options=[kind.title for kind in kinds],
                picture=img,
                number=ChoiceNumber(
                        option=next(i for i, kind in enumerate(kinds) if kind.has_screen_grid),
                        label=STR.SCREEN_GRID_PROMPT,
                        hint=STR.UNIT_VOLT))
        if chosen is None:
            return

        doc.graph_type = kinds[chosen.option]
        doc.screen_grid_V = chosen.number
        target = self._graph_window()
        target.doc = doc
        target._set_image(img)
        target.set_mode(ModeId.GRAPH)
        self.recent.add(path)
        target.statusBar().showMessage(STR.MSG_IMAGE_IMPORTED)

    def _open_saved(self, kind: FileKind, path: str) -> None:
        """Open a template or a .pcg graph file (kind says which)."""
        already = None if kind.is_template else self._window_with_file(path)
        if already is not None:  # a graph file is open in one window only: bring that one forward
            already.bring_forward()
            if self.mode_id == ModeId.EMPTY:  # (an empty window has nothing to save: it is not needed any more)
                self.close()
            return

        loaded = load_saved_document(parent=self, kind=kind, path=path)
        if loaded is None:
            return

        doc, img = loaded
        if kind.is_template:
            doc.title_name = STR.TITLE_UNTITLED  # the new work is an untitled graph
        target = self._graph_window()
        try:
            target.doc = doc
            target._set_image(img)  # the title shows the file just opened
            target.redraw_overlays()
            target.set_mode(ModeId.GRAPH)
            self.recent.add(path)
            target.statusBar().showMessage(STR.OPENED.format(kind=kind.name.capitalize(), path=path))
        except Exception as exc:  # a bug in the program, not a bad file: say where
            report_display_error(
                    parent=target,
                    kind=kind,
                    path=path,
                    exc=exc)

    # ------------------------------------------------------------------ Saving files
    def save(self) -> None:
        """File > Save: write to the file this document already has a name for, without asking;
        an untitled document asks for a name first (like Save As)."""
        if not self._can_save():
            return

        path = self.doc.file_paths.get(GRAPH_FILE.key)
        if path:
            if self._confirm_tangent_order():
                self._save_graph_to(path)
        else:
            self.save_as()

    def save_as(self) -> None:
        """File > Save As: ask for a file name (warning before replacing an existing file)."""
        if not self._can_save_as() or not self._confirm_tangent_order():
            return

        path = ask_save_path(parent=self, kind=GRAPH_FILE, default=self.doc.file_paths.get(GRAPH_FILE.key, ""))
        if path:
            self._save_graph_to(path)

    def save_as_template(self) -> None:
        """File > Save as Template: ask for a template file name and write everything the graph has to it. The
        document stays the unsaved (or saved) graph it was; later graphs saved from it are based on the template."""
        if not self._can_save_as() or not self._confirm_tangent_order():
            return

        path = ask_save_path(parent=self, kind=TEMPLATE_FILE, default=self.doc.file_paths.get(TEMPLATE_FILE.key, ""))
        if not path:
            return

        written = write_document(
                parent=self,
                doc=self.doc,
                kind=TEMPLATE_FILE,
                path=path)
        if not written:
            return

        self.doc.file_paths[TEMPLATE_FILE.key] = path
        self.recent.add(path)
        self.statusBar().showMessage(STR.SAVED_TEMPLATE.format(path=path))

    def _confirm_tangent_order(self) -> bool:
        """True if the file may be written: the grid voltage tangents are in order, or the user wants it saved anyway
        (nothing can be calculated from tangents that are out of order)."""
        unordered = grid_rules.unordered_lines(self.doc.load_line)
        if unordered is None:
            return True

        return ask_anyway(
                parent=self,
                title=STR.GRID_SAVE_TITLE,
                message=STR.GRID_UNORDERED.format(lines=unordered),
                anyway=STR.GRID_SAVE_ANYWAY,
                keep=STR.GRID_SAVE_CANCEL)

    def _save_graph_to(self, path: str) -> None:
        written = write_document(
                parent=self,
                doc=self.doc,
                kind=GRAPH_FILE,
                path=path)
        if not written:
            return

        self.doc.file_paths[GRAPH_FILE.key] = path
        self.doc.title_name = os.path.basename(path)  # the file saved last is shown in the title
        self.recent.add(path)  # a file you just saved goes on the recent list too
        self.set_modified(False)
        self.statusBar().showMessage(STR.SAVED.format(path=path))

    # ------------------------------------------------------------------ Pointer
    def _on_viewport_exited(self) -> None:
        if not self._menu_open:  # the pointer "leaves" the view while a context menu is open
            self.mode.pointer_exited_viewport()

    def _on_click(self, pt: ImagePoint) -> None:
        self.mode.on_click(pt)

    def _on_drag(self, pt: ImagePoint) -> None:
        self.mode.on_drag(pt)

    def _on_hover(self, scene_pt: ImagePoint, vp_pos: ViewportPoint) -> None:
        text = self.mode.hover(scene_pt)
        if text is None:
            self.view.hide_tip()
        else:
            self.view.show_tip(text=text, vp_pos=vp_pos)

    # ------------------------------------------------------ Commands (what they do depends on the mode)
    def start_define_axes(self) -> None:
        self.mode.start_define_axes()

    def edit_limits(self) -> None:
        self.mode.edit_limits()

    def remove_limit(self, limit: ElectricalLimit) -> None:
        self.mode.remove_limit(limit)

    def draw_resistor_load_line(self) -> None:
        self.mode.draw_resistor_load_line()

    def draw_resistor_cathode_load_line(self) -> None:
        self.mode.draw_resistor_cathode_load_line()

    def draw_constant_current_load_line(self) -> None:
        self.mode.draw_constant_current_load_line()

    def clear_load_line(self) -> None:
        self.mode.clear_load_line()

    def select_operating_point(self) -> None:
        self.mode.select_operating_point()

    def set_operating_point_by_parameters(self) -> None:
        self.mode.set_operating_point_by_parameters()

    def set_operating_point_for_maximum_swing(self) -> None:
        self.mode.set_operating_point_for_maximum_swing()

    def set_distortion_level(self) -> None:
        self.mode.set_distortion_level()

    def remove_operating_point(self) -> None:
        self.mode.remove_operating_point()

    def set_ac_load_line(self) -> None:
        self.mode.set_ac_load_line()

    def remove_ac_load_line(self) -> None:
        self.mode.remove_ac_load_line()

    def remove_grid_tangents(self) -> None:
        self.mode.remove_grid_tangents()

    def mark_grid_tangents(self) -> None:
        self.mode.mark_grid_tangents()

    def mark_ac_grid_tangents(self) -> None:
        self.mode.mark_ac_grid_tangents()

    def remove_ac_grid_tangents(self) -> None:
        self.mode.remove_ac_grid_tangents()

    def finish_marking_grid(self) -> None:
        self.mode.finish_marking_grid()

    def cancel_marking_grid(self) -> None:
        self.mode.cancel_marking_grid()

    def _show_context_menu(self, global_pos: GlobalPoint) -> None:
        """Right-click menu, available anywhere on the image; the mode says what is in it."""
        entries = self.mode.context_menu_entries(global_pos)
        if not entries:
            return

        menu = QMenu(self)
        add_entries(parent=menu, menu=menu, entries=entries)  # RI#14: the actions go with the menu
        self._menu_open = True  # the pointer may "leave" the view while the menu is open
        try:
            menu.exec(qpoint_of(global_pos))
        finally:
            self._menu_open = False
            menu.deleteLater()  # RI#14: a new menu is made for every right-click
