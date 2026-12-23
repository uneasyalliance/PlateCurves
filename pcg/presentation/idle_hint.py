#
#  idle_hint.py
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

"""The hint shown in the instructions section while no tool is running: what can be done next, by what the document
already has. No Qt."""
from __future__ import annotations

from .. import strings as STR
from ..core import grid_rules as rules
from ..core.document import Document
from ..core.operating_params import rk_too_small
from .graph_data import distortion_possible


# Everything idle_hint can return (the instructions section is made tall enough for the longest)
IDLE_HINTS = [
        STR.HINT_NO_FILE,
        STR.HINT_NO_AXES,
        STR.HINT_AXES,
        STR.HINT_AXES_LIMITED,
        STR.HINT_LOAD_LINE,
        STR.HINT_LOAD_LINE_RK_BAND,
        STR.HINT_LOAD_LINE_RK_SMALL,
        STR.HINT_LOAD_LINE_RK_DONE,  # RI#28: empty, so it never sizes the section; listed for completeness
        STR.HINT_AC_TANGENTS,
        STR.HINT_DISTORTION_LEVEL,
        STR.GRID_UNORDERED.format(lines=STR.GRID_LINES_BOTH),
        STR.GRID_REQUIREMENT]


def _level_hint(doc: Document, usual: str) -> str:
    """The hint to set the distortion test level once the distortion can be estimated and there is no level yet,
    else the usual one."""
    if doc.distortion_level is None and distortion_possible(doc):
        return STR.HINT_DISTORTION_LEVEL

    return usual


def idle_hint(doc: Document, image_open: bool) -> str:
    """What to do next. The order of the later steps is not fixed (grid tangents and the operating point can come in
    either order), so the hint follows what exists, not a stage."""
    if not image_open:
        return STR.HINT_NO_FILE

    if doc.axes is None:
        return STR.HINT_NO_AXES

    if doc.load_line is None:
        return STR.HINT_AXES_LIMITED if doc.electrical_limits else STR.HINT_AXES  # (no need to suggest limits once there is one)

    unordered = rules.unordered_lines(doc.load_line)
    if unordered is not None:
        return STR.GRID_UNORDERED.format(lines=unordered)  # (an edited grid voltage broke the order on that line)

    if rules.operating_misplaced(doc.load_line):
        return STR.GRID_REQUIREMENT  # (the operating point is not between two grid voltage tangents)

    line = doc.load_line
    if line.ac_load_line is not None and not line.ac_load_line.tangents.points:
        return STR.HINT_AC_TANGENTS  # (the swing limits are found on the AC load line's tangents)

    if line.has_cathode_resistor():  # (the operating point is calculated from the tangents)
        if line.operating_V() is not None:
            return _level_hint(doc=doc, usual=STR.HINT_LOAD_LINE_RK_DONE)

        return STR.HINT_LOAD_LINE_RK_SMALL if rk_too_small(line) else STR.HINT_LOAD_LINE_RK_BAND

    return _level_hint(doc=doc, usual=STR.HINT_LOAD_LINE)
