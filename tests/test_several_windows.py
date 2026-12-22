#
#  test_several_windows.py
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
"""Several windows, through the real MainWindow and AppMenus (with fake Qt): what one window does to the menus of the
others (the Window menu, Open Recent), and choosing a window in the Window menu."""
from helpers import patched, Checks
import qt_stubs  # noqa: F401

import pcg.ui.main_window as mw
import pcg.ui.menus as menus

check = Checks()


class Signal:
    def connect(self, slot):
        self.slot = slot


class Action:
    def __init__(self, text, parent):
        self.text, self.triggered = text, Signal()

    def setCheckable(self, on):
        pass

    def setChecked(self, on):
        self.checked = on


class Menu:
    def __init__(self):
        self.actions = []

    def clear(self):
        self.actions = []

    def addAction(self, action):
        self.actions.append(action)


####################################################################################################
##  APPLICATION SHELL  >  Windows and start-up
####################################################################################################
def test_several_windows():
    refreshed, rebuilt = [], []  # (the AppMenus objects asked to redo a menu)
    real_refresh, real_rebuild = menus.AppMenus.refresh_window_menu, menus.AppMenus.rebuild_recent
    window = dict(  # (the window's size and place need a real screen)
        _set_default_window=lambda self: None, x=lambda self: 0, y=lambda self: 0, move=lambda self, x, y: None)
    app_menus = dict(
        refresh_window_menu=lambda self: refreshed.append(self) or real_refresh(self),
        rebuild_recent=lambda self, paths: rebuilt.append(self) or real_rebuild(self, paths))
    with patched(mw.MainWindow, **window), patched(menus.AppMenus, **app_menus):

        first = mw.MainWindow()
        refreshed.clear()
        second = first.new_window()
        check(mw.MainWindow.windows == [first, second], "two windows")
        check(first._menus in refreshed and second._menus in refreshed, "a new window: both Window menus are redone")

        rebuilt.clear()
        first._recent.add("/tmp/a.pcg")
        check(first._menus in rebuilt and second._menus in rebuilt, "a new recent file: both Open Recent menus are rebuilt")

        with patched(menus, QAction=Action):
            window_menu = first._menus._window_menu = Menu()
            first._menus._fill_window_menu()
            check([a.checked for a in window_menu.actions] == [True, False], "one item per window, this window's checked")
            raised = []
            second.raise_ = lambda: raised.append(second)
            window_menu.actions[1].triggered.slot()
            check(raised == [second], "choosing a window brings it forward")

        refreshed.clear()
        second.close_file()
        second.closeEvent(type("Event", (), {"accept": lambda s: None, "ignore": lambda s: None})())
        check(mw.MainWindow.windows == [first] and first._menus in refreshed, "closing a window: the Window menu is redone")


test_several_windows()
check.finish()
