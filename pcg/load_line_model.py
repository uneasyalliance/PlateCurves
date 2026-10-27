"""The DC load line and its operating point: the data, and the calculations on it. No Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import STR
from .aliases import JsonDict, Point
from .axis_calibration import AxisCalibration
from .display import LabelDisplay
from .geometry import axis_value_decimals, clip_segment, fmt_fixed

# A load line shorter than this (image pixels) inside the plot rectangle is as good as not there
MIN_VISIBLE_PIXELS = 3.0
# How far outside a resistor line's span (0 V .. B+) a plate voltage may be and still count as inside it, in volts
SPAN_TOLERANCE = 1e-9


@dataclass(frozen=True)
class GridTangent:
    """Where the load line crosses the plate curve of one grid voltage, and the curve's tangent there: the grid
    voltage `grid_V`, the plate voltage `plate_V` of the crossing (its place on the load line; the current follows
    from the line), and the tangent's slope `slope_mA_per_V` in data units (milliamps per volt)."""

    grid_V: float
    plate_V: float
    slope_mA_per_V: float

    def to_dict(self) -> JsonDict:
        return {
                "grid_V": self.grid_V,
                "plate_V": self.plate_V,
                "slope_mA_per_V": self.slope_mA_per_V}

    @classmethod
    def from_dict(cls, data: JsonDict) -> GridTangent:
        return cls(
                grid_V=float(data["grid_V"]),
                plate_V=float(data["plate_V"]),
                slope_mA_per_V=float(data["slope_mA_per_V"]))


@dataclass
class LoadLine:
    """A DC load line, with the operating point on it if one has been chosen. Make one with
    `LoadLine.resistor(...)` or `LoadLine.constant_current(...)`; `kind` says which values are used
    ("resistor": ra_kohm and b_plus_v; "current": current_ma).

    Places on the line are given by their plate voltage alone: the current follows from the line (`current_at`), so
    nothing stored can disagree with the line. This holds for the operating point (`operating_point_plate_V`) and
    for the grid tangents."""

    kind: str
    ra_kohm: float = 0.0
    b_plus_v: float = 0.0
    current_ma: float = 0.0
    operating_point_plate_V: float | None = None
    label: LabelDisplay = LabelDisplay()  # the label with the line's Rp or Ip
    # Where the line crosses the grid voltage curves, with their tangents, by increasing plate voltage (so decreasing
    # grid voltage; see grid_rules.py). They are valid for this line only and go with it.
    grid_tangents: list[GridTangent] = field(default_factory=list)
    grid_labels_shown: bool = True  # the grid voltages are written next to their tangents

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

        if self.operating_point_plate_V is not None:
            data["operating_point_plate_V"] = self.operating_point_plate_V

        if self.grid_tangents:
            data["grid_tangents"] = [tangent.to_dict() for tangent in self.grid_tangents]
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
        if data.get("operating_point_plate_V") is not None:
            line.operating_point_plate_V = float(data["operating_point_plate_V"])

        line.grid_tangents = [GridTangent.from_dict(tangent) for tangent in data.get("grid_tangents") or []]
        line.grid_labels_shown = bool(data.get("grid_labels_shown", True))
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

    def volts_at_fraction(self, axes: AxisCalibration, fraction: float) -> float | None:
        """The plate voltage `fraction` (0..1) of the way along the visible part of the line, from the first of
        its two ends; None if no part of the line is visible."""
        part = self.visible_part(axes)
        if part is None:
            return None

        (v1, _), (v2, _) = part
        return v1 + fraction * (v2 - v1)

    def visible_ma_range(self, axes: AxisCalibration) -> tuple[float, float] | None:
        """(lowest, highest) mA of the visible part of the line, or None if none is visible."""
        part = self.visible_part(axes)
        if part is None:
            return None

        low, high = sorted((part[0][1], part[1][1]))
        return low, high

    def current_at(self, plate_V: float) -> float:
        """The plate current (mA) of the line at this plate voltage."""
        if self.is_constant_current():
            return self.current_ma

        return (self.b_plus_v - plate_V) / self.ra_kohm

    def volts_at_ma(self, plate_mA: float) -> float:
        """The plate voltage of a resistor line at this current. (A constant current line has the same current
        everywhere.)"""
        assert not self.is_constant_current()
        return self.b_plus_v - plate_mA * self.ra_kohm

    def spans(self, plate_V: float) -> bool:
        """True if the line has a place at this plate voltage: a resistor line runs from 0 V to B+, a constant
        current line across any voltage."""
        if not math.isfinite(plate_V):
            return False

        if self.is_constant_current():
            return True

        return -SPAN_TOLERANCE <= plate_V <= self.b_plus_v + SPAN_TOLERANCE

    def values(self, axes: AxisCalibration, plate_V: float) -> tuple[str, str]:
        """The plate voltage and the current at it as text (volts, mA), with the decimals the axes use."""
        return (fmt_fixed(v=plate_V, decimals=axis_value_decimals(a=axes.x0, b=axes.x1)),
                fmt_fixed(v=self.current_at(plate_V), decimals=axis_value_decimals(a=axes.y0, b=axes.y1)))

    def text(self, axes: AxisCalibration, plate_V: float) -> str:
        """The values at this plate voltage like "200.0 V,  46.20 mA"."""
        volts, ma = self.values(axes=axes, plate_V=plate_V)
        return STR.POINT_READING.format(volts=STR.volts(volts), ma=STR.milliamps(ma))

    def readout_rows(self, axes: AxisCalibration, plate_V: float) -> list[tuple[str, str]]:
        """The operating point's rows of the readout: (name, value) for Vp and Ip."""
        volts, ma = self.values(axes=axes, plate_V=plate_V)
        return [(STR.READOUT_Eb, STR.volts(volts)),
                (STR.READOUT_Ib, STR.milliamps(ma))]
