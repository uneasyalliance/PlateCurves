"""The hint shown in the instructions section while no tool is running: what can be done next, by what the document
already has. No Qt."""
from __future__ import annotations

from . import STR, grid_rules as rules
from .document import Document


def idle_hint(doc: Document, image_open: bool) -> str:
    """What to do next. The order of the later steps is not fixed (grid tangents and the operating point can come in
    either order), so the hint follows what exists, not a stage."""
    if not image_open:
        return STR.HINT_NO_FILE

    if doc.axes is None:
        return STR.HINT_NO_AXES

    if doc.load_line is None:
        return STR.HINT_AXES

    if rules.operating_misplaced(doc.load_line):
        return STR.GRID_REQUIREMENT  # (the operating point is not between two grid voltage tangents)

    if doc.load_line.has_cathode_resistor():
        return STR.HINT_LOAD_LINE_RK  # (the operating point is calculated from the tangents)

    return STR.HINT_LOAD_LINE
