#
#  grid_rules.py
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

"""The rules for the points where a load line crosses the grid voltage curves. No Qt.

Going right along a load line (rising plate voltage) the plate current falls, so each grid voltage curve crossed has
a lower grid voltage than the one before: the grid voltages must strictly decrease as the plate voltages strictly
increase. This also rules out the same grid voltage twice. The functions take the list of tangents (ordered by plate
voltage); `skip` is the index of a tangent to leave out (the one being moved)."""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, NamedTuple

from .. import strings as STR

if TYPE_CHECKING:  # (load_line_model imports operating_params, which imports this module)
    from .grid_tangent import GridTangent
    from .load_line_model import LoadLine

MIN_TANGENTS = 2  # fewest grid voltage tangents that calculations can use (to interpolate between two)
SAME_PLACE_TOLERANCE = 1e-9  # plate voltages this close (relative to the larger of them and 1 V) are the same place


def _others(tangents: Sequence[GridTangent], skip: int | None) -> list[GridTangent]:
    return [tangent for index, tangent in enumerate(tangents) if index != skip]


def insert_index(tangents: Sequence[GridTangent], plate_V: float, skip: int | None = None) -> int:
    """Where a tangent at this plate voltage goes in the list (the number of tangents to its left)."""
    return sum(1 for tangent in _others(tangents=tangents, skip=skip) if tangent.plate_V < plate_V)


def same_place(tangents: Sequence[GridTangent], plate_V: float, skip: int | None = None) -> bool:
    """True if a tangent is already at this plate voltage (two tangents at one place are refused)."""
    for tangent in _others(tangents=tangents, skip=skip):
        scale = max(1.0, abs(tangent.plate_V), abs(plate_V))
        if abs(tangent.plate_V - plate_V) <= SAME_PLACE_TOLERANCE * scale:
            return True

    return False


class GridLimits(NamedTuple):
    """What a new grid voltage has to stay inside of: None = no limit on that side."""
    above: float | None  # it has to be below this (the grid voltage of the tangent to its left)
    below: float | None  # and above this (that of the tangent to its right)


def _allowed_range(
        tangents: Sequence[GridTangent],
        plate_V: float,
        skip: int | None = None) -> GridLimits:
    """The limits `above` and `below`: the grid voltage of a tangent at this plate voltage has to be below `above`
    (the grid voltage of the tangent to its left) and above `below` (that of the tangent to its right); None = no limit on
    that side."""
    others = _others(tangents=tangents, skip=skip)
    index = insert_index(tangents=tangents, plate_V=plate_V, skip=skip)
    above = others[index - 1].grid_V if index > 0 else None
    below = others[index].grid_V if index < len(others) else None
    return GridLimits(above=above, below=below)


def grid_problem(
        tangents: Sequence[GridTangent],
        plate_V: float,
        grid_V: float,
        skip: int | None = None) -> str | None:
    """Why a tangent with this grid voltage can't be at this plate voltage (None if it can)."""
    above, below = _allowed_range(tangents=tangents, plate_V=plate_V, skip=skip)
    if (above is None or grid_V < above) and (below is None or grid_V > below):
        return None

    if above is not None and below is not None:
        return STR.GRID_RANGE_BETWEEN.format(above=STR.volts(above), below=STR.volts(below))

    if above is not None:
        return STR.GRID_RANGE_BELOW.format(above=STR.volts(above))

    assert below is not None
    return STR.GRID_RANGE_ABOVE.format(below=STR.volts(below))


def suggested_grid_V(tangents: Sequence[GridTangent]) -> float | None:
    """The grid voltage that continues the steps of the last two tangents (None with fewer than two tangents)."""
    if len(tangents) < 2:
        return None

    return tangents[-1].grid_V + (tangents[-1].grid_V - tangents[-2].grid_V)


def with_tangent(tangents: Sequence[GridTangent], tangent: GridTangent) -> list[GridTangent]:
    """The list with `tangent` added at its place."""
    index = insert_index(tangents=tangents, plate_V=tangent.plate_V)
    return [*tangents[:index], tangent, *tangents[index:]]


def plate_order_problem(tangents: Sequence[GridTangent]) -> str | None:
    """Why a whole list is not allowed (None if it is): the plate voltages must increase. (A file that breaks this
    is refused; the tool keeps the list in this order.)"""
    for before, after in zip(tangents, tangents[1:]):
        if not after.plate_V > before.plate_V:
            return STR.GRID_ORDER_PLATE

    return None


def grid_order_problem(tangents: Sequence[GridTangent]) -> str | None:
    """Why the grid voltages of a list are not right (None if they are): they must decrease as the plate voltages
    increase. Marking and adding keep this; editing a grid voltage may break it, after a warning, and a file may
    have it broken: whatever calculates from the tangents has to check (`grid_ordered`)."""
    for before, after in zip(tangents, tangents[1:]):
        if not after.grid_V < before.grid_V:
            return STR.GRID_ORDER_GRID

    return None


def grid_ordered(tangents: Sequence[GridTangent]) -> bool:
    """True if the grid voltages decrease as the plate voltages increase (what the calculations need). The tangents are
    by increasing plate voltage, as every list of grid tangents is (`TangentSet.marked`)."""
    return grid_order_problem(tangents) is None


def calculable(tangents: list[GridTangent]) -> list[GridTangent]:
    """The tangents to calculate from: the list itself if its grid voltages are in order (see `grid_ordered`), else
    none."""
    return tangents if grid_ordered(tangents) else []


def unordered_lines(line: LoadLine | None) -> str | None:
    """The name of the load line (or "DC and AC load lines") whose grid voltage tangents are not in order, for the
    warning that says so (`STR.GRID_UNORDERED`); None if they all are."""
    if line is None:
        return None

    dc = not line.tangents.ordered()
    ac = line.ac_load_line is not None and not line.ac_load_line.tangents.ordered()
    if dc and ac:
        return STR.GRID_LINES_BOTH

    if dc:
        return STR.LINE_DC

    if ac:
        return STR.LINE_AC

    return None


def can_finish(count: int) -> bool:
    """True if a marking session with this many tangents may end with Done (with none it can only be cancelled). One
    is enough: the calculations need two, but one already narrows the operating point's band."""
    return count >= 1


def operating_between(tangents: Sequence[GridTangent], plate_V: float) -> bool:
    """True if there are at least MIN_TANGENTS tangents and `plate_V` lies between the lowest and the highest plate
    voltage of them (on a tangent counts)."""
    if len(tangents) < MIN_TANGENTS:
        return False

    plates = [tangent.plate_V for tangent in tangents]
    return min(plates) <= plate_V <= max(plates)


def misplaced(tangents: Sequence[GridTangent], operating_V: float | None) -> bool:
    """True if there are tangents and an operating point, but the operating point is not between two of the
    tangents (what any calculation based on the tangents needs)."""
    return bool(tangents) and operating_V is not None and not operating_between(tangents=tangents, plate_V=operating_V)


def operating_misplaced(line: LoadLine) -> bool:
    """`misplaced` for the DC load line's tangents and operating point."""
    return misplaced(tangents=line.tangents.marked, operating_V=line.operating_V())

