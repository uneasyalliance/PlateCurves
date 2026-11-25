"""Where the electrical limits and the axis lines are on the graph, for finding which one a pointer is on. No Qt."""
from __future__ import annotations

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
    """True if `here` is on the axes: within `tolerance` (viewport pixels) of an axis line, or outside the plot
    rectangle altogether. Whether the axis lines (or anything else of the axes) are shown does not matter."""
    axes = doc.axes
    if axes is None:
        return False

    origin = to_viewport(axes.origin_x_px, axes.origin_y_px)
    for end in (axes.x_end(), axes.y_end()):
        if point_segment_distance(point=here, start=origin, end=to_viewport(*end)) <= tolerance:
            return True

    corners = [to_viewport(*corner) for corner in axes.corners()]
    turns = []
    for start, end in zip(corners, corners[1:] + corners[:1]):
        turns.append((end[0] - start[0]) * (here[1] - start[1]) - (end[1] - start[1]) * (here[0] - start[0]))
    inside = all(turn >= 0 for turn in turns) or all(turn <= 0 for turn in turns)  # (the same side of every edge)
    return not inside
