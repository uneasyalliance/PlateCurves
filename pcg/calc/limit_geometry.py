#
#  limit_geometry.py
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

"""Where the electrical limits and the axis lines are on the graph, for finding which one a pointer is on. No Qt."""
from __future__ import annotations

import math
from collections.abc import Callable

from ..core.aliases import Point, Segment
from ..core.axis_calibration import AxisCalibration
from ..core.document import Document
from ..core.electrical_limits import ELECTRICAL_LIMITS, POWER, VOLTAGE, ElectricalLimit
from ..core.geometry import clip_segment, point_segment_distance

POWER_CURVE_SAMPLES = 160  # points along the X axis used to follow the max power curve


def limit_segments(limit: ElectricalLimit, value: float, axes: AxisCalibration) -> list[Segment]:
    """The parts of a limit inside the plot rectangle as short straight pieces (image pixels). The max power curve
    is followed by POWER_CURVE_SAMPLES pieces at most; a limit off the graph has none. Each piece is clipped to the
    rectangle, so a piece that leaves it (the power curve runs off the top near 0 V) reaches the edge, as the drawn
    curve does, instead of stopping at the last sample inside."""
    x_lo, y_lo, x_hi, y_hi = axes.data_range()
    if limit is POWER:
        points: list[Point | None] = []
        for i in range(POWER_CURVE_SAMPLES + 1):
            v = x_lo + (x_hi - x_lo) * i / POWER_CURVE_SAMPLES
            points.append((v, 1000.0 * value / v) if v > 0 else None)
        # RI#21: where the samples cross 0 V (an X axis starting at or below 0 V), the piece from 0 V to the first
        # sample above it is left out: the curve there runs off to infinity, usually above the plot, but with a small
        # power it can come into the plot within that first sample step. The drawn curve (overlay) has it; only this
        # hit-test misses it, over one step (1 / POWER_CURVE_SAMPLES of the range) at most.

        pieces = []
        for a, b in zip(points, points[1:]):
            if a is None or b is None:
                continue

            inside = clip_segment(
                    x1=a[0],
                    y1=a[1],
                    x2=b[0],
                    y2=b[1],
                    left=x_lo,
                    top=y_lo,
                    right=x_hi,
                    bottom=y_hi)
            if inside is not None:
                pieces.append(Segment(
                        start=axes.to_image(volts=inside.x1, ma=inside.y1),
                        end=axes.to_image(volts=inside.x2, ma=inside.y2)))

        return pieces

    if limit is VOLTAGE:
        if not x_lo <= value <= x_hi:
            return []

        return [Segment(start=axes.to_image(volts=value, ma=y_lo), end=axes.to_image(volts=value, ma=y_hi))]

    if not y_lo <= value <= y_hi:
        return []

    return [Segment(start=axes.to_image(volts=x_lo, ma=value), end=axes.to_image(volts=x_hi, ma=value))]


def nearest_limit(
        doc: Document,
        to_viewport: Callable[[float, float], Point],  # image pixels -> viewport pixels
        here: Point,  # viewport pixels
        tolerance: float) -> ElectricalLimit | None:
    """The shown limit nearest to `here` if one is within `tolerance` (viewport pixels) of it, else None."""
    axes = doc.axes
    if axes is None:
        return None

    best, best_distance = None, tolerance
    for limit in ELECTRICAL_LIMITS:
        defined = limit.defined(doc)
        if defined is None or not defined.display.visibility.element_shown():
            continue

        for start, end in limit_segments(limit=limit, value=defined.value, axes=axes):
            distance = point_segment_distance(point=here, start=to_viewport(*start), end=to_viewport(*end))
            if distance <= best_distance:
                best, best_distance = limit, distance
    return best


def on_axes(
        doc: Document,
        to_viewport: Callable[[float, float], Point],  # image pixels -> viewport pixels
        here: Point,  # viewport pixels
        tolerance: float) -> bool:
    """True if `here` is on the axes. The axes are taken to run from the origin through their end points and on
    without limit: `here` is on them if it is within `tolerance` (viewport pixels) of either, or on the far side of
    either (left of the Y axis, below the X axis). Past the ends of the axes it is not. Whether the axis lines (or
    anything else of the axes) are shown does not matter."""
    # RI#21: the docstring and the code below disagree past the ends of the axes. The code counts every point that is
    # not inside the quadrant of positive values (beyond tolerance): left of the Y axis or below the X axis, however far
    # along the axes, so also past their ends (beyond the X end and below the X axis, say); only past the ends inside
    # the quadrant is it not. TBD: Which is wanted is not decided yet.
    axes = doc.axes
    if axes is None:
        return False

    origin = to_viewport(axes.origin_x_px, axes.origin_y_px)
    x_end = to_viewport(*axes.x_end())
    y_end = to_viewport(*axes.y_end())
    x_length = math.hypot(x_end[0] - origin[0], x_end[1] - origin[1])
    y_length = math.hypot(y_end[0] - origin[0], y_end[1] - origin[1])
    if x_length == 0 or y_length == 0:
        return False

    dx, dy = here[0] - origin[0], here[1] - origin[1]
    along_x = (dx * (x_end[0] - origin[0]) + dy * (x_end[1] - origin[1])) / x_length  # (the axes are at right angles)
    along_y = (dx * (y_end[0] - origin[0]) + dy * (y_end[1] - origin[1])) / y_length
    return not (along_x > tolerance and along_y > tolerance)
