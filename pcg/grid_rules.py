"""The rules for the points where a load line crosses the grid voltage curves. No Qt.

Going right along a load line (rising plate voltage) the plate current falls, so each grid voltage curve crossed has
a lower grid voltage than the one before: the grid voltages must strictly decrease as the plate voltages strictly
increase. This also rules out the same grid voltage twice. The functions take the list of points (ordered by plate
voltage); `skip` is the index of a point to leave out (the one being moved)."""
from __future__ import annotations

from collections.abc import Sequence

from . import text
from .load_line_model import GridTangent

SAME_PLACE_TOLERANCE = 1e-9  # plate voltages this close (relative to the larger of them and 1 V) are the same place


def _others(points: Sequence[GridTangent], skip: int | None) -> list[GridTangent]:
    return [point for index, point in enumerate(points) if index != skip]


def insert_index(points: Sequence[GridTangent], plate_V: float, skip: int | None = None) -> int:
    """Where a point at this plate voltage goes in the list (the number of points to its left)."""
    return sum(1 for point in _others(points, skip) if point.plate_V < plate_V)


def same_place(points: Sequence[GridTangent], plate_V: float, skip: int | None = None) -> bool:
    """True if a point is already at this plate voltage (two ticks at one place are refused)."""
    for point in _others(points, skip):
        scale = max(1.0, abs(point.plate_V), abs(plate_V))
        if abs(point.plate_V - plate_V) <= SAME_PLACE_TOLERANCE * scale:
            return True

    return False


def allowed_range(
        points: Sequence[GridTangent],
        plate_V: float,
        skip: int | None = None) -> tuple[float | None, float | None]:
    """(above, below): the grid voltage of a point at this plate voltage has to be below `above` (the grid voltage
    of the point to its left) and above `below` (that of the point to its right); None = no limit on that side."""
    others = _others(points, skip)
    index = insert_index(points=points, plate_V=plate_V, skip=skip)
    above = others[index - 1].grid_V if index > 0 else None
    below = others[index].grid_V if index < len(others) else None
    return above, below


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
        return text.GRID_RANGE_BETWEEN.format(above=text.volts(above), below=text.volts(below))

    if above is not None:
        return text.GRID_RANGE_BELOW.format(above=text.volts(above))

    assert below is not None
    return text.GRID_RANGE_ABOVE.format(below=text.volts(below))


def suggested_grid_V(points: Sequence[GridTangent]) -> float | None:
    """The grid voltage that continues the steps of the last two points (None with fewer than two points)."""
    if len(points) < 2:
        return None

    return points[-1].grid_V + (points[-1].grid_V - points[-2].grid_V)


def with_point(points: Sequence[GridTangent], point: GridTangent) -> list[GridTangent]:
    """The list with `point` added at its place."""
    index = insert_index(points=points, plate_V=point.plate_V)
    return [*points[:index], point, *points[index:]]


def order_problem(points: Sequence[GridTangent]) -> str | None:
    """Why a whole list is not allowed (None if it is): the plate voltages must increase, and the grid voltages
    decrease."""
    for before, after in zip(points, points[1:]):
        if not after.plate_V > before.plate_V:
            return text.GRID_ORDER_PLATE

        if not after.grid_V < before.grid_V:
            return text.GRID_ORDER_GRID

    return None
