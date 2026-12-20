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
increase. This also rules out the same grid voltage twice. The functions take the list of points (ordered by plate
voltage); `skip` is the index of a point to leave out (the one being moved)."""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, NamedTuple

from .. import strings as STR

if TYPE_CHECKING:  # (load_line_model imports operating_params, which imports this module)
    from .load_line_model import GridTangent, LoadLine

MIN_TANGENTS = 2  # fewest grid voltage tangents that calculations can use (to interpolate between two)
SAME_PLACE_TOLERANCE = 1e-9  # plate voltages this close (relative to the larger of them and 1 V) are the same place


def _others(points: Sequence[GridTangent], skip: int | None) -> list[GridTangent]:
    return [point for index, point in enumerate(points) if index != skip]


def insert_index(points: Sequence[GridTangent], plate_V: float, skip: int | None = None) -> int:
    """Where a point at this plate voltage goes in the list (the number of points to its left)."""
    return sum(1 for point in _others(points=points, skip=skip) if point.plate_V < plate_V)


def same_place(points: Sequence[GridTangent], plate_V: float, skip: int | None = None) -> bool:
    """True if a point is already at this plate voltage (two ticks at one place are refused)."""
    for point in _others(points=points, skip=skip):
        scale = max(1.0, abs(point.plate_V), abs(plate_V))
        if abs(point.plate_V - plate_V) <= SAME_PLACE_TOLERANCE * scale:
            return True

    return False


class GridLimits(NamedTuple):
    """What a new grid voltage has to stay inside of: None = no limit on that side."""
    above: float | None  # it has to be below this (the grid voltage of the point to its left)
    below: float | None  # and above this (that of the point to its right)


def allowed_range(
        points: Sequence[GridTangent],
        plate_V: float,
        skip: int | None = None) -> GridLimits:
    """The limits `above` and `below`: the grid voltage of a point at this plate voltage has to be below `above`
    (the grid voltage of the point to its left) and above `below` (that of the point to its right); None = no limit on
    that side."""
    others = _others(points=points, skip=skip)
    index = insert_index(points=points, plate_V=plate_V, skip=skip)
    above = others[index - 1].grid_V if index > 0 else None
    below = others[index].grid_V if index < len(others) else None
    return GridLimits(above=above, below=below)


def grid_problem(
        points: Sequence[GridTangent],
        plate_V: float,
        grid_V: float,
        skip: int | None = None) -> str | None:
    """Why a point with this grid voltage can't be at this plate voltage (None if it can)."""
    above, below = allowed_range(points=points, plate_V=plate_V, skip=skip)
    if (above is None or grid_V < above) and (below is None or grid_V > below):
        return None

    if above is not None and below is not None:
        return STR.GRID_RANGE_BETWEEN.format(above=STR.volts(above), below=STR.volts(below))

    if above is not None:
        return STR.GRID_RANGE_BELOW.format(above=STR.volts(above))

    assert below is not None
    return STR.GRID_RANGE_ABOVE.format(below=STR.volts(below))


def suggested_grid_V(points: Sequence[GridTangent]) -> float | None:
    """The grid voltage that continues the steps of the last two points (None with fewer than two points)."""
    if len(points) < 2:
        return None

    return points[-1].grid_V + (points[-1].grid_V - points[-2].grid_V)


def with_point(points: Sequence[GridTangent], point: GridTangent) -> list[GridTangent]:
    """The list with `point` added at its place."""
    index = insert_index(points=points, plate_V=point.plate_V)
    return [*points[:index], point, *points[index:]]


def plate_order_problem(points: Sequence[GridTangent]) -> str | None:
    """Why a whole list is not allowed (None if it is): the plate voltages must increase. (A file that breaks this
    is refused; the tool keeps the list in this order.)"""
    for before, after in zip(points, points[1:]):
        if not after.plate_V > before.plate_V:
            return STR.GRID_ORDER_PLATE

    return None


def grid_order_problem(points: Sequence[GridTangent]) -> str | None:
    """Why the grid voltages of a list are not right (None if they are): they must decrease as the plate voltages
    increase. Marking and adding keep this; editing a grid voltage may break it, after a warning, and a file may
    have it broken: whatever calculates from the tangents has to check (`grid_ordered`)."""
    for before, after in zip(points, points[1:]):
        if not after.grid_V < before.grid_V:
            return STR.GRID_ORDER_GRID

    return None


def grid_ordered(points: Sequence[GridTangent]) -> bool:
    """True if the grid voltages decrease as the plate voltages increase (what the calculations need). The points are
    by increasing plate voltage, as every list of grid tangents is (`LoadLine.grid_tangents`)."""
    return grid_order_problem(points) is None


def calculable(points: list[GridTangent]) -> list[GridTangent]:
    """The points to calculate from: the list itself if its grid voltages are in order (see `grid_ordered`), else
    none."""
    return points if grid_ordered(points) else []


def order_problem(points: Sequence[GridTangent]) -> str | None:
    """Why a whole list is not right (None if it is): the plate voltages must increase, and the grid voltages
    decrease."""
    return plate_order_problem(points) or grid_order_problem(points)


def unordered_lines(line: LoadLine | None) -> str | None:
    """The name of the load line (or "DC and AC load lines") whose grid voltage tangents are not in order, for the
    warning that says so (`STR.GRID_UNORDERED`); None if they all are."""
    if line is None:
        return None

    dc = not line.grid_tangents_ordered()
    ac = line.ac_load is not None and not line.ac_load.grid_tangents_ordered()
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


def operating_between(points: Sequence[GridTangent], plate_V: float) -> bool:
    """True if there are at least MIN_TANGENTS points and `plate_V` lies between the lowest and the highest plate
    voltage of them (on a point counts)."""
    if len(points) < MIN_TANGENTS:
        return False

    plates = [point.plate_V for point in points]
    return min(plates) <= plate_V <= max(plates)


def misplaced(points: Sequence[GridTangent], operating_V: float | None) -> bool:
    """True if there are tangents and an operating point, but the operating point is not between two of the
    tangents (what any calculation based on the tangents needs)."""
    return bool(points) and operating_V is not None and not operating_between(points=points, plate_V=operating_V)


def operating_misplaced(line: LoadLine) -> bool:
    """True if the line has grid voltage tangents and an operating point, but the operating point is not between two
    of the tangents (what any calculation based on the tangents needs)."""
    plate_V = line.operating_V()
    return (bool(line.grid_tangents)
            and plate_V is not None
            and not operating_between(points=line.grid_tangents, plate_V=plate_V))
