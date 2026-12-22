#
#  ac_load.py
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

"""The AC load line: the load the stage drives through its coupling capacitor, and the numbers that follow from it.
No Qt.

For a capacitor-coupled stage the plate sees, for signals, the plate load resistor Ra in parallel with the load RL
(the next stage's grid leak, say), plus the cathode resistor Rk if it is not bypassed by a capacitor:
  Rac = Ra || RL (+ Rk)
A stage with nothing following ("no load": `rl_kohm` None) has Rac = Ra (+ Rk). The AC load line passes through the
operating point with the slope -1 / Rac. With a constant current load line there is no Ra and the plate load is RL
alone. Where the line is and its swing follow from the operating point (and are not stored): `swing()`. The
geometry on the graph is `LoadLine.ac_visible_part()`."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import NamedTuple

from .aliases import JsonDict
from .display import LabelAdjustment, LabeledElementVisibility, labeled_element_to_dict
from .grid_rules import calculable, grid_ordered
from .grid_tangent import GridTangent


@dataclass
class AcLoad:
    """The AC load of a load line (it exists only with an operating point), how its line and label are shown, and
    the grid voltage tangents marked on the AC line (like the DC line's, see grid_rules.py; they are valid for this
    line only and go with it)."""

    rl_kohm: float | None  # the load in parallel with Ra, through the coupling capacitor (None: no load)
    rk_bypassed: bool = True  # the cathode resistor (if there is one) is bypassed by a capacitor
    visibility: LabeledElementVisibility = LabeledElementVisibility.SHOWN
    label_adjustment: LabelAdjustment = field(default_factory=LabelAdjustment)
    grid_tangents: list[GridTangent] = field(default_factory=list)  # always by increasing plate voltage
    grid_tangents_visible: bool = True
    grid_labels_visible: bool = True  # the grid voltages are written next to the tangents

    def grid_tangents_ordered(self) -> bool:
        """True if the grid voltages of the tangents decrease as their plate voltages increase."""
        return grid_ordered(self.grid_tangents)

    def calculable_tangents(self) -> list[GridTangent]:
        """The tangents to calculate from: all of them if their grid voltages are in order, else none."""
        return calculable(self.grid_tangents)

    def to_dict(self) -> JsonDict:
        data: JsonDict = {}
        if self.rl_kohm is not None:  # (no load: the key is not there)
            data["rl_kohm"] = self.rl_kohm
        if not self.rk_bypassed:  # (written only when not the default)
            data["rk_bypassed"] = False

        data.update(labeled_element_to_dict(visibility=self.visibility, label_adjustment=self.label_adjustment))
        if self.grid_tangents:
            data["grid_tangents"] = [tangent.to_dict() for tangent in self.grid_tangents]
        if not self.grid_tangents_visible:
            data["grid_tangents_visible"] = False
        if not self.grid_labels_visible:
            data["grid_labels_visible"] = False
        return data

    @classmethod
    def from_dict(cls, data: JsonDict) -> AcLoad:
        """From the saved form (the data must already have passed validate_document())."""
        return cls(
                rl_kohm=None if data.get("rl_kohm") is None else float(data["rl_kohm"]),
                rk_bypassed=bool(data.get("rk_bypassed", True)),
                visibility=LabeledElementVisibility.from_dict(data),
                label_adjustment=LabelAdjustment.from_dict(data.get("label")),
                grid_tangents=[GridTangent.from_dict(tangent) for tangent in data.get("grid_tangents") or []],
                grid_tangents_visible=bool(data.get("grid_tangents_visible", True)),
                grid_labels_visible=bool(data.get("grid_labels_visible", True)))


class AcSwing(NamedTuple):
    """What the AC load line says about the swing, from the operating point and Rac alone: where it ends on the axes,
    and how far the plate can swing each way before the current is cut off or the plate voltage reaches 0 V. The knee
    of the curves and grid current are not known here, so these are upper bounds. The swing is that of the output, the
    plate voltage from ground: with a cathode resistor that is not bypassed the plate-to-cathode swing is larger, as
    the resistor takes its part of it."""
    rac_kohm: float
    slope_mA_per_V: float  # -1 / Rac
    cutoff_V: float  # the plate voltage where the line reaches 0 mA: Eb + Ib * Rac
    current_at_zero_V_mA: float  # the plate current where it reaches 0 V: Ib + Eb / Rac
    rk_kohm: float  # the cathode resistor that is not bypassed (0 if none)
    peak_eb_V: float  # the largest symmetric swing of the plate-to-cathode voltage before cutoff or 0 V: the smaller of
    # Eb and Ib * Rac
    peak_V: float  # the output swing (from ground) that goes with it: the same without an Rk, else less
    peak_mA: float  # the plate current swing that goes with it
    power_mW: float  # the signal power into Rac (the plate load and Rk) at that swing: peak_eb^2 / (2 Rac)


def parallel(a: float, b: float) -> float:
    """Two resistances in parallel. RI#5: used only for Ra and RL, which are validated above zero, so the sum is never
    zero."""
    assert a > 0 and b > 0  # RI#5
    return a * b / (a + b)


def plate_load_kohm(ra_kohm: float | None, rl_kohm: float | None) -> float:
    """Ra in parallel with RL (`ra_kohm` None: a constant current load line, which only has RL; `rl_kohm` None: no
    load, only Ra). A constant current line with no load has no plate load: that can't be (the dialog and the files
    don't allow it)."""
    if rl_kohm is None:
        assert ra_kohm is not None
        return ra_kohm

    if ra_kohm is None:
        return rl_kohm

    return parallel(ra_kohm, rl_kohm)


def rac_kohm(ra_kohm: float | None, rk_kohm: float, ac: AcLoad) -> float:
    """The AC resistance of the plate circuit: Ra || RL, plus Rk if it has one that is not bypassed."""
    return plate_load_kohm(ra_kohm=ra_kohm, rl_kohm=ac.rl_kohm) + (0.0 if ac.rk_bypassed else rk_kohm)


def swing(plate_V: float, plate_mA: float, rac: float, rk_kohm: float = 0.0) -> AcSwing | None:
    """The swing numbers for the operating point (Eb, Ib) and Rac, of which `rk_kohm` is a cathode resistor that is not
    bypassed (0 if none); None unless the first three are above zero."""
    if not (math.isfinite(plate_V) and math.isfinite(plate_mA) and math.isfinite(rac)):
        return None

    if plate_V <= 0 or plate_mA <= 0 or rac <= 0:
        return None

    # RI#31: `rac` is Ra || RL plus the unbypassed Rk (`rac_kohm`), and Ra || RL is above zero, so Rk is less than it:
    # the output swing below can't come out negative
    assert 0.0 <= rk_kohm < rac

    peak = min(plate_V, plate_mA * rac)
    peak_mA = peak / rac
    return AcSwing(
            rac_kohm=rac,
            slope_mA_per_V=-1.0 / rac,
            cutoff_V=plate_V + plate_mA * rac,
            current_at_zero_V_mA=plate_mA + plate_V / rac,
            rk_kohm=rk_kohm,
            peak_eb_V=peak,
            peak_V=peak_mA * (rac - rk_kohm),
            peak_mA=peak_mA,
            power_mW=peak * peak / (2.0 * rac))
