"""The DC load line and its bias point: the data, and the calculations on it. No Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .aliases import JsonDict, Point
from .axis_calibration import AxisCalibration
from .display import LabelDisplay
from .geometry import axis_value_decimals, clip_segment, fmt_fixed

# How far a bias point may be from its load line and still count as on it, as a fraction of the
# larger of the currents involved (or of 1 mA, if both are smaller)
ON_LINE_TOLERANCE = 1e-6
# A load line shorter than this (image pixels) inside the plot rectangle is as good as not there
MIN_VISIBLE_PIXELS = 3.0


@dataclass(frozen=True)
class BiasPoint:
    """The operating point on a load line: plate_V volts and plate_mA milliamps."""

    plate_V: float
    plate_mA: float

    def power_watts(self) -> float:
        """The power dissipated at this point (not shown yet; later calculations use it)."""
        return self.plate_V * self.plate_mA / 1000.0

    def to_dict(self) -> JsonDict:
        return {"plate_V": self.plate_V, "plate_mA": self.plate_mA}

    @classmethod
    def from_dict(cls, data: JsonDict) -> BiasPoint:
        return cls(plate_V=float(data["plate_V"]), plate_mA=float(data["plate_mA"]))

    def _values(self, axes: AxisCalibration) -> tuple[str, str]:
        """(volts, mA) as text, with the decimals the axes use."""
        return (fmt_fixed(v=self.plate_V, decimals=axis_value_decimals(a=axes.x0, b=axes.x1)),
                fmt_fixed(v=self.plate_mA, decimals=axis_value_decimals(a=axes.y0, b=axes.y1)))

    def text(self, axes: AxisCalibration) -> str:
        """The values like "200.0 V,  46.20 mA"."""
        volts, ma = self._values(axes)
        return f"{volts} V,  {ma} mA"

    def corner_text(self, axes: AxisCalibration) -> str:
        """The values like "Vp = 200.0 V   Ip = 46.20 mA"."""
        volts, ma = self._values(axes)
        return f"Vp = {volts} V   Ip = {ma} mA"


@dataclass(frozen=True)
class GridPoint:
    """Where the load line crosses the plate curve of one grid voltage: the grid voltage, and the point on the
    load line (plate_V volts, plate_mA milliamps)."""

    grid_V: float
    plate_V: float
    plate_mA: float

    def position(self) -> BiasPoint:
        """The place on the graph."""
        return BiasPoint(plate_V=self.plate_V, plate_mA=self.plate_mA)

    def to_dict(self) -> JsonDict:
        return {"grid_V": self.grid_V, "plate_V": self.plate_V, "plate_mA": self.plate_mA}

    @classmethod
    def from_dict(cls, data: JsonDict) -> GridPoint:
        return cls(grid_V=float(data["grid_V"]), plate_V=float(data["plate_V"]), plate_mA=float(data["plate_mA"]))


@dataclass
class LoadLine:
    """A DC load line, with the bias point on it if one has been chosen. Make one with
    `LoadLine.resistor(...)` or `LoadLine.constant_current(...)`; `kind` says which values are used
    ("resistor": ra_kohm and b_plus_v; "current": current_ma)."""

    kind: str
    ra_kohm: float = 0.0
    b_plus_v: float = 0.0
    current_ma: float = 0.0
    bias_point: BiasPoint | None = None
    label: LabelDisplay = LabelDisplay()  # the label with the line's Rp or Ip
    # Where the line crosses the grid voltage curves, by increasing plate voltage (so decreasing grid voltage; see
    # grid_rules.py). They are valid for this line only and go with it.
    grid_points: list[GridPoint] = field(default_factory=list)
    grid_labels_shown: bool = False  # the grid voltages are written next to their ticks

    @classmethod
    def resistor(cls, ra_kohm: float, b_plus_v: float) -> LoadLine:
        """From (0 V, B+/Ra mA) to (B+ V, 0 mA)."""
        return cls(kind="resistor", ra_kohm=ra_kohm, b_plus_v=b_plus_v)

    @classmethod
    def constant_current(cls, current_ma: float) -> LoadLine:
        """Horizontal across the whole plot."""
        return cls(kind="current", current_ma=current_ma)

    def is_constant_current(self) -> bool:
        return self.kind == "current"

    def to_dict(self) -> JsonDict:
        data: JsonDict = {"kind": self.kind, "label": self.label.to_dict()}
        if self.is_constant_current():
            data["current_ma"] = self.current_ma
        else:
            data["ra_kohm"] = self.ra_kohm
            data["b_plus_v"] = self.b_plus_v

        if self.bias_point is not None:
            data["bias_point"] = self.bias_point.to_dict()
        if self.grid_points:
            data["grid_points"] = [point.to_dict() for point in self.grid_points]
            data["grid_labels_shown"] = self.grid_labels_shown
        return data

    @classmethod
    def from_dict(cls, data: JsonDict) -> LoadLine:
        """From the saved form; the data must already have passed validate_document()."""
        if data["kind"] == "current":
            line = cls.constant_current(current_ma=float(data["current_ma"]))
        else:
            line = cls.resistor(ra_kohm=float(data["ra_kohm"]), b_plus_v=float(data["b_plus_v"]))

        line.label = LabelDisplay.from_dict(data.get("label"))
        if data.get("bias_point") is not None:
            line.bias_point = BiasPoint.from_dict(data["bias_point"])
        line.grid_points = [GridPoint.from_dict(point) for point in data.get("grid_points") or []]
        line.grid_labels_shown = bool(data.get("grid_labels_shown", False))
        return line

    def data_ends(self, axes: AxisCalibration) -> tuple[Point, Point]:
        """Endpoints (volts, mA) of the line, before it is clipped to the plot: a resistor line runs
        from (0 V, B+/Ra mA) to (B+ V, 0 mA); a constant current line goes across the whole plot."""
        if not self.is_constant_current():
            return (0.0, self.b_plus_v / self.ra_kohm), (self.b_plus_v, 0.0)

        x_lo, _, x_hi, _ = axes.data_range()
        return (x_lo, self.current_ma), (x_hi, self.current_ma)

    def visible_part(self, axes: AxisCalibration) -> tuple[Point, Point] | None:
        """The part of the line inside the plot rectangle as two (volts, mA) points, or None if none
        of it is inside."""
        (v1, i1), (v2, i2) = self.data_ends(axes)
        x_lo, y_lo, x_hi, y_hi = axes.data_range()
        seg = clip_segment(
                x1=v1,
                y1=i1,
                x2=v2,
                y2=i2,
                left=x_lo,
                top=y_lo,
                right=x_hi,
                bottom=y_hi)
        if seg is None:
            return None

        return (seg[0], seg[1]), (seg[2], seg[3])

    def is_visible(self, axes: AxisCalibration) -> bool:
        """True if a useful part of the line is inside the plot rectangle: at least MIN_VISIBLE_PIXELS long, and
        not just along an edge or touching a corner (the middle of that part is strictly inside)."""
        part = self.visible_part(axes)
        if part is None:
            return False

        (v1, i1), (v2, i2) = part
        x1, y1 = axes.to_image(volts=v1, ma=i1)
        x2, y2 = axes.to_image(volts=v2, ma=i2)
        if math.hypot(x2 - x1, y2 - y1) < MIN_VISIBLE_PIXELS:
            return False

        x_lo, y_lo, x_hi, y_hi = axes.data_range()
        return x_lo < (v1 + v2) / 2 < x_hi and y_lo < (i1 + i2) / 2 < y_hi

    def point_at_fraction(self, axes: AxisCalibration, fraction: float) -> BiasPoint | None:
        """The point `fraction` (0..1) of the way along the visible part of the line, from the
        first of its two ends; None if no part of the line is visible."""
        part = self.visible_part(axes)
        if part is None:
            return None

        (v1, i1), (v2, i2) = part
        return BiasPoint(plate_V=v1 + fraction * (v2 - v1), plate_mA=i1 + fraction * (i2 - i1))

    def visible_ma_range(self, axes: AxisCalibration) -> tuple[float, float] | None:
        """(lowest, highest) mA of the visible part of the line, or None if none is visible."""
        part = self.visible_part(axes)
        if part is None:
            return None

        low, high = sorted((part[0][1], part[1][1]))
        return low, high

    def point_at_ma(self, plate_mA: float) -> BiasPoint:
        """The point of a resistor line with this current. (A constant current line has the same
        current everywhere.)"""
        assert not self.is_constant_current()
        return BiasPoint(plate_V=self.b_plus_v - plate_mA * self.ra_kohm, plate_mA=plate_mA)

    def contains(self, point: BiasPoint) -> bool:
        """True if the point is on the (unclipped) line, within ON_LINE_TOLERANCE."""
        if self.is_constant_current():
            expected = self.current_ma
        else:
            expected = (self.b_plus_v - point.plate_V) / self.ra_kohm

        scale = max(1.0, abs(expected), abs(point.plate_mA))
        return abs(point.plate_mA - expected) <= ON_LINE_TOLERANCE * scale
