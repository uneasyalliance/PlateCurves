#
#  recent.py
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

"""The recently opened files, remembered between runs."""
import os
from collections.abc import Callable

from PySide6.QtCore import QSettings

MAX_RECENT = 8  # entries kept in File > Open Recent


class RecentFiles:
    """The list of recently opened files (images, templates, .pcg graphs), newest first.
    `on_change()` is called after every change, so the menu can be rebuilt."""

    def __init__(self, on_change: Callable[[], None]) -> None:
        self._settings = QSettings("PlateCurveGrapher", "PlateCurveGrapher")
        self._on_change = on_change
        recent = self._settings.value("recentFiles", [])
        if isinstance(recent, str):
            recent = [recent]
        self.paths = [str(p) for p in (recent if isinstance(recent, (list, tuple)) else [])][:MAX_RECENT]

    def _save(self) -> None:
        self._settings.setValue("recentFiles", self.paths)
        self._on_change()

    def add(self, path: str) -> None:
        path = os.path.abspath(path)
        self.paths = [path] + [p for p in self.paths if p != path]
        self.paths = self.paths[:MAX_RECENT]
        self._save()

    def remove(self, path: str) -> None:
        path = os.path.abspath(path)  # RI#16: as `add` stores it
        self.paths = [p for p in self.paths if p != path]
        self._save()

    def clear(self) -> None:
        self.paths = []
        self._save()
