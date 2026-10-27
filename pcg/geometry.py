"""Pure calculations: ticks, number formatting, line clipping, popup placement, view animation
and window sizing. No Qt."""
import math
import re

from .aliases import Anchor, Point, Rect
from .constants import WINDOW_FRAME_HEIGHT


def nice_step(span: float, target: int = 8) -> float:
    """A round step (1, 2, 5 or 10 times a power of 10) that divides `span` into about `target` parts."""
    raw = abs(span) / target
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag

    return 10 * mag


def tick_values(a: float, b: float, target: int = 8) -> list[float]:
    """Round tick values from data value `a` to `b` (either order), about `target` of them."""
    lo, hi = sorted((a, b))
    if hi - lo <= 0:
        return []

    step = nice_step(span=hi - lo, target=target)
    n0 = math.ceil(lo / step - 1e-9)
    n1 = math.floor(hi / step + 1e-9)
    # rounded to drop floating point noise (0.30000000000000004)
    return [round(n * step, 10) for n in range(n0, n1 + 1)]


def axis_value_decimals(a: float, b: float) -> int:
    """How many decimal places to show for values on an axis that runs from data value `a` to
    data value `b`: enough for 4 significant digits at the largest value on the axis, so every
    value on that axis is shown with the same number of decimals (0 to 400 V gives 1 decimal,
    0 to 50 mA gives 2). Never fewer than 0 or more than 6."""
    top = max(abs(a), abs(b))
    if top <= 0:
        return 2

    return max(0, min(6, 3 - math.floor(math.log10(top))))


MAX_TYPED_DIGITS = 3  # significant figures a number typed into a box may have
_TYPED_NUMBER = re.compile(r"[+-]?\d*\.?\d*")


def significant_digits(text: str) -> int:
    """How many significant figures a typed number has: the digits from the first one that is not zero to the last
    one that is not (so "0.0123", "12.3", "123" and "1230" all have 3)."""
    digits = re.sub(r"\D", "", text).strip("0")
    return len(digits)


def typed_number_allowed(text: str) -> bool:
    """True if `text` can be the start of a number the boxes accept: a sign, digits and a decimal point only, with
    at most MAX_TYPED_DIGITS significant figures."""
    return _TYPED_NUMBER.fullmatch(text) is not None and significant_digits(text) <= MAX_TYPED_DIGITS


def fmt_fixed(v: float, decimals: int) -> str:
    """Format with a fixed number of decimals (zero-filled); never shows '-0.0'."""
    if round(v, decimals) == 0:
        v = 0.0
    return f"{v:.{decimals}f}"


def clip_segment(
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        left: float,  # the rectangle to clip to
        top: float,
        right: float,
        bottom: float) -> Rect | None:
    """Liang-Barsky: the part of segment (x1,y1)-(x2,y2) inside the rectangle, as
    (x1, y1, x2, y2), or None if none of it is inside."""
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in (
            (-dx, x1 - left),
            (dx, right - x1),
            (-dy, y1 - top),
            (dy, bottom - y1)):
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
    return (x1 + t0 * dx,
            y1 + t0 * dy,
            x1 + t1 * dx,
            y1 + t1 * dy)


def segment_fraction(point: Point, start: Point, end: Point) -> float:
    """How far along the line segment from `start` to `end` (all (x, y) pairs) the point nearest to `point`
    is: 0 at `start`, 1 at `end`, never outside 0..1."""
    px, py = point
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    return 0.0 if length_sq == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))


def point_segment_distance(point: Point, start: Point, end: Point) -> float:
    """The distance from `point` to the line segment from `start` to `end` (all (x, y) pairs)."""
    t = segment_fraction(point=point, start=start, end=end)
    x = start[0] + t * (end[0] - start[0])
    y = start[1] + t * (end[1] - start[1])
    return math.hypot(point[0] - x, point[1] - y)


def popup_position(
        point: Point,
        size: tuple[int, int],
        area: Rect,
        clearance: float) -> Point:
    """Top left corner for a popup of `size` (width, height, title bar included) that stays out
    of the way of `point` (x, y), inside `area` (left, top, right, bottom): above and to the
    right of the point, `clearance` away from it; moved to the other side of the point if
    there is no room on that side."""
    width, height = size
    left, top, right, bottom = area
    px, py = point
    x = px + clearance
    if x + width > right:
        x = px - clearance - width  # no room to the right: put it to the left
    y = py - clearance - height
    if y < top:
        y = py + clearance  # no room above: put it below
    x = max(left, min(x, right - width))
    y = max(top, min(y, bottom - height))
    return x, y


def blend_view(
        start_scale: float,
        end_scale: float,
        start_center: Point,
        end_center: Point,
        t: float) -> tuple[float, float, float]:
    """The view part of the way (t = 0..1) from one zoom and center to another: (scale, x, y).
    The zoom changes by the same factor in equal times, so it looks even."""
    scale = start_scale * (end_scale / start_scale) ** t
    x = start_center[0] + (end_center[0] - start_center[0]) * t
    y = start_center[1] + (end_center[1] - start_center[1]) * t
    return scale, x, y


def default_window_size(available_width: int, available_height: int, side_width: int = 0) -> tuple[int, int]:
    """Width and height of the first window's contents: the graph area is 4:3 and as tall as the screen's usable
    area allows (leaving room for the title bar), with the side panel (`side_width`) beside it. If graph and panel
    together are wider than the usable area, the graph gets narrower (and shorter, to stay 4:3)."""
    height = available_height - WINDOW_FRAME_HEIGHT
    width = height * 4 // 3
    if width + side_width > available_width:
        width = max(available_width - side_width, 0)
        height = width * 3 // 4
    return width + side_width, height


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
