"""How a grid tangent tick and its label are oriented on the screen. No Qt.

A tick crosses the load line at right angles. Its "upper end" is the one that points up the screen (the right-hand one
if the tick is level). The label starts at the upper end and runs outward along the tick, tilted no more than
MAX_LABEL_TILT from level (so a constant current load line, whose ticks are upright, gets text tilted up and to the
right, "north-northeast"). Screen directions are (x, y) with y pointing down."""
from __future__ import annotations

import math

from .aliases import Point

MAX_LABEL_TILT = 67.5  # degrees from level


def tick_direction(line_direction: Point) -> Point:
    """The unit vector from the middle of a tick to its upper end, for a load line running along `line_direction`
    (any length, not zero)."""
    dx, dy = line_direction
    length = math.hypot(dx, dy)
    px, py = -dy / length, dx / length  # at right angles to the line
    if py > 0 or (py == 0 and px < 0):
        px, py = -px, -py  # the end that points up (the right-hand end if level)

    # (-0.0 is made 0.0)
    return px + 0.0, py + 0.0


def label_style(outward: Point) -> tuple[float, bool]:
    """(tilt, ends_at_anchor) for a label at the upper end of a tick that points along `outward`:
    the angle the text is turned counterclockwise as the reader sees it, in degrees (never beyond MAX_LABEL_TILT
    either way, and never upside down), and whether the text ends at the tick (True when the tick leans to the
    left, so the text reads toward it) instead of starting there."""
    ux, uy = outward
    ends_at_anchor = ux < 0
    if ends_at_anchor:
        ux, uy = -ux, -uy  # the text reads from the far end toward the tick (rightward, never upside down)
    tilt = math.degrees(math.atan2(-uy, ux))  # (-90..90]
    return max(-MAX_LABEL_TILT, min(MAX_LABEL_TILT, tilt)), ends_at_anchor
