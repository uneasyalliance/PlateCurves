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

from ..core.aliases import DataPoint, ImagePoint, Segment, ViewportPoint
from ..core.axis_calibration import AxisCalibration
from ..core.document import Document
from ..core.electrical_limits import ELECTRICAL_LIMITS, POWER, VOLTAGE, ElectricalLimit
from ..core.geometry import clip_segment, point_segment_distance

POWER_CURVE_SAMPLES = 160  # points along the X axis used to follow the max power curve


def limit_segments(limit: ElectricalLimit, value: float, axes: AxisCalibration) -> list[Segment[ImagePoint]]:
    """The parts of a limit inside the plot rectangle as short straight pieces (image pixels). The max power curve
    is followed by POWER_CURVE_SAMPLES pieces at most; a limit off the graph has none. Each piece is clipped to the
    rectangle, so a piece that leaves it (the power curve runs off the top near 0 V) reaches the edge, as the drawn
    curve does, instead of stopping at the last sample inside."""
    plot = axes.data_rect()
    if limit is POWER:
        points: list[DataPoint | None] = []
        for i in range(POWER_CURVE_SAMPLES + 1):
            v = plot.left + (plot.right - plot.left) * i / POWER_CURVE_SAMPLES
            points.append(DataPoint(x=v, y=1000.0 * value / v) if v > 0 else None)
        # RI#21: where the samples cross 0 V (an X axis starting at or below 0 V), the piece from 0 V to the first
        # sample above it is left out: the curve there runs off to infinity, usually above the plot, but with a small
        # power it can come into the plot within that first sample step. The drawn curve (overlay) has it; only this
        # hit-test misses it, over one step (1 / POWER_CURVE_SAMPLES of the range) at most.

        pieces = []
        for a, b in zip(points, points[1:]):
            if a is None or b is None:
                continue

            inside = clip_segment(segment=Segment(start=a, end=b), area=plot)
            if inside is not None:
                pieces.append(Segment(start=axes.to_image(inside.start), end=axes.to_image(inside.end)))

        return pieces

    if limit is VOLTAGE:
        if not plot.left <= value <= plot.right:
            return []

        return [Segment(
                start=axes.to_image(DataPoint(x=value, y=plot.top)),
                end=axes.to_image(DataPoint(x=value, y=plot.bottom)))]

    if not plot.top <= value <= plot.bottom:
        return []

    return [Segment(
            start=axes.to_image(DataPoint(x=plot.left, y=value)),
            end=axes.to_image(DataPoint(x=plot.right, y=value)))]


def nearest_limit(
        doc: Document,
        to_viewport: Callable[[ImagePoint], ViewportPoint],
        here: ViewportPoint,
        tolerance: float) -> ElectricalLimit | None:
    """The electrical limit line or curve nearest to `here` if one is within `tolerance`
    (viewport pixels) of it, else None."""
    axes = doc.axes
    if axes is None:
        return None

    best, best_distance = None, tolerance
    for limit in ELECTRICAL_LIMITS:
        defined = limit.defined(doc)
        if defined is None or not defined.visibility.element_shown():
            continue

        for start, end in limit_segments(limit=limit, value=defined.value, axes=axes):
            distance = point_segment_distance(point=here, start=to_viewport(start), end=to_viewport(end))
            if distance <= best_distance:
                best, best_distance = limit, distance
    return best


def on_or_outside_axes(
        doc: Document,
        to_viewport: Callable[[ImagePoint], ViewportPoint],
        here: ViewportPoint,
        tolerance: float) -> bool:
    """True if `here` is on either axis, within `tolerance` (viewport pixels), or outside them: left of the Y axis or
    below the X axis. False with no axes, or axes of no length."""
    axes = doc.axes
    if axes is None:
        return False

    # the axes on the screen: work in viewport pixels, so that the tolerance doesn't depend on the zoom
    origin = to_viewport(axes.origin())
    x_end = to_viewport(axes.x_end())
    y_end = to_viewport(axes.y_end())

    # the length of each axis, to divide by below (an axis of no length has no direction)
    x_length = math.hypot(x_end[0] - origin[0], x_end[1] - origin[1])
    y_length = math.hypot(y_end[0] - origin[0], y_end[1] - origin[1])
    if x_length == 0 or y_length == 0:
        return False

    # how far `here` is from each axis line, in pixels. Only that matters, not where along the lines the axes end: the
    # end points just give each axis its direction. The dot product of the vector from the origin to `here` with an
    # axis's vector, over that axis's length, is the distance measured in that axis's direction. The axes are at right
    # angles, so along_x (measured along the X axis) is the distance from the Y axis line, and along_y that from the X
    # axis line; each is negative on the far side of its line. Turned or mirrored axes need nothing extra
    dx, dy = here[0] - origin[0], here[1] - origin[1]
    along_x = (dx * (x_end[0] - origin[0]) + dy * (x_end[1] - origin[1])) / x_length
    along_y = (dx * (y_end[0] - origin[0]) + dy * (y_end[1] - origin[1])) / y_length

    # the axes are taken to run on without limit (RI#21), so the only places that are not at or outside them are in the
    # quadrant they bound, more than the tolerance from both, however far along (past their ends too). Whether the
    # axis items are shown does not matter
    return not (along_x > tolerance and along_y > tolerance)
