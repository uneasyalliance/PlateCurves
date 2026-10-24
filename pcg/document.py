"""The document: everything about the file being worked on. No Qt."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field, replace

from .aliases import JsonDict
from .axis_calibration import AxisCalibration
from .constants import VERSION
from .display import Background, LabelDisplay
from .electrical_limits import ELECTRICAL_LIMITS, DefinedLimit
from .filekinds import FileKind
from .load_line_model import LoadLine


@dataclass
class Document:
    """All the data of the open file, with no Qt objects in it (so it can be tested alone).
    A fresh Document() is the Empty mode; opening or closing a file replaces it as a whole."""

    image_path: str = ""  # graphics file behind the displayed image
    image_sha256: str = ""  # checksum of that file; saved files store both
    axes: AxisCalibration | None = None
    # The defined limits by ElectricalLimit.key ("power", "voltage", "current"); one that is absent is not defined
    limits: dict[str, DefinedLimit] = field(default_factory=dict)
    # DC load line (with its operating point, if any), or None. Only stored in .pcg files, never in templates.
    load_line: LoadLine | None = None
    # The label with the graph's data (the operating point's values, later more); it belongs to the graph, not to one
    # element. Only stored in .pcg files.
    data_label: LabelDisplay = LabelDisplay()
    base_template: str | None = None  # template file a .pcg is based on (stored in .pcg)
    title_name: str = ""  # name of the file loaded last (shown in the window title)
    modified: bool = False  # True if the file has unsaved changes
    # Where each kind of file was last opened from / saved to (FileKind.key -> path); used as
    # the default name in the save dialogs
    file_paths: dict = field(default_factory=dict)

    def axes_hidden(self) -> bool:
        """True if axes are defined but hidden (the right-click menu shows them again)."""
        return self.axes is not None and not self.axes.visible

    def _label_displays(self) -> tuple[object, ...]:
        """Everything about how the labels with a background are shown (to compare before and after a change)."""
        axes = self.axes
        titles = None if axes is None else (axes.x_title, axes.y_title)
        return titles, dict(self.limits), None if self.load_line is None else self.load_line.label, self.data_label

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
        self.data_label = self.data_label.with_background(background)
        return self._label_displays() != before

    def to_dict(self, kind: FileKind) -> JsonDict:
        """The contents of a saved file of this kind. The image itself is not stored, only its
        path and a checksum of the file."""
        data: JsonDict = {
                "format": kind.format,
                "version": VERSION,
                "image_path": self.image_path,
                "image_sha256": self.image_sha256,
                "axes": self.axes.to_dict() if self.axes else None}
        for limit in ELECTRICAL_LIMITS:
            defined = limit.defined(self)
            data[limit.file_key] = limit.to_dict(defined) if defined else None
        if kind.has_load_line:
            data["template_path"] = self.base_template  # the template this graph is based on
            data["load_line"] = self.load_line.to_dict() if self.load_line else None
            data["data_label"] = self.data_label.to_dict()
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
        data_label = default.data_label
        if kind.has_load_line and data.get("load_line"):
            load_line = LoadLine.from_dict(data["load_line"])
        if kind.has_load_line:
            data_label = LabelDisplay.from_dict(data.get("data_label"))

        if kind.has_load_line:
            base_template = data.get("template_path", default.base_template)
        else:
            base_template = os.path.abspath(path)

        return cls(
                image_path=data["image_path"],
                image_sha256=data["image_sha256"],
                axes=axes,
                limits=limits,
                load_line=load_line,
                data_label=data_label,
                base_template=base_template,
                title_name=os.path.basename(path),
                file_paths={kind.key: path})


def file_sha256(path: str) -> str:
    """SHA-256 (hex) of a file's bytes; used to check that a referenced image is the right one."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
