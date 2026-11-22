"""The hint shown in the instructions section while no tool is running: what can be done next, by what the document
already has. No Qt."""
from __future__ import annotations

from .. import strings as STR
from ..core import grid_rules as rules
from ..core.document import Document
from ..core.operating_params import rk_too_small


def idle_hint(doc: Document, image_open: bool) -> str:
    """What to do next. The order of the later steps is not fixed (grid tangents and the operating point can come in
    either order), so the hint follows what exists, not a stage."""
    if not image_open:
        return STR.HINT_NO_FILE

    if doc.axes is None:
        return STR.HINT_NO_AXES

    if doc.load_line is None:
        return STR.HINT_AXES_LIMITED if doc.limits else STR.HINT_AXES  # (no need to suggest limits once there is one)

    if not rules.grid_ordered(doc.load_line.grid_tangents):
        return STR.GRID_ORDER_HINT  # (an edited grid voltage broke the order: nothing is calculated)

    if rules.operating_misplaced(doc.load_line):
        return STR.GRID_REQUIREMENT  # (the operating point is not between two grid voltage tangents)

    line = doc.load_line
    if line.has_cathode_resistor():  # (the operating point is calculated from the tangents)
        if line.operating_V() is not None:
            return STR.HINT_LOAD_LINE_RK_DONE

        return STR.HINT_LOAD_LINE_RK_SMALL if rk_too_small(line) else STR.HINT_LOAD_LINE_RK_BAND

    return STR.HINT_LOAD_LINE
