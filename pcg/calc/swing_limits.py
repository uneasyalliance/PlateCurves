#
#  swing_limits.py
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

"""How far the stage can swing, from the grid voltage tangents of its dynamic load line. No Qt.

The signal moves the plate voltage along the dynamic load line: the AC load line if there is one, otherwise the DC line
(a line with a cathode resistor then counts as having it not bypassed). Each grid voltage tangent says where that line
crosses the curve of one grid voltage; between two tangents the grid voltage is interpolated along the line, like the
operating point's (`operating_params.grid_bias_at`), and nothing is calculated outside the outermost tangents.

Going right along the line (rising plate voltage) the plate current and the grid voltage fall. So the swing is limited
on two sides, and each side has its own limit:
  down (toward a lower plate voltage): grid current, where the grid voltage rises to the onset of grid current
        (`GRID_CURRENT`; a datasheet value, see Document.grid_current_V). If the tangents don't reach it, they end
        first (`TANGENTS`: the true limit is further, and a tangent at the onset would show it).
  up (toward a higher plate voltage): cutoff, where the line's current reaches zero (`CUTOFF`) if the last tangent is
        (nearly) there, else the last tangent (`TANGENTS`).
The swing is the signal at the output, which the next stage sees from the circuit ground: the plate voltage measured
from ground (`output_at`), which is the plate-to-cathode voltage the graph is drawn in plus, for a cathode resistor that
is not bypassed, the voltage across it. Without such a resistor the two are the same. The places where the swing ends
(`bounds`) are plate-to-cathode voltages, places on the curves. The largest symmetric swing is the smaller of the two
distances from the operating point. The largest input swing is found the same way in the input voltage, which is the
grid voltage plus, for a cathode resistor that is not bypassed, the voltage across it (its feedback adds to what the
input must supply)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from functools import partial

from ..core.grid_rules import MIN_TANGENTS
from ..core.grid_tangent import GridTangent
from ..core.load_line_model import LoadLine

# The last tangent counts as being at cutoff when its plate current is at most this part of the line's current at 0 V
CUTOFF_REACHED_FRACTION = 0.05


class Limit(Enum):
    """What ends the swing on one side."""
    CUTOFF = auto()
    GRID_CURRENT = auto()
    TANGENTS = auto()


@dataclass(frozen=True)
class DynamicLine:
    """The line the signal moves along, as far as the swing needs it."""

    tangents: tuple[GridTangent, ...]  # by increasing plate voltage (so decreasing grid voltage), at least two
    current_at: Callable[[float], float]  # the line's plate current (mA) at a plate voltage
    end_V: float | None  # the plate voltage where the line's current reaches 0 (None: a constant current line)
    rk_kohm: float  # a cathode resistor that is not bypassed (its voltage is part of the input, and of the output)
    # (else 0)


@dataclass(frozen=True)
class Bounds:
    """Where the swing ends on each side, as plate voltages (they do not depend on the operating point)."""
    down_V: float
    down_limit: Limit
    up_V: float
    up_limit: Limit


@dataclass(frozen=True)
class SwingLimits:
    """The swing available around an operating point."""

    plate_V: float  # the operating point (plate to cathode, like every plate voltage on the graph)
    grid_V: float  # its grid voltage (interpolated between the tangents)
    output_V: float  # the plate voltage from ground at the operating point (the same as plate_V without an Rk)
    up_end_V: float  # the plate voltage from ground where the swing up ends ...
    down_end_V: float  # ... and where the swing down ends
    up_V: float  # how far the output voltage (from ground) can rise (toward cutoff) ...
    down_V: float  # ... and fall (toward grid current)
    up_limit: Limit
    down_limit: Limit
    peak_V: float  # the largest symmetric swing of the output voltage: the smaller of the two
    limited_by: Limit  # which side that is
    input_up_V: float  # the input voltage can fall this far (the plate voltage rises) ...
    input_down_V: float  # ... and rise this far
    input_peak_V: float  # the largest symmetric swing of the input voltage: the smaller of the two


def ac_current(line: LoadLine, plate_V: float) -> float:
    """The plate current of the line's AC load line at a plate voltage."""
    current = line.ac_current_at(plate_V)
    assert current is not None
    return current


def signal_rk_kohm(line: LoadLine) -> float:
    """The cathode resistor the signal passes through: 0 with none, or with an AC load that has it bypassed, else the
    line's Rk (a line with no AC load counts as having it not bypassed)."""
    if line.ac_load is not None and line.ac_load.rk_bypassed:
        return 0.0

    return line.rk_kohm


def dynamic_line(line: LoadLine | None) -> DynamicLine | None:
    """The line the signal moves along (None unless it has at least two grid voltage tangents in order, and, for the
    AC line, an operating point to go through)."""
    if line is None:
        return None

    if line.ac_load is not None:
        plate_V = line.operating_V()
        rac = line.ac_rac_kohm()
        if plate_V is None or rac is None:
            return None

        tangents = line.ac_load.calculable_tangents()
        end_V: float | None = plate_V + line.current_at(plate_V) * rac
        current_at: Callable[[float], float] = partial(ac_current, line)
    else:
        tangents = line.calculable_tangents()
        end_V = None if line.is_constant_current() else line.b_plus_V
        current_at = line.current_at
    if len(tangents) < MIN_TANGENTS:
        return None

    return DynamicLine(
            tangents=tuple(tangents),
            current_at=current_at,
            end_V=end_V,
            rk_kohm=signal_rk_kohm(line))


def grid_at(dynamic: DynamicLine, plate_V: float) -> float:
    """The grid voltage at a plate voltage, interpolated between the tangents (that of the nearest tangent outside
    them)."""
    tangents = dynamic.tangents
    if plate_V <= tangents[0].plate_V:
        return tangents[0].grid_V

    for first, second in zip(tangents, tangents[1:]):
        if plate_V <= second.plate_V:
            fraction = (plate_V - first.plate_V) / (second.plate_V - first.plate_V)
            return first.grid_V + fraction * (second.grid_V - first.grid_V)

    return tangents[-1].grid_V


def _plate_V_at_grid(dynamic: DynamicLine, grid_V: float) -> float:
    """The plate voltage where the grid voltage along the line is this (it must be between the tangents' ends)."""
    for first, second in zip(dynamic.tangents, dynamic.tangents[1:]):
        if first.grid_V >= grid_V >= second.grid_V:
            # RI#5: the grid voltage strictly falls from one tangent to the next (grid_rules), so no division by zero
            assert first.grid_V > second.grid_V
            fraction = (first.grid_V - grid_V) / (first.grid_V - second.grid_V)
            return first.plate_V + fraction * (second.plate_V - first.plate_V)

    raise ValueError(grid_V)  # (callers check that it is between the ends)


def bounds(dynamic: DynamicLine, onset_V: float) -> Bounds:
    """Where the swing ends on each side; `onset_V` is the grid voltage where grid current starts."""
    first, last = dynamic.tangents[0], dynamic.tangents[-1]
    if first.grid_V < onset_V:  # (even the first tangent is past the onset: the tangents end before it)
        down_V, down_limit = first.plate_V, Limit.TANGENTS
    elif last.grid_V > onset_V:  # (every tangent is in the grid current region: there is no place for a swing)
        down_V, down_limit = last.plate_V, Limit.GRID_CURRENT
    else:
        down_V, down_limit = _plate_V_at_grid(dynamic, onset_V), Limit.GRID_CURRENT
    end_V = dynamic.end_V
    if end_V is not None and dynamic.current_at(last.plate_V) <= CUTOFF_REACHED_FRACTION * dynamic.current_at(0.0):
        up_V, up_limit = max(end_V, last.plate_V), Limit.CUTOFF
    else:
        up_V, up_limit = last.plate_V, Limit.TANGENTS
    return Bounds(down_V=down_V, down_limit=down_limit, up_V=up_V, up_limit=up_limit)


def input_at(dynamic: DynamicLine, plate_V: float) -> float:
    """The input voltage at a plate voltage: the grid voltage plus the voltage across an unbypassed cathode resistor."""
    return grid_at(dynamic, plate_V) + dynamic.rk_kohm * dynamic.current_at(plate_V)


def output_at(dynamic: DynamicLine, plate_V: float) -> float:
    """The output voltage at a plate voltage: the plate voltage from ground, which is the plate-to-cathode voltage plus
    the voltage across an unbypassed cathode resistor. Along the (straight) line it is a straight function of the plate
    voltage, so a swing in it is a fixed part of the swing in the plate voltage."""
    return plate_V + dynamic.rk_kohm * dynamic.current_at(plate_V)


def swing_limits(dynamic: DynamicLine, plate_V: float, onset_V: float) -> SwingLimits | None:
    """The swing around the operating point at this plate voltage; None unless it is between the outermost tangents
    (nothing is calculated outside them)."""
    first, last = dynamic.tangents[0], dynamic.tangents[-1]
    if not first.plate_V <= plate_V <= last.plate_V:
        return None

    ends = bounds(dynamic, onset_V)
    output = output_at(dynamic, plate_V)
    up_end = output_at(dynamic, ends.up_V)
    down_end = output_at(dynamic, ends.down_V)
    up_V = max(0.0, up_end - output)
    down_V = max(0.0, output - down_end)
    limited_by = ends.up_limit if up_V < down_V else ends.down_limit
    here = input_at(dynamic, plate_V)
    input_up = max(0.0, here - input_at(dynamic, ends.up_V))
    input_down = max(0.0, input_at(dynamic, ends.down_V) - here)
    return SwingLimits(
            plate_V=plate_V,
            grid_V=grid_at(dynamic, plate_V),
            output_V=output,
            up_end_V=up_end,
            down_end_V=down_end,
            up_V=up_V,
            down_V=down_V,
            up_limit=ends.up_limit,
            down_limit=ends.down_limit,
            peak_V=min(up_V, down_V),
            limited_by=limited_by,
            input_up_V=input_up,
            input_down_V=input_down,
            input_peak_V=min(input_up, input_down))


def maximum_swing_plate_V(dynamic: DynamicLine, onset_V: float) -> float | None:
    """The plate voltage where the largest symmetric swing is possible: halfway between the two ends of the swing (kept
    inside the tangents). None where no swing is possible there (the ends meet)."""
    ends = bounds(dynamic, onset_V)
    if not ends.up_V > ends.down_V:
        return None

    first, last = dynamic.tangents[0], dynamic.tangents[-1]
    return min(max((ends.up_V + ends.down_V) / 2.0, first.plate_V), last.plate_V)
