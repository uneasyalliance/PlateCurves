#
#  load_line_model.py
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

"""The DC load line and its operating point: the data, and the calculations on it. No Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .. import strings as STR
from .ac_load import AcLoad, AcSwing, rac_kohm, swing
from .aliases import DataPoint, JsonDict, Segment
from .axis_calibration import AxisCalibration
from .display import LabelSettings
from .grid_tangent import GridTangent
from .geometry import clip_segment
from .grid_rules import calculable, grid_ordered
from .operating_params import bias_plate_V

# A load line shorter than this (image pixels) inside the plot rectangle is as good as not there
MIN_VISIBLE_PIXELS = 3.0
# How far outside a resistor line's span (0 V .. B+) a plate voltage may be and still count as inside it, in volts
SPAN_TOLERANCE = 1e-9


# What of a load line is drawn (the fields are named as the keys in the saved files); written only when false
VISIBLE_FIELDS = (
        "line_visible",
        "operating_point_visible",
        "grid_tangents_visible",
        "interpolated_tangent_visible",
        "grid_labels_visible")


def _clipped_to_plot(segment: Segment[DataPoint], axes: AxisCalibration) -> Segment[DataPoint] | None:
    """RI#8: the part of `segment` ((volts, mA) points) inside the plot rectangle, or None if none of it is."""
    return clip_segment(segment=segment, area=axes.data_rect())


@dataclass
class LoadLine:
    """A DC load line, with the operating point on it if one has been chosen. Make one with
    `LoadLine.resistor(...)` or `LoadLine.constant_current(...)`; `load_kind` says which values are used
    ("resistor": ra_kohm, b_plus_V and optionally rk_kohm; "current": current_mA).

    Also may contain an AC load line (an operating point must be present on the DC load line first).

    A resistor line with a cathode resistor (rk_kohm above zero) runs from (0 V, B+/(Ra + Rk)) to (B+ V, 0 mA) in
    plate-to-cathode volts. Its operating point is not chosen but calculated where the grid voltage is -Ib * Rk (see
    `operating_V`); a line without one has a chosen operating point, as before.

    Places on the line are given by their plate voltage alone: the current follows from the line (`current_at`), so
    nothing stored can disagree with the line. This holds for the operating point (`operating_point_plate_V`) and
    for the grid tangents."""

    load_kind: str
    ra_kohm: float = 0.0
    b_plus_V: float = 0.0
    current_mA: float = 0.0
    rk_kohm: float = 0.0  # the cathode resistor of a resistor line (0: none)
    operating_point_plate_V: float | None = None
    label_visible: bool = True  # the label with the line's Ra (and Rk) or Ip
    label_settings: LabelSettings = field(default_factory=LabelSettings)  # of that label
    # Where the line crosses the grid voltage curves, with their tangents, always by increasing plate voltage (marking
    # inserts in place, a file is checked, and editing a grid voltage keeps the plate voltage), so the grid voltages
    # should decrease; see grid_rules.py and `grid_tangents_ordered`. They are valid for this line only and go with it.
    grid_tangents: list[GridTangent] = field(default_factory=list)
    grid_labels_visible: bool = True  # the grid voltages are written next to their tangents
    # What of it is drawn (the visibility dialog). A label is drawn only with the item it belongs to: the line's label
    # with the line, a tangent's grid voltage with that tangent (the interpolated one's with it).
    line_visible: bool = True  # the line itself
    operating_point_visible: bool = True  # the operating point's dot, and the band where it will be
    grid_tangents_visible: bool = True  # the grid voltage tangents
    interpolated_tangent_visible: bool = True  # the tangent interpolated through the operating point
    # The AC load (None: no AC load line). It goes through the operating point, so it is removed with it.
    ac_load: AcLoad | None = None

    @classmethod
    def resistor(cls, ra_kohm: float, b_plus_V: float, rk_kohm: float = 0.0) -> LoadLine:
        """From (0 V, B+/(Ra + Rk) mA) to (B+ V, 0 mA)."""
        return cls(load_kind="resistor",
                   ra_kohm=ra_kohm,
                   b_plus_V=b_plus_V,
                   rk_kohm=rk_kohm)

    @classmethod
    def constant_current(cls, current_mA: float) -> LoadLine:
        """Horizontal across the whole plot."""
        return cls(load_kind="current", current_mA=current_mA)

    def is_constant_current(self) -> bool:
        return self.load_kind == "current"

    def has_cathode_resistor(self) -> bool:
        """True for a resistor line with a cathode resistor: its operating point is calculated, not chosen."""
        return self.rk_kohm > 0

    def _dc_kohm(self) -> float:
        """The resistance the plate current flows through between B+ and the plate-to-cathode voltage: Ra + Rk."""
        return self.ra_kohm + self.rk_kohm

    def operating_locked(self) -> bool:
        """True while an AC load line goes through the operating point: the point can't be moved, replaced or
        removed then (remove the AC load line first)."""
        return self.ac_load is not None

    def dc_tangents_locked(self) -> bool:
        """True while the DC line's grid tangents can't be changed: with a cathode resistor they give the operating
        point, which an AC load line locks. (Without one the point is the user's own, and they stay free.)"""
        return self.has_cathode_resistor() and self.operating_locked()

    def operating_V(self) -> float | None:
        """The plate voltage of the operating point (None if there is none): for a line with a cathode resistor, the
        one where -Ec = Rk * Ib between the grid tangents (None until they allow it); otherwise the one the user
        chose."""
        if self.has_cathode_resistor():
            return bias_plate_V(self)

        return self.operating_point_plate_V

    def grid_tangents_ordered(self) -> bool:
        """True if the grid voltages of the tangents decrease as their plate voltages increase (editing a grid voltage
        can break it, after a warning, and a file may have it broken)."""
        return grid_ordered(self.grid_tangents)

    def calculable_tangents(self) -> list[GridTangent]:
        """The tangents to calculate from: all of them if their grid voltages are in order, else none."""
        return calculable(self.grid_tangents)

    def to_dict(self) -> JsonDict:
        """The saved form. A resistor line has its cathode resistor (null if none), a constant current line its
        current; the chosen operating point is null when there is none and absent with a cathode resistor (the point is
        calculated); grid_tangents only when there are any; what is hidden is written as false."""
        label = self.label_settings.to_dict()
        if not self.label_visible:  # (written only when hidden)
            label["visible"] = False

        data: JsonDict = {"kind": self.load_kind, "label": label}
        if self.is_constant_current():
            data["current_mA"] = self.current_mA
        else:
            data["ra_kohm"] = self.ra_kohm
            data["b_plus_V"] = self.b_plus_V
            data["rk_kohm"] = self.rk_kohm if self.has_cathode_resistor() else None

        if not self.has_cathode_resistor():  # (with one the point is calculated: nothing to save)
            data["operating_point_plate_V"] = self.operating_point_plate_V
        if self.grid_tangents:
            data["grid_tangents"] = [tangent.to_dict() for tangent in self.grid_tangents]
        data["ac_load_line"] = None if self.ac_load is None else self.ac_load.to_dict()
        for name in VISIBLE_FIELDS:
            if not getattr(self, name):
                data[name] = False

        return data

    @classmethod
    def from_dict(cls, data: JsonDict) -> LoadLine:
        """From the saved form; the data must already have passed validate_document()."""
        if data["kind"] == "current":
            line = cls.constant_current(current_mA=float(data["current_mA"]))
        else:
            line = cls.resistor(
                    ra_kohm=float(data["ra_kohm"]),
                    b_plus_V=float(data["b_plus_V"]),
                    rk_kohm=float(data.get("rk_kohm") or 0.0))

        label = data.get("label") or {}  # (it may be left out)
        line.label_settings = LabelSettings.from_dict(label)
        # RI#23: `visible` is taken as it is, without bool(...) (validation has checked it is true or false)
        line.label_visible = label.get("visible", True)
        if data.get("operating_point_plate_V") is not None and not line.has_cathode_resistor():
            line.operating_point_plate_V = float(data["operating_point_plate_V"])

        line.grid_tangents = [GridTangent.from_dict(tangent) for tangent in data.get("grid_tangents") or []]
        for name in VISIBLE_FIELDS:
            setattr(line, name, bool(data.get(name, True)))

        ac = data.get("ac_load_line")
        line.ac_load = None if ac is None else AcLoad.from_dict(ac)
        return line

    # ---- the AC load line (through the operating point, see ac_load.py)
    def ac_rac_kohm(self) -> float | None:
        """The AC resistance of the plate circuit (None if there is no AC load)."""
        if self.ac_load is None:
            return None

        return rac_kohm(
                ra_kohm=None if self.is_constant_current() else self.ra_kohm,
                rk_kohm=self.rk_kohm,
                ac=self.ac_load)

    def ac_current_at(self, plate_V: float) -> float | None:
        """The plate current (mA) of the AC load line at this plate voltage (None without an AC load or operating
        point)."""
        rac = self.ac_rac_kohm()
        oper_plate_V = self.operating_V()
        if rac is None or oper_plate_V is None:
            return None

        return self.current_at(oper_plate_V) - (plate_V - oper_plate_V) / rac

    def _ac_data_ends(self, axes: AxisCalibration, plate_V: float | None = None) -> Segment[DataPoint] | None:
        """Endpoints (volts, mA) of the AC load line across the whole plot, before it is clipped (None unless there is
        an AC load and an operating point; `plate_V` is a plate voltage to use instead of the operating point's)."""
        rac = self.ac_rac_kohm()
        plate_V = self.operating_V() if plate_V is None else plate_V
        if rac is None or plate_V is None:
            return None

        plot = axes.data_rect()
        ma = self.current_at(plate_V)
        return Segment(
                start=DataPoint(x=plot.left, y=ma - (plot.left - plate_V) / rac),
                end=DataPoint(x=plot.right, y=ma - (plot.right - plate_V) / rac))

    def ac_visible_part(self, axes: AxisCalibration, plate_V: float | None = None) -> Segment[DataPoint] | None:
        """The part of the AC load line inside the plot rectangle as two (volts, mA) points (None if none of it)."""
        ends = self._ac_data_ends(axes=axes, plate_V=plate_V)
        if ends is None:
            return None

        return _clipped_to_plot(segment=ends, axes=axes)  # RI#8

    def ac_swing(self, plate_V: float | None = None) -> AcSwing | None:
        """The swing numbers of the AC load line at the operating point (None if there is no AC load or point)."""
        rac = self.ac_rac_kohm()
        plate_V = self.operating_V() if plate_V is None else plate_V
        if rac is None or plate_V is None:
            return None

        assert self.ac_load is not None
        return swing(
                plate_V=plate_V,
                plate_mA=self.current_at(plate_V),
                rac=rac,
                rk_kohm=0.0 if self.ac_load.rk_bypassed else self.rk_kohm)

    def data_ends(self, axes: AxisCalibration) -> Segment[DataPoint]:
        """Endpoints (volts, mA) of the line, before it is clipped to the plot: a resistor line runs
        from (0 V, B+/(Ra + Rk) mA) to (B+ V, 0 mA); a constant current line goes across the whole plot."""
        if not self.is_constant_current():
            return Segment(
                    start=DataPoint(x=0.0, y=self.b_plus_V / self._dc_kohm()),
                    end=DataPoint(x=self.b_plus_V, y=0.0))

        plot = axes.data_rect()
        return Segment(start=DataPoint(x=plot.left, y=self.current_mA), end=DataPoint(x=plot.right, y=self.current_mA))

    def visible_part(self, axes: AxisCalibration) -> Segment[DataPoint] | None:
        """The part of the line inside the plot rectangle as two (volts, mA) points, or None if none
        of it is inside."""
        return _clipped_to_plot(segment=self.data_ends(axes), axes=axes)  # RI#8

    def is_visible(self, axes: AxisCalibration) -> bool:
        """True if a useful part of the line is inside the plot rectangle: at least MIN_VISIBLE_PIXELS long, and
        not just along an edge or touching a corner (the middle of that part is strictly inside)."""
        part = self.visible_part(axes)
        if part is None:
            return False

        (v1, i1), (v2, i2) = part
        x1, y1 = axes.to_image(part.start)
        x2, y2 = axes.to_image(part.end)
        if math.hypot(x2 - x1, y2 - y1) < MIN_VISIBLE_PIXELS:
            return False

        plot = axes.data_rect()
        return plot.left < (v1 + v2) / 2 < plot.right and plot.top < (i1 + i2) / 2 < plot.bottom

    def volts_at_fraction(self, axes: AxisCalibration, fraction: float) -> float | None:
        """The plate voltage `fraction` (0..1) of the way along the visible part of the line, from the first of
        its two ends; None if no part of the line is visible."""
        part = self.visible_part(axes)
        if part is None:
            return None

        (v1, _), (v2, _) = part
        return v1 + fraction * (v2 - v1)

    def current_at(self, plate_V: float) -> float:
        """The plate current (mA) of the line at this plate voltage."""
        if self.is_constant_current():
            return self.current_mA

        return (self.b_plus_V - plate_V) / self._dc_kohm()

    def volts_at_ma(self, plate_mA: float) -> float:
        """The plate voltage of a resistor line at this current. (A constant current line has the same current
        everywhere.)"""
        assert not self.is_constant_current()
        return self.b_plus_V - plate_mA * self._dc_kohm()

    def spans(self, plate_V: float) -> bool:
        """True if the line has a place at this plate voltage: a resistor line runs from 0 V to B+, a constant
        current line across any voltage."""
        if not math.isfinite(plate_V):
            return False

        if self.is_constant_current():
            return True

        return -SPAN_TOLERANCE <= plate_V <= self.b_plus_V + SPAN_TOLERANCE

    def text(self, plate_V: float) -> str:
        """The values at this plate voltage like "200 V,  46.2 mA"."""
        return STR.POINT_READING.format(
                volts=STR.volts(plate_V),
                ma=STR.milliamps(self.current_at(plate_V)))

    def readout_rows(self, plate_V: float) -> list[tuple[str, str]]:
        """The operating point's rows of the readout: (name, value) for Eb and Ib."""
        return [(STR.READOUT_Eb, STR.volts(plate_V)),
                (STR.READOUT_Ib, STR.milliamps(self.current_at(plate_V)))]
