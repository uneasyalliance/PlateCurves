#
#  geometry.py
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

"""Pure calculations: ticks, number formatting, line clipping, popup placement, view animation
and window sizing. No Qt."""
import math
import re
from typing import NamedTuple

from .aliases import Anchor, FramePoint, GlobalPoint, GlobalSize, ImagePoint, Rect, Segment, assert_same_frame
from .constants import WINDOW_FRAME_HEIGHT


def _nice_step(span: float, target: int = 8) -> float:
    """A round step (1, 2, 5 or 10 times a power of 10) that divides `span` into about `target` parts. A span of zero
    (or one that is not a number) has no step of its own, and 1 is returned; `tick_values`, the only caller, asks
    only about a span above zero."""
    assert target > 0  # RI#30
    raw = abs(span) / target
    if not 0 < raw < math.inf:
        return 1.0

    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag

    return 10 * mag


def tick_values(a: float, b: float, target: int = 8) -> list[float]:
    """Round tick values from data value `a` to `b` (either order), about `target` of them."""
    assert math.isfinite(a) and math.isfinite(b)  # RI#30: the ends of validated axes
    lo, hi = sorted((a, b))
    if hi - lo <= 0:
        return []

    step = _nice_step(span=hi - lo, target=target)
    n0 = math.ceil(lo / step - 1e-9)
    n1 = math.floor(hi / step + 1e-9)
    # rounded to drop floating point noise (0.30000000000000004)
    return [round(n * step, 10) for n in range(n0, n1 + 1)]


MAX_ENTERED_DIGITS = 3  # significant figures a number entered into a box may have
_ENTERED_NUMBER = re.compile(r"[+-]?\d*\.?\d*")


def _significant_digits(text: str) -> int:
    """How many significant figures an entered number has: the digits from the first one that is not zero to the last
    one that is not (so "0.0123", "12.3", "123" and "1230" all have 3)."""
    digits = re.sub(r"\D", "", text).strip("0")
    return len(digits)


def entered_number_allowed(text: str) -> bool:
    """True if `text` can be the start of a number the boxes accept: a sign, digits and a decimal point only, with
    at most MAX_ENTERED_DIGITS significant figures."""
    return _ENTERED_NUMBER.fullmatch(text) is not None and _significant_digits(text) <= MAX_ENTERED_DIGITS


def clip_segment(segment: Segment[FramePoint], area: Rect[FramePoint]) -> Segment[FramePoint] | None:
    """Liang-Barsky: the part of `segment` inside the rectangle `area` (all in the same frame), or None if none of it
    is inside."""
    assert_same_frame(segment.start, segment.end, area.top_left, area.bottom_right)
    (x1, y1), (x2, y2) = segment
    dx, dy = x2 - x1, y2 - y1
    # the part of the segment kept so far runs from t0 to t1, as fractions of the way from its start (0) to its end (1):
    # it starts as the whole segment, and each of the area's four edges below can only shorten it
    t0, t1 = 0.0, 1.0
    for p, q in (
            (-dx, x1 - area.left),
            (dx, area.right - x1),
            (-dy, y1 - area.top),
            (dy, area.bottom - y1)):
        if p == 0:
            if q < 0:
                return None

            continue

        r = q / p
        if p < 0:
            if r > t1:
                return None

            t0 = max(t0, r)
        else:
            if r < t0:
                return None

            t1 = min(t1, r)

    point_type = type(segment.start)
    return Segment(
            start=point_type(x1 + t0 * dx, y1 + t0 * dy),
            end=point_type(x1 + t1 * dx, y1 + t1 * dy))


def segment_fraction(point: FramePoint, start: FramePoint, end: FramePoint) -> float:
    """How far along the line segment from `start` to `end` (all in the same frame) the point nearest to `point`
    is: 0 at `start`, 1 at `end`, never outside 0..1."""
    assert_same_frame(point, start, end)
    px, py = point
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return 0.0

    return max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))


def segment_middle(segment: Segment[FramePoint]) -> FramePoint:
    """The point halfway along `segment`, in the same frame."""
    start, end = segment
    return type(start)(x=(start.x + end.x) / 2, y=(start.y + end.y) / 2)


def point_segment_distance(point: FramePoint, start: FramePoint, end: FramePoint) -> float:
    """The distance from `point` to the line segment from `start` to `end` (all in the same frame)."""
    assert_same_frame(point, start, end)
    t = segment_fraction(point=point, start=start, end=end)
    x = start[0] + t * (end[0] - start[0])
    y = start[1] + t * (end[1] - start[1])
    return math.hypot(point[0] - x, point[1] - y)


def popup_position(
        point: GlobalPoint,
        size: GlobalSize,
        area: Rect[GlobalPoint],
        clearance: float) -> GlobalPoint:
    """Top left corner for a popup of `size` (width, height, title bar included) that stays out
    of the way of `point`, inside `area` (a monitor's available geometry): above and to the
    right of the point, `clearance` away from it; moved to the other side of the point if
    there is no room on that side."""
    width, height = size.width, size.height
    left, top, right, bottom = area.left, area.top, area.right, area.bottom
    px, py = point
    x = px + clearance
    if x + width > right:
        x = px - clearance - width  # no room to the right: put it to the left
    y = py - clearance - height
    if y < top:
        y = py + clearance  # no room above: put it below
    x = max(left, min(x, right - width))
    y = max(top, min(y, bottom - height))
    return GlobalPoint(x=x, y=y)


class ViewState(NamedTuple):
    """A zoom and the scene point at the middle of the window."""
    scale: float
    center: ImagePoint


def blend_view(
        start_scale: float,
        end_scale: float,
        start_center: ImagePoint,
        end_center: ImagePoint,
        t: float) -> ViewState:
    """The view part of the way (t = 0..1) from one zoom and center to another.
    The zoom changes by the same factor in equal times, so it looks even."""
    assert start_scale > 0 and end_scale > 0  # RI#30: a view's zoom is above zero
    scale = start_scale * (end_scale / start_scale) ** t
    center = start_center.moved(vector=start_center.vector_to(end_center), factor=t)
    return ViewState(scale=scale, center=center)


def default_window_size(available_width: int, available_height: int, side_width: int = 0) -> GlobalSize:
    """Width and height of the first window's contents: the graph area is 4:3 and as tall as the screen's usable
    area allows (leaving room for the title bar), with the side panel (`side_width`) beside it. If graph and panel
    together are wider than the usable area, the graph gets narrower (and shorter, to stay 4:3)."""
    assert available_height > WINDOW_FRAME_HEIGHT  # RI#30: a screen is taller than a title bar
    height = available_height - WINDOW_FRAME_HEIGHT
    width = height * 4 // 3
    if width + side_width > available_width:
        width = max(available_width - side_width, 0)
        height = width * 3 // 4
    return GlobalSize(width=width + side_width, height=height)


def anchored_center(
        low: float,
        high: float,
        half: float,
        where: Anchor) -> float:
    """One coordinate of the center of a view that shows `half` on each side of it, kept inside
    the range low..high. `where` is "low" or "high" (that end of the range is flush with that
    edge of the view) or a coordinate to center on (moved only as far as needed to stay inside
    the range). If the view is larger than the range, the middle of the range."""
    if high - low <= 2 * half:
        return (low + high) / 2

    if where == "low":
        return low + half

    if where == "high":
        return high - half

    return min(max(where, low + half), high - half)
