#
#  operating_params.py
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

"""Finding the operating point from one of its parameters: the cathode resistor Rk, the plate current Ib or the grid
voltage Ec. No Qt.

Going right along the load line (rising plate voltage) the grid voltage Ec falls (it is interpolated between the grid
tangents), the plate current Ib falls, and so Rk = -Ec / Ib rises: each parameter has one plate voltage on the line, and
only the part of the line between the outermost grid tangents is covered (no extrapolation). `value_range` gives
the values that can be had, `plate_V_for` the plate voltage of a value.

The grid voltage of an operating point has to be negative (a grid at or above zero volts draws current, which these
calculations don't cover): `_zero_grid_V` is where the line's grid voltage reaches zero when the tangents run up to
it, and the point has to be at least ZERO_GRID_MARGIN_V past it (`_first_allowed_V`): plate voltages below that are
refused everywhere, and the ranges of the parameters start there."""
from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, NamedTuple

from .grid_rules import MIN_TANGENTS

if TYPE_CHECKING:  # (load_line_model imports this module)
    from .load_line_model import LoadLine

EDGE_TOLERANCE = 1e-9  # a position this close (in volts) outside a segment still counts as in it
ZERO_GRID_MARGIN_V = 0.1  # how far past the zero volt grid place an operating point has to be (plate volts)


class Span(NamedTuple):
    """A range of values along the line: the values a parameter can have (`value_range`), or the plate voltages the
    operating point can have (`possible_plate_V_span`)."""
    low: float
    high: float


class Parameter(Enum):
    CATHODE_RESISTOR = "Rk"
    PLATE_CURRENT = "Ib"
    GRID_VOLTAGE = "Ec"


def may_be_defined(line: LoadLine | None) -> bool:
    """True if an operating point may be defined by one of the parameters (Rk, Ib or Ec): the line has enough valid
    grid tangents, and some of it has a negative grid voltage."""
    if line is None:
        return False

    tangents = line.calculable_tangents()
    return len(tangents) >= MIN_TANGENTS and tangents[-1].grid_V < 0


def _zero_grid_V(line: LoadLine | None) -> float | None:
    """The plate voltage where the grid voltage along the line reaches zero, or None if the grid tangents don't
    run up to zero volts (then nothing is refused)."""
    if line is None or len(line.calculable_tangents()) < MIN_TANGENTS:
        return None

    ordered = line.calculable_tangents()
    if ordered[0].grid_V < 0 or ordered[-1].grid_V >= 0:
        return None

    return _plate_V_for_grid_V(line=line, grid_V=0.0)


def _first_allowed_V(line: LoadLine | None) -> float | None:
    """The lowest plate voltage an operating point may have (a margin past the zero volt grid place), or None if
    there is no such limit."""
    zero = _zero_grid_V(line)
    if zero is None:
        return None

    return zero + ZERO_GRID_MARGIN_V


def plate_V_too_low(line: LoadLine | None, plate_V: float) -> bool:
    """True if `plate_V` is below the lowest plate voltage an operating point may have (see `_first_allowed_V`): its
    grid voltage would not be negative, or would be too near zero volts."""
    lowest = _first_allowed_V(line)
    return lowest is not None and plate_V < lowest


def allowed_plate_V(line: LoadLine | None, plate_V: float) -> float:
    """`plate_V` itself, or if it is too low (see `plate_V_too_low`) the lowest plate voltage that is allowed."""
    lowest = _first_allowed_V(line)
    if lowest is None:
        return plate_V

    return max(plate_V, lowest)


def grid_bias_at(line: LoadLine, plate_V: float) -> float | None:
    """The grid voltage at this plate voltage (interpolated between the tangents); None outside them."""
    ordered = line.calculable_tangents()
    for first, second in zip(ordered, ordered[1:]):
        if first.plate_V <= plate_V <= second.plate_V and first.plate_V < second.plate_V:
            fraction = (plate_V - first.plate_V) / (second.plate_V - first.plate_V)
            return first.grid_V + fraction * (second.grid_V - first.grid_V)

    return None


def _rk(grid_V: float, current_mA: float) -> float | None:
    """-Ec / Ib in kilohms (None without a plate current)."""
    if current_mA <= 0:
        return None

    return -grid_V / current_mA


def value_range(line: LoadLine, parameter: Parameter) -> Span | None:
    """The lowest and highest value of the parameter along the line between the outermost grid tangents, as far as
    the grid voltage is negative and not too near zero; None if it can't be set (too few tangents, a constant
    current line has one current, no plate current at an end)."""
    if not may_be_defined(line):
        return None

    ordered = line.calculable_tangents()
    near = ordered[0].plate_V
    lowest = _first_allowed_V(line)
    if lowest is not None:
        near = lowest
    far = ordered[-1].plate_V
    # RI#32: with the zero volt grid place less than ZERO_GRID_MARGIN_V before the last tangent, no allowed place is
    # left between the tangents (near > far). There is no range then; this said so before too (`grid_bias_at` of a
    # place past the last tangent is None), but only by way of that.
    if near > far:
        return None

    grid_near, grid_far = grid_bias_at(line=line, plate_V=near), grid_bias_at(line=line, plate_V=far)
    if grid_near is None or grid_far is None:
        return None

    if parameter is Parameter.GRID_VOLTAGE:
        return Span(low=grid_far, high=grid_near)

    if parameter is Parameter.PLATE_CURRENT:
        if line.is_constant_current():
            return None

        return Span(low=line.current_at(far), high=line.current_at(near))

    low = _rk(grid_V=grid_near, current_mA=line.current_at(near))
    high = _rk(grid_V=grid_far, current_mA=line.current_at(far))
    if low is None or high is None:
        return None

    return Span(low=low, high=high)


def _plate_V_for_grid_V(line: LoadLine, grid_V: float) -> float | None:
    """The plate voltage where the grid voltage along the line (interpolated between the tangents) is `grid_V`, or
    None if no place between the outermost tangents has it."""
    ordered = line.calculable_tangents()
    for first, second in zip(ordered, ordered[1:]):
        if first.grid_V >= grid_V >= second.grid_V and first.grid_V > second.grid_V:
            fraction = (first.grid_V - grid_V) / (first.grid_V - second.grid_V)
            return first.plate_V + fraction * (second.plate_V - first.plate_V)

    return None


def _plate_V_for_rk(line: LoadLine, rk_kohm: float) -> float | None:
    """The plate voltage where -Ec = `rk_kohm` * Ib along the line, or None if no place between the outermost
    tangents has it. Solved segment by segment: both sides are straight lines of Eb within a segment."""
    ordered = line.calculable_tangents()
    for first, second in zip(ordered, ordered[1:]):
        width = second.plate_V - first.plate_V
        if width <= 0:
            continue

        grid_slope = (second.grid_V - first.grid_V) / width
        current_first = line.current_at(first.plate_V)
        current_slope = (line.current_at(second.plate_V) - current_first) / width
        denominator = grid_slope + rk_kohm * current_slope
        if denominator == 0:
            continue

        offset = -(first.grid_V + rk_kohm * current_first) / denominator
        if -EDGE_TOLERANCE <= offset <= width + EDGE_TOLERANCE:
            return first.plate_V + offset

    return None


def plate_V_for(line: LoadLine, parameter: Parameter, value: float) -> float | None:
    """The plate voltage of the line where the parameter has this value, or None if no place between the outermost grid
    tangents has it."""
    span = value_range(line=line, parameter=parameter)
    if span is None or not span[0] <= value <= span[1]:
        return None

    if parameter is Parameter.PLATE_CURRENT:
        plate_V: float | None = line.volts_at_ma(plate_mA=value)
    elif parameter is Parameter.GRID_VOLTAGE:
        plate_V = _plate_V_for_grid_V(line=line, grid_V=value)
    else:
        plate_V = _plate_V_for_rk(line=line, rk_kohm=value)

    if plate_V is None:
        return None

    ordered = line.calculable_tangents()
    plate_V = min(max(plate_V, ordered[0].plate_V), ordered[-1].plate_V)
    if plate_V_too_low(line=line, plate_V=plate_V):
        return None

    return plate_V


def rk_too_small(line: LoadLine) -> bool:
    """True for a line with a cathode resistor whose bias point would have a grid voltage too near zero volts (or
    above): the tangents run up to zero volts, and Rk is below the Rk of the first place that is allowed (which Rk
    increases to the right from). More tangents can't help; Rk is too small."""
    if not line.has_cathode_resistor() or _zero_grid_V(line) is None:
        return False

    # RI#32: when no allowed place is left between the tangents (`value_range` is None) this is False, which is right:
    # the bias point may be past the last tangent, and more tangents there can find it (the idle hint then asks for
    # tangents on both sides, not for a larger Rk)
    span = value_range(line=line, parameter=Parameter.CATHODE_RESISTOR)
    return span is not None and line.rk_kohm < span.low


def possible_plate_V_span(line: LoadLine) -> Span | None:
    """Where the operating point of a line with a cathode resistor must be while it can't be calculated yet, as a
    Span of plate voltages: the lowest and highest it can have, from the grid tangents so far; the whole line before
    there is a usable tangent. None for any other line, once the point can be calculated, when Rk is too small, or if
    the tangents contradict each other (the order rule of grid_rules prevents that).

    Going right along the line Ib falls, so Rk = -Ec / Ib rises and |Ec| grows (the tangents are in that order, see
    grid_rules). For a tangent with r = -Ec / Ib below Rk the solution is to its right, and there |Ec| = Rk * Ib is
    less than Rk * Ib of the tangent: its plate current is between |Ec| / Rk and the tangent's. A tangent with r above
    Rk limits the other way. The span is where all the tangents' limits overlap; every tangent narrows it."""
    if not line.has_cathode_resistor() or bias_plate_V(line) is not None or rk_too_small(line):
        return None

    if not line.grid_tangents_ordered():  # (they contradict each other)
        return None

    low, high = 0.0, line.b_plus_V
    for tangent in line.calculable_tangents():
        current = line.current_at(tangent.plate_V)
        if current <= 0:
            continue

        other_end = line.volts_at_ma(max(-tangent.grid_V, 0.0) / line.rk_kohm)  # (where Ib = |Ec| / Rk)
        ratio = -tangent.grid_V / current
        if ratio <= line.rk_kohm:
            low, high = max(low, tangent.plate_V), min(high, other_end)
        if ratio >= line.rk_kohm:
            low, high = max(low, other_end), min(high, tangent.plate_V)

    if low > high + EDGE_TOLERANCE:
        return None

    return Span(low=low, high=max(low, high))


def bias_plate_V(line: LoadLine) -> float | None:
    """The plate voltage of a line with a cathode resistor where -Ec = Rk * Ib (its operating point), or None when
    the grid tangents don't allow it (too few, or none that run past the solution)."""
    return plate_V_for(line=line, parameter=Parameter.CATHODE_RESISTOR, value=line.rk_kohm)
