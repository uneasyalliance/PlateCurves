#
#  tube_calc.py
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

"""The small-signal values at the operating point, from the grid voltage tangents. No Qt.

Each tangent says where the load line crosses the plate curve of one grid voltage (`plate_V`, and with the load line
the plate current there) and the slope of that curve (`slope_mA_per_V`, the plate conductance, 1 / rp). The two
tangents on either side of the operating point (the pair that brackets its plate voltage) are all that is used, so the
values are local; the operating point has to lie between two tangents (`grid_rules.operating_between`), there is no
extrapolation. The tangents are the DC load line's when they can be used (in order, the operating point between two of
them); otherwise those of the AC load line, if it has usable ones: the operating point is on both lines, so the same
interpolation along the AC line gives the same values (`SmallSignal.source` says which). Everything below is written for
"the load line": it is the line the tangents are on, and "the plate current of the load line" at a crossing is that
line's.

With the operating point at plate voltage Eb, between tangent 0 (the lower plate voltage, the higher grid voltage) and
tangent 1, and t = (Eb - plate_V0) / (plate_V1 - plate_V0):
  grid bias        Ec = grid_V0 + t (grid_V1 - grid_V0)
  plate resistance rp = 1 / (slope0 + t (slope1 - slope0))                        (kilohms, if the slope is positive)
  transconductance gm = (I0 - I1) / (grid_V0 - grid_V1), where Ik is the plate current of curve k at Eb, found by
                        running its tangent out to Eb: Ik = current_at(plate_Vk) + slopek (Eb - plate_Vk)   (mA/V)
  cathode resistor Rk = -Ec / Ib, for the plate current Ib of the load line at Eb (needs Ec below zero and Ib above)
  amplification    mu = gm rp
  output impedance Zout = rp in parallel with Ra (rp alone for a constant current load line)
  small-signal gain A = -gm Zout (= -mu Ra / (rp + Ra)); no load but the load line's own ("unloaded"); negative: the
                        stage inverts
  For a PENTODE graph (`GraphType.PENTODE`) rp, mu and Zout are not calculated (None: not reliable) and the unloaded
  small-signal gain is the usual approximation A = -gm Ra (None for a constant current load line); the loaded gain
  is -gm R, or -gm R / (1 + gm Rk) with an Rk that is not bypassed, where R = Ra in parallel with RL.
  swing gain       = (plate_V1 - plate_V0) / (grid_V1 - grid_V0), read off the two crossings alone, which should be
                        close to A (a check on the tangents).

The numbers that go into these (the interpolated slope, the two curves' currents at the operating point, ...) are kept
in `SmallSignal` too, so that they can be shown (the readout's explanations) and drawn (the interpolated tangent)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from typing import NamedTuple

from ..core.ac_load_line import parallel, plate_load_kohm
from ..core.graph_type import GraphType
from ..core.grid_rules import operating_between
from ..core.grid_tangent import GridTangent
from ..core.load_line_model import LoadLine
from ..core.line_with_tangents import LoadLineKind
from .swing_limits import ac_current, signal_rk_kohm


class CurveCrossing(NamedTuple):
    """One of the two grid voltage curves the operating point is between, and where the load line crosses it."""
    grid_V: float
    plate_V: float  # where the load line crosses the curve
    current_mA: float  # of the curve at the operating point's plate voltage (its tangent run out)
    line_current_mA: float  # the load line's plate current at the crossing


@dataclass(frozen=True)
class SmallSignal:
    """The values at an operating point; None where they can't be calculated (a slope that is not positive)."""

    plate_V: float  # the operating point
    curves: tuple[CurveCrossing, CurveCrossing]  # the two the point is between: the higher grid voltage first
    fraction: float  # how far the operating point is from the first crossing to the second (0..1)
    slope_mA_per_V: float  # of the plate curve at the operating point: the two tangents' slopes, interpolated
    ra_kohm: float | None  # None for a constant current load line
    grid_bias_V: float
    current_mA: float  # the load line's plate current at the operating point
    cathode_resistance_kohm: float | None  # -Ec / Ib; None unless Ec is below zero and Ib above
    plate_resistance_kohm: float | None
    transconductance_mA_per_V: float | None
    amplification_factor: float | None
    output_impedance_kohm: float | None
    small_signal_gain: float | None
    swing_gain: float | None  # output (from ground) over input between the two crossings (see small_signal)
    graph_type: GraphType = GraphType.TRIODE  # (a pentode has no rp, mu or Zout)
    source: LoadLineKind = LoadLineKind.DC  # the load line whose grid tangents these values come from
    swing_rk_kohm: float = 0.0  # the cathode resistor the signal passes through (see swing_limits.signal_rk_kohm)


class TangentPair(NamedTuple):
    """Two neighboring grid tangents, the first at the lower plate voltage."""
    first: GridTangent
    second: GridTangent


def _bracketing(tangents: list[GridTangent], plate_V: float) -> TangentPair | None:
    """The two neighboring tangents (of the list, by increasing plate voltage) that the plate voltage is between (on
    one counts), or None if there are none."""
    for first, second in zip(tangents, tangents[1:]):
        if first.plate_V <= plate_V <= second.plate_V and first.plate_V < second.plate_V:
            return TangentPair(first=first, second=second)

    return None


class _Source(NamedTuple):
    """The grid tangents the values are calculated from, and the plate current of the line they are on."""
    tangents: list[GridTangent]
    current_at: Callable[[float], float]
    kind: LoadLineKind


def _source(line: LoadLine, plate_V: float) -> _Source | None:
    """The DC line's tangents if the operating point can be calculated from them, else the AC line's (None if from
    neither)."""
    if line.tangents.ordered() and operating_between(line.tangents.marked, plate_V):
        return _Source(tangents=line.tangents.marked, current_at=line.current_at, kind=LoadLineKind.DC)

    ac = line.ac_load_line
    if ac is not None and ac.tangents.ordered() and operating_between(ac.tangents.marked, plate_V):
        return _Source(tangents=ac.tangents.marked, current_at=partial(ac_current, line), kind=LoadLineKind.AC)

    return None


def _crossing(
        tangent: GridTangent,
        current_at: Callable[[float], float],  # the load line's plate current (mA) at a plate voltage
        plate_V: float) -> CurveCrossing:  # the operating point
    """The tangent's curve as the values at the operating point need it."""
    line_current = current_at(tangent.plate_V)
    return CurveCrossing(
            grid_V=tangent.grid_V,
            plate_V=tangent.plate_V,
            current_mA=line_current + tangent.slope_mA_per_V * (plate_V - tangent.plate_V),
            line_current_mA=line_current)


def loaded_gain(values: SmallSignal, line: LoadLine) -> float | None:
    """The small-signal gain with the line's AC load (None without one, or where the values can't be calculated). With
    R = Ra || RL (RL alone for a constant current line) the plate sees R, and a bypassed (or no) cathode resistor
    leaves A = -gm (rp || R). An Rk that is not bypassed degenerates it: A = -mu R / (rp + R + (mu + 1) Rk)."""
    ac = line.ac_load_line
    rp, gm, mu = values.plate_resistance_kohm, values.transconductance_mA_per_V, values.amplification_factor
    if ac is None or gm is None:
        return None

    plate_load = plate_load_kohm(ra_kohm=values.ra_kohm, rl_kohm=ac.rl_kohm)
    if values.graph_type is GraphType.PENTODE:  # (the plate resistance is taken as very large)
        if line.has_cathode_resistor() and not ac.rk_bypassed:
            return -gm * plate_load / (1.0 + gm * line.rk_kohm)

        return -gm * plate_load

    if rp is None or mu is None:
        return None

    if line.has_cathode_resistor() and not ac.rk_bypassed:
        return -mu * plate_load / (rp + plate_load + (mu + 1.0) * line.rk_kohm)

    return -gm * parallel(rp, plate_load)


def small_signal(line: LoadLine, plate_V: float, graph_type: GraphType = GraphType.TRIODE) -> SmallSignal | None:
    """The small-signal values at the operating point at this plate voltage, or None if it is not between two grid
    voltage tangents of the DC line or, failing that, of the AC load line."""
    source = _source(line, plate_V)
    if source is None:
        return None

    pair = _bracketing(source.tangents, plate_V)
    if pair is None:
        return None

    first, second = (_crossing(tangent=tangent, current_at=source.current_at, plate_V=plate_V) for tangent in pair)
    t = (plate_V - first.plate_V) / (second.plate_V - first.plate_V)
    grid_bias = first.grid_V + t * (second.grid_V - first.grid_V)
    slope = pair.first.slope_mA_per_V + t * (pair.second.slope_mA_per_V - pair.first.slope_mA_per_V)
    grid_step = first.grid_V - second.grid_V  # (positive: the grid voltage falls along the load line)
    gm: float | None = None
    from_curves: float | None = None
    rk_signal = signal_rk_kohm(line)
    if grid_step:
        gm = (first.current_mA - second.current_mA) / grid_step
        # The swing gain is the output (the plate voltage from ground: plate-to-cathode plus the voltage across an
        # unbypassed Rk) over the input (the grid voltage plus that same voltage), between the two crossings.
        drop_second = rk_signal * second.line_current_mA
        drop_first = rk_signal * first.line_current_mA
        input_step = (second.grid_V + drop_second) - (first.grid_V + drop_first)
        # RI#5: input_step is never zero: the grid voltage falls from the first crossing to the second (grid_rules),
        # and so does the line current (drop_second <= drop_first), so the step is below zero
        assert input_step < 0
        from_curves = ((second.plate_V + drop_second) - (first.plate_V + drop_first)) / input_step

    pentode = graph_type is GraphType.PENTODE
    rp: float | None = None
    if slope > 0 and not pentode:
        rp = 1.0 / slope

    mu: float | None = None
    if gm is not None and rp is not None:
        mu = gm * rp

    if rp is None:
        zout = None
    elif line.is_constant_current():
        zout = rp
    else:
        zout = parallel(rp, line.ra_kohm)

    current = line.current_at(plate_V)
    gain: float | None = None
    if pentode:
        if gm is not None and not line.is_constant_current():
            gain = -gm * line.ra_kohm
    elif gm is not None and zout is not None:
        gain = -gm * zout

    return SmallSignal(
            plate_V=plate_V,
            curves=(first, second),
            fraction=t,
            slope_mA_per_V=slope,
            ra_kohm=None if line.is_constant_current() else line.ra_kohm,
            grid_bias_V=grid_bias,
            current_mA=current,
            cathode_resistance_kohm=-grid_bias / current if grid_bias < 0 < current else None,
            plate_resistance_kohm=rp,
            transconductance_mA_per_V=gm,
            amplification_factor=mu,
            output_impedance_kohm=zout,
            small_signal_gain=gain,
            swing_gain=from_curves,
            graph_type=graph_type,
            source=source.kind,
            swing_rk_kohm=rk_signal)
