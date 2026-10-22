"""Pure calculations: ticks, number formatting, line clipping, popup placement, view animation
and window sizing. No Qt."""
import math

from .constants import WINDOW_FRAME_HEIGHT


def nice_step(span, target=8):
    raw = abs(span) / target
    mag = 10 ** math.floor(math.log10(raw))
    for m in (
            1,
            2,
            5,
            10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def tick_values(a, b, target=8):
    lo, hi = sorted((a, b))
    if hi - lo <= 0:
        return []

    step = nice_step(span=hi - lo, target=target)
    n0 = math.ceil(lo / step - 1e-9)
    n1 = math.floor(hi / step + 1e-9)
    return [round(n * step, 10) for n in range(n0, n1 + 1)]


def axis_value_decimals(a, b):
    """How many decimal places to show for values on an axis that runs from data value `a` to
    data value `b`: enough for 4 significant digits at the largest value on the axis, so every
    value on that axis is shown with the same number of decimals (0 to 400 V gives 1 decimal,
    0 to 50 mA gives 2). Never fewer than 0 or more than 6."""
    top = max(abs(a), abs(b))
    if top <= 0:
        return 2

    return max(0, min(6, 3 - math.floor(math.log10(top))))


def fmt_fixed(v, decimals):
    """Format with a fixed number of decimals (zero-filled); never shows '-0.0'."""
    if round(v, decimals) == 0:
        v = 0.0
    return f"{v:.{decimals}f}"


def clip_segment(
        x1,
        y1,
        x2,
        y2,
        left,
        top,
        right,
        bottom):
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
    return (
            x1 + t0 * dx,
            y1 + t0 * dy,
            x1 + t1 * dx,
            y1 + t1 * dy)

def point_segment_distance(point, start, end):
    """The distance from `point` to the line segment from `start` to `end` (all (x, y) pairs)."""
    px, py = point
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    length_sq = dx * dx + dy * dy
    t = 0.0 if length_sq == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def popup_position(
        point,
        size,
        area,
        clearance):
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
        start_scale,
        end_scale,
        start_center,
        end_center,
        t):
    """The view part of the way (t = 0..1) from one zoom and center to another: (scale, x, y).
    The zoom changes by the same factor in equal times, so it looks even."""
    scale = start_scale * (end_scale / start_scale) ** t
    x = start_center[0] + (end_center[0] - start_center[0]) * t
    y = start_center[1] + (end_center[1] - start_center[1]) * t
    return scale, x, y


def default_window_size(available_width, available_height):
    """Width and height of the first window's contents: 4:3, as tall as the screen's usable
    area allows (leaving room for the title bar), but no wider than that area."""
    height = available_height - WINDOW_FRAME_HEIGHT
    width = height * 4 // 3
    if width > available_width:
        width = available_width
        height = width * 3 // 4
    return width, height


def anchored_center(
        low,
        high,
        half,
        where):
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
