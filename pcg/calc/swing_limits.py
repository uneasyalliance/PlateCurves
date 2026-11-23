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
The largest symmetric swing of the plate voltage is the smaller of the two distances from the operating point. The
largest input swing is found the same way in the input voltage, which is the grid voltage plus, for a cathode resistor
that is not bypassed, the voltage across it (its feedback adds to what the input must supply)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from functools import partial

from ..core.grid_rules import MIN_TANGENTS, grid_ordered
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
    rk_kohm: float  # a cathode resistor that is not bypassed (its voltage is part of the input), else 0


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

    plate_V: float  # the operating point
    grid_V: float  # its grid voltage (interpolated between the tangents)
    up_V: float  # how far the plate voltage can rise (toward cutoff) ...
    down_V: float  # ... and fall (toward grid current)
    up_limit: Limit
    down_limit: Limit
    peak_V: float  # the largest symmetric swing of the plate voltage: the smaller of the two
    limited_by: Limit  # which side that is
    input_up_V: float  # the input voltage can fall this far (the plate voltage rises) ...
    input_down_V: float  # ... and rise this far
    input_peak_V: float  # the largest symmetric swing of the input voltage: the smaller of the two


def _ac_current(line: LoadLine, plate_V: float) -> float:
    """The plate current of the line's AC load line at a plate voltage."""
    current = line.ac_current_at(plate_V)
    assert current is not None
    return current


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

        tangents = line.ac_load.grid_tangents
        end_V: float | None = plate_V + line.current_at(plate_V) * rac
        rk = 0.0 if line.ac_load.rk_bypassed else line.rk_kohm
        current_at: Callable[[float], float] = partial(_ac_current, line)
    else:
        tangents = line.grid_tangents
        end_V = None if line.is_constant_current() else line.b_plus_V
        rk = line.rk_kohm
        current_at = line.current_at
    if len(tangents) < MIN_TANGENTS or not grid_ordered(tangents):
        return None

    return DynamicLine(
            tangents=tuple(sorted(tangents, key=lambda tangent: tangent.plate_V)),
            current_at=current_at,
            end_V=end_V,
            rk_kohm=rk)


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


def _input_V(dynamic: DynamicLine, plate_V: float) -> float:
    """The input voltage at a plate voltage: the grid voltage plus the voltage across an unbypassed cathode resistor."""
    return grid_at(dynamic, plate_V) + dynamic.rk_kohm * dynamic.current_at(plate_V)


def swing_limits(dynamic: DynamicLine, plate_V: float, onset_V: float) -> SwingLimits | None:
    """The swing around the operating point at this plate voltage; None unless it is between the outermost tangents
    (nothing is calculated outside them)."""
    first, last = dynamic.tangents[0], dynamic.tangents[-1]
    if not first.plate_V <= plate_V <= last.plate_V:
        return None

    ends = bounds(dynamic, onset_V)
    up_V = max(0.0, ends.up_V - plate_V)
    down_V = max(0.0, plate_V - ends.down_V)
    limited_by = ends.up_limit if up_V < down_V else ends.down_limit
    here = _input_V(dynamic, plate_V)
    input_up = max(0.0, here - _input_V(dynamic, ends.up_V))
    input_down = max(0.0, _input_V(dynamic, ends.down_V) - here)
    return SwingLimits(
            plate_V=plate_V,
            grid_V=grid_at(dynamic, plate_V),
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
