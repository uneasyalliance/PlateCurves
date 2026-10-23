"""The document: everything about the file being worked on. No Qt."""
from __future__ import annotations

import hashlib
import os
from dataclasses import asdict, dataclass, field

from .aliases import JsonDict, Point
from .axis_calibration import AxisCalibration
from .constants import VERSION
from .electrical_limits import ELECTRICAL_LIMITS
from .filekinds import FileKind


@dataclass
class Document:
    """All the data of the open file, with no Qt objects in it (so it can be tested alone).
    A fresh Document() is the Empty mode; opening or closing a file replaces it as a whole."""

    image_path: str = ""  # graphics file behind the displayed image
    image_sha256: str = ""  # checksum of that file; saved files store both
    axes: AxisCalibration | None = None
    axes_visible: bool = True  # False = axes are defined but hidden (right-click menu)
    power_watts: float | None = None  # max-power value in watts, or None if no curve
    power_visible: bool = True  # False = the max power curve is hidden
    max_voltage: float | None = None  # max-voltage line in volts, or None
    voltage_visible: bool = True
    max_current: float | None = None  # max-current line in mA, or None
    current_visible: bool = True
    # DC load line, or None. Only stored in .pcg files, never in templates.
    #   {"kind": "resistor", "ra_kohm": float, "b_plus_v": float}
    #   {"kind": "current", "current_ma": float}
    load_line: dict | None = None
    base_template: str | None = None  # template file a .pcg is based on (stored in .pcg)
    title_name: str = ""  # name of the file loaded last (shown in the window title)
    modified: bool = False  # True if the file has unsaved changes
    # Where each kind of file was last opened from / saved to (FileKind.key -> path); used as
    # the default name in the save dialogs
    file_paths: dict = field(default_factory=dict)

    def to_dict(self, kind: FileKind) -> JsonDict:
        """The contents of a saved file of this kind. The image itself is not stored, only its
        path and a checksum of the file."""
        data: JsonDict = {
                "format": kind.format,
                "version": VERSION,
                "image_path": self.image_path,
                "image_sha256": self.image_sha256,
                "axes": asdict(self.axes) if self.axes else None,
                "axes_visible": self.axes_visible}
        for limit in ELECTRICAL_LIMITS:
            data[limit.file_value_key] = limit.value(self)
            data[limit.file_visible_key] = limit.visible(self)
        if kind.has_load_line:
            data["template_path"] = self.base_template  # the template this graph is based on
            data["load_line"] = dict(self.load_line) if self.load_line else None
        return data

    def load_line_data_ends(self) -> tuple[Point, Point]:
        """Endpoints (volts, mA) of the load line, before it is clipped to the plot: a resistor
        line runs from (0 V, B+/Ra mA) to (B+ V, 0 mA); a constant current line goes across the
        whole plot."""
        ll = self.load_line
        assert ll is not None and self.axes is not None
        if ll["kind"] == "resistor":
            ra, b = ll["ra_kohm"], ll["b_plus_v"]
            return (0.0, b / ra), (b, 0.0)

        x_lo, _, x_hi, _ = self.axes.data_range()
        return (x_lo, ll["current_ma"]), (x_hi, ll["current_ma"])

    @classmethod
    def from_dict(cls, data: JsonDict, kind: FileKind, path: str) -> Document:
        """Build a Document from the contents of the file at `path`. The data must already have
        passed validate_document(). Raises ValueError if the values can't be used."""
        axes = None
        if data.get("axes"):
            axes = AxisCalibration(**{k: float(v) for k, v in data["axes"].items()})
            axes.validate()
        default = cls()  # values for anything the file leaves out
        limits: JsonDict = {}
        for limit in ELECTRICAL_LIMITS:
            value = data.get(limit.file_value_key, limit.value(default))
            limits[limit.value_attr] = None if value is None else float(value)
            limits[limit.visible_attr] = data.get(limit.file_visible_key, limit.visible(default))
        load_line = default.load_line
        if kind.has_load_line and data.get("load_line"):
            ll = data["load_line"]
            if ll["kind"] == "resistor":
                load_line = {
                        "kind": "resistor",
                        "ra_kohm": float(ll["ra_kohm"]),
                        "b_plus_v": float(ll["b_plus_v"])}
            else:
                load_line = {"kind": "current", "current_ma": float(ll["current_ma"])}

        if kind.has_load_line:
            base_template = data.get("template_path", default.base_template)
        else:
            base_template = os.path.abspath(path)
        return cls(
                image_path=data["image_path"],
                image_sha256=data["image_sha256"],
                axes=axes,
                axes_visible=data.get("axes_visible", default.axes_visible),
                **limits,
                load_line=load_line,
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
