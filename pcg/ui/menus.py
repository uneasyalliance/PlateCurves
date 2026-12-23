#
#  menus.py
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

"""The menu bar: building the menus and showing the menus and enabled items the current mode asks
for. The actions call methods of the window that owns the menus (see AppMenus)."""
from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Sequence
from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QMenu, QWidget

from .. import strings as STR
from ..core.filekinds import OPEN_KINDS
from .menu_entry import MenuEntry
from .tools.modes import MenuState
from ..presentation.window_names import window_item_texts
from ..core.shortcuts import (
        SC_CLOSE,
        SC_NEW_WINDOW,
        SC_FIT,
        SC_QUIT,
        SC_SAVE,
        SC_SAVE_AS,
        SC_ZOOM_IN,
        SC_ZOOM_OUT,
        Shortcut,
        StandardKey)

if TYPE_CHECKING:
    from .main_window import MainWindow


_STANDARD_KEYS = {
        StandardKey.ZOOM_IN: QKeySequence.StandardKey.ZoomIn,
        StandardKey.ZOOM_OUT: QKeySequence.StandardKey.ZoomOut}


def qt_key_sequence(shortcut: Shortcut) -> QKeySequence:
    """The Qt key sequence of a shortcut: the text as it is, or the platform's own key for a standard one."""
    if isinstance(shortcut, StandardKey):
        return QKeySequence(_STANDARD_KEYS[shortcut])

    return QKeySequence(shortcut)


def _add_action(
        parent: QWidget,
        menu: QMenu,
        text: str,
        slot: Callable[[], object],  # called with no arguments
        shortcut: Shortcut | list[Shortcut] | None = None) -> QAction:
    """Add an item to a menu. `shortcut` is a shortcut string or a list of them."""
    act = QAction(text, parent)
    act.triggered.connect(lambda _checked=False, s=slot: s())
    if shortcut:
        keys = shortcut if isinstance(shortcut, list) else [shortcut]
        act.setShortcuts([qt_key_sequence(k) for k in keys])
    menu.addAction(act)
    return act


def add_entries(parent: QWidget, menu: QMenu, entries: Iterable[MenuEntry | None]) -> None:
    """Fill `menu` with MenuEntry items (None = separator); a checkable item shows its state."""
    for entry in entries:
        if entry is None:
            menu.addSeparator()
            continue

        if entry.items:
            submenu = menu.addMenu(entry.text)
            submenu.setEnabled(entry.enabled)
            add_entries(parent=parent, menu=submenu, entries=entry.items)
            continue

        assert entry.slot is not None
        act = _add_action(
                parent=parent,
                menu=menu,
                text=entry.text,
                slot=entry.slot)
        act.setEnabled(entry.enabled)
        if entry.checked is not None:
            act.setCheckable(True)
            act.setChecked(entry.checked)


class AppMenus:
    """Builds the menu bar of `window` and keeps it right for the mode. The window must have
    these methods: open_file(kind=), open_recent(path), clear_recent(), save, save_as, save_as_template, close_file,
    new_window, quit_all, zoom_in, zoom_out, fit_to_window, show_using, show_about, show_mouse_help,
    show_keyboard_help (the items of the Graph and Load Line menus call whatever their entries say).
    Which menus and items are on or enabled is decided by the modes (modes.MenuState), not here."""

    def __init__(self, window: MainWindow) -> None:
        self._window = window
        w = window
        mb = w.menuBar()

        self._file_menu = file_menu = mb.addMenu(STR.MENU_FILE)

        self._open_acts: list[QAction] = []  # disabled while grid tangents are marked
        self._open_acts.append(self._add(
                menu=file_menu,
                text=STR.MENU_NEW_WINDOW,
                slot=w.new_window,
                shortcut=SC_NEW_WINDOW))
        for kind in OPEN_KINDS:  # Import graph image / Load graph template / Open graph
            open_act = self._add(
                    menu=file_menu,
                    text=kind.open_title,
                    slot=partial(w.open_file, kind=kind),
                    shortcut=kind.shortcut)
            self._open_acts.append(open_act)

        self._recent_menu = file_menu.addMenu(STR.MENU_OPEN_RECENT)
        self._busy = False  # grid tangents are being marked (RI#16: Open Recent stays off then, and while it is empty)
        self._save_act = self._add(
                menu=file_menu,
                text=STR.MENU_SAVE,
                slot=w.save,
                shortcut=SC_SAVE)
        self._save_as_act = self._add(
                menu=file_menu,
                text=STR.MENU_SAVE_AS,
                slot=w.save_as,
                shortcut=SC_SAVE_AS)
        self._save_template_act = self._add(
                menu=file_menu,
                text=STR.MENU_SAVE_TEMPLATE,
                slot=w.save_as_template)
        self._close_act = self._add(
                menu=file_menu,
                text=STR.MENU_CLOSE,
                slot=w.close_file,
                shortcut=SC_CLOSE)
        file_menu.addSeparator()
        self._add(
                menu=file_menu,
                text=STR.MENU_QUIT,
                slot=w.quit_all,
                shortcut=SC_QUIT)

        # "Graph" menu: the axes and the electrical limits. Its items come
        # from the mode (graph_menu_entries) and are rebuilt by update().
        self._graph_menu = mb.addMenu(STR.MENU_GRAPH)

        # "Load Line" menu (once there are axes): like the Graph menu, its items come from the mode
        # (load_line_menu_entries) and are rebuilt by update().
        self._load_line_menu = mb.addMenu(STR.MENU_LOAD_LINE)

        self._view_menu = view_menu = mb.addMenu(STR.MENU_VIEW)
        self._add(
                menu=view_menu,
                text=STR.MENU_ZOOM_IN,
                slot=w.zoom_in,
                shortcut=SC_ZOOM_IN)
        self._add(
                menu=view_menu,
                text=STR.MENU_ZOOM_OUT,
                slot=w.zoom_out,
                shortcut=SC_ZOOM_OUT)
        self._add(
                menu=view_menu,
                text=STR.MENU_FIT_TO_WINDOW,
                slot=w.fit_to_window,
                shortcut=SC_FIT)

        self._help_menu = help_menu = mb.addMenu(STR.MENU_HELP)
        self._add(menu=help_menu, text=STR.MENU_USING, slot=w.show_using)
        self._add(menu=help_menu, text=STR.MENU_ABOUT, slot=w.show_about)
        self._add(menu=help_menu, text=STR.MOUSE, slot=w.show_mouse_help)
        self._add(menu=help_menu, text=STR.KEYBOARD, slot=w.show_keyboard_help)

        self._window_menu = window_menu = QMenu(STR.MENU_WINDOW, w)  # (on the menu bar only with several windows)
        window_menu.aboutToShow.connect(self._fill_window_menu)

        # The names the modes use for the top-level menus (modes.MenuState.menus)
        self._top_menus = {
                "file": self._file_menu,
                "graph": self._graph_menu,
                "load_line": self._load_line_menu,
                "view": self._view_menu,
                "window": self._window_menu,
                "help": self._help_menu}
        self._names: Sequence[str] = []  # the menus the mode wanted last

    def _add(
            self,
            menu: QMenu,
            text: str,
            slot: Callable[[], object],
            shortcut: Shortcut | list[Shortcut] | None = None) -> QAction:
        return _add_action(
                parent=self._window,
                menu=menu,
                text=text,
                slot=slot,
                shortcut=shortcut)

    def refresh_window_menu(self) -> None:
        """Show or hide the Window menu (it is on the menu bar when there are several windows)."""
        self._refresh_menubar(self._names)

    def _fill_window_menu(self) -> None:
        """Window menu: one item per open window, the one this menu belongs to checked."""
        menu = self._window_menu
        menu.clear()
        windows = list(self._window.windows)
        texts = window_item_texts([win.window_name() for win in windows])
        for win, text in zip(windows, texts):
            act = QAction(text.replace("&", "&&"), menu)  # RI#14: owned by the menu, so clear() deletes it
            act.setCheckable(True)
            act.setChecked(win is self._window)
            act.triggered.connect(lambda _checked=False, target=win: target._bring_forward())
            menu.addAction(act)

    def rebuild_recent(self, paths: list[str]) -> None:
        """Fill File > Open Recent with these file paths."""
        w = self._window
        self._recent_menu.clear()
        for p in paths:
            act = QAction(os.path.basename(p).replace("&", "&&"), self._recent_menu)  # RI#14: clear() deletes it
            act.setStatusTip(p)
            act.setToolTip(p)
            act.triggered.connect(lambda _checked=False, path=p: w.open_recent(path))
            self._recent_menu.addAction(act)
        if paths:
            self._recent_menu.addSeparator()
            clear_act = QAction(STR.MENU_CLEAR_RECENT, self._recent_menu)  # RI#14
            clear_act.triggered.connect(lambda _checked=False: w.clear_recent())
            self._recent_menu.addAction(clear_act)
        self._update_recent_enabled()

    def update(
            self,
            menu_state: MenuState,
            graph_entries: list[MenuEntry | None],
            load_line_entries: list[MenuEntry | None],
            can_save: bool,  # File > Save is enabled
            can_save_as: bool) -> None:  # File > Save As is enabled
        """Put on the menu bar the menus the mode wants, fill the Graph and Load Line menus with their entries and
        enable / gray out the File menu's items. `menu_state` is a modes.MenuState; the rules for all of it are in the
        modes."""
        self._fill_menu(menu=self._graph_menu, entries=graph_entries)
        self._fill_menu(menu=self._load_line_menu, entries=load_line_entries)
        self._refresh_menubar(menu_state.menus)
        self._set_busy(menu_state.busy)

        self._save_act.setEnabled(can_save)
        self._save_as_act.setEnabled(can_save_as)
        self._save_template_act.setEnabled(can_save_as)
        self._close_act.setEnabled(menu_state.close)

    def _set_busy(self, busy: bool) -> None:
        """While a tool is busy only Quit is left in the File menu, and the Graph menu is off."""
        for act in self._open_acts:
            act.setEnabled(not busy)
        self._busy = busy
        self._update_recent_enabled()
        self._graph_menu.menuAction().setEnabled(not busy)

    def _update_recent_enabled(self) -> None:
        """RI#16: Open Recent is on when it has files and grid tangents are not being marked. (Its item in the File
        menu is the menu's action, which is what is turned on and off; the menu itself stays enabled.)"""
        self._recent_menu.menuAction().setEnabled(not self._busy and bool(self._recent_menu.actions()))

    def _fill_menu(self, menu: QMenu, entries: list[MenuEntry | None]) -> None:
        for submenu in menu.findChildren(QMenu):  # (the submenus made by the last fill)
            submenu.deleteLater()
        for act in menu.actions():
            menu.removeAction(act)
            act.deleteLater()
        add_entries(parent=self._window, menu=menu, entries=entries)

    def _refresh_menubar(self, names: Sequence[str]) -> None:
        """Put exactly these menus on the menu bar, in order.

        Menus are really added to / removed from the menu bar (rather than just hidden)
        because hiding top-level menus is not reliable on every platform."""
        self._names = names
        names = list(names)
        if len(self._window.windows) > 1 and "help" in names:  # the Window menu is there with several windows
            self._fill_window_menu()  # (filled now: macOS does not show a menu that has no items)
            names.insert(names.index("help"), "window")
        wanted = [self._top_menus[name] for name in names]
        mb = self._window.menuBar()
        if mb.actions() == [m.menuAction() for m in wanted]:
            return

        for act in mb.actions():
            mb.removeAction(act)
        for m in wanted:
            m.menuAction().setVisible(True)
            mb.addMenu(m)
