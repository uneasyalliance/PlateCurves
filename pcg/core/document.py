#
#  document.py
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

"""The document: everything about the file being worked on. No Qt."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field, replace

from .aliases import JsonDict
from .axis_calibration import AxisCalibration
from .constants import DEFAULT_GRID_CURRENT_V
from .data_paths import resolve, stored_form
from .display import Background
from .electrical_limits import ELECTRICAL_LIMITS, DefinedLimit
from .filekinds import IMAGE_FILE, FileKind
from .graph_type import GraphType
from .free_label import FreeLabel
from .signal_level import SignalLevel
from .version import VERSION
from .load_line_model import LoadLine


@dataclass
class Document:
    """All the data of the open file, with no Qt objects in it (so it can be tested alone).
    A fresh Document() is the Empty mode; opening or closing a file replaces it as a whole."""

    image_path: str = ""  # graphics file behind the displayed image
    image_sha256: str = ""  # checksum of that file; saved files store both
    graph_type: GraphType | None = None  # chosen when the image is imported (None only before that)
    screen_grid_V: float | None = None  # entered with a pentode graph at import; None for a triode
    axes: AxisCalibration | None = None
    # The grid voltage where grid current starts (the datasheet's, entered with the electrical limits); None: the
    # default. The swing is limited by it (no grid current while the grid is more negative).
    grid_current_V: float | None = None
    # The level of the test signal for the distortion estimate (set by the user); None: not set (there is no default,
    # and no estimate)
    distortion_level: SignalLevel | None = None
    # The defined limits by ElectricalLimit.key ("power", "voltage", "current"); one that is absent is not defined
    limits: dict[str, DefinedLimit] = field(default_factory=dict)
    # DC load line (with its grid tangents and operating point, if any), or None
    load_line: LoadLine | None = None
    # text the user put on the graph, not attached to anything
    free_labels: list[FreeLabel] = field(default_factory=list)
    title_name: str = ""  # name of the file loaded last (shown in the window title)
    modified: bool = False  # True if the file has unsaved changes
    # Where each kind of file was last opened from / saved to (FileKind.key -> path); used as
    # the default name in the save dialogs
    file_paths: dict[str, str] = field(default_factory=dict)  # FileKind.key -> path (RI#23)

    def grid_current_onset_V(self) -> float:
        """The grid voltage where grid current starts: the entered one, or the default."""
        return DEFAULT_GRID_CURRENT_V if self.grid_current_V is None else self.grid_current_V

    def axes_hidden(self) -> bool:
        """True if axes are defined but nothing of them is shown (lines, numbers and titles all hidden)."""
        axes = self.axes
        return axes is not None and not (axes.lines_visible or axes.numbers_visible or axes.titles_visible)

    def _label_displays(self) -> tuple[object, ...]:
        """Everything about how the labels with a background are shown (to compare before and after a change)."""
        axes = self.axes
        titles = None if axes is None else (axes.x_title, axes.y_title)
        line_label = None if self.load_line is None else self.load_line.label
        ac = None if self.load_line is None else self.load_line.ac_load
        return titles, dict(self.limits), line_label, ac, [label.placement for label in self.free_labels]

    def set_label_backgrounds(self, background: Background) -> bool:
        """Give every label the same background (the axis tick values have none). Returns True if any label changed."""
        before = self._label_displays()
        if self.axes is not None:
            self.axes.x_title = self.axes.x_title.with_background(background)
            self.axes.y_title = self.axes.y_title.with_background(background)
        for key, defined in self.limits.items():
            self.limits[key] = replace(defined, display=defined.display.with_background(background))
        if self.load_line is not None:
            self.load_line.label = self.load_line.label.with_background(background)
            ac = self.load_line.ac_load
            if ac is not None:
                self.load_line.ac_load = replace(ac, display=ac.display.with_background(background))
        for label in self.free_labels:
            label.placement = label.placement.with_background(background)
        return self._label_displays() != before

    def to_dict(self, kind: FileKind) -> JsonDict:
        """The contents of a saved file of this kind. The image itself is not stored, only its
        path and a checksum of the file."""
        data: JsonDict = {
                "format": kind.format,
                "version": VERSION,
                "image_path": stored_form(path=self.image_path, kind_key=IMAGE_FILE.key),
                "image_sha256": self.image_sha256,
                "graph_type": None if self.graph_type is None else self.graph_type.value,
                "axes": self.axes.to_dict() if self.axes else None}
        if self.screen_grid_V is not None:  # (a triode has none: the key is not there)
            data["screen_grid_V"] = self.screen_grid_V
        if self.grid_current_V is not None:  # (written only when entered)
            data["grid_current_V"] = self.grid_current_V
        if self.distortion_level is not None:  # (written only when set)
            data["distortion_level"] = self.distortion_level.to_dict()
        for limit in ELECTRICAL_LIMITS:
            defined = limit.defined(self)
            data[limit.file_key] = limit.to_dict(defined) if defined else None
        data["load_line"] = self.load_line.to_dict() if self.load_line else None
        if self.free_labels:
            data["labels"] = [label.to_dict() for label in self.free_labels]
        return data

    @classmethod
    def from_dict(cls, data: JsonDict, kind: FileKind, path: str) -> Document:
        """Build a Document from the contents of the file at `path`. The data must already have
        passed validate_document(). Raises ValueError if the values can't be used."""
        axes = None
        if data.get("axes"):
            axes = AxisCalibration.from_dict(data["axes"])
            axes.validate()
        limits: dict[str, DefinedLimit] = {}
        for limit in ELECTRICAL_LIMITS:
            if data.get(limit.file_key) is not None:
                limits[limit.key] = limit.from_dict(data[limit.file_key])
        default = cls()  # values for anything the file leaves out
        load_line = default.load_line
        if data.get("load_line"):
            load_line = LoadLine.from_dict(data["load_line"])

        level = data.get("distortion_level")
        free_labels = [FreeLabel.from_dict(item) for item in data.get("labels") or []]
        grid_current_V: float | None = None
        if data.get("grid_current_V") is not None:
            grid_current_V = float(data["grid_current_V"])

        screen_grid_V: float | None = None
        if data.get("screen_grid_V") is not None:  # RI#23: read as a float, like the other numbers
            screen_grid_V = float(data["screen_grid_V"])

        distortion_level: SignalLevel | None = None
        if level is not None:
            distortion_level = SignalLevel.from_dict(level)

        return cls(
                image_path=resolve(stored=data["image_path"], kind_key=IMAGE_FILE.key),
                image_sha256=data["image_sha256"],
                graph_type=GraphType(data["graph_type"]),
                screen_grid_V=screen_grid_V,
                grid_current_V=grid_current_V,
                distortion_level=distortion_level,
                axes=axes,
                limits=limits,
                load_line=load_line,
                free_labels=free_labels,
                title_name=os.path.basename(path),
                file_paths={kind.key: path})


def file_sha256(path: str) -> str:
    """SHA-256 (hex) of a file's bytes; used to check that a referenced image is the right one."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
