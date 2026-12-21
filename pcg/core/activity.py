#
#  activity.py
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

"""What is underway, and what the user may do at any moment. No Qt.

`Activity` says what the program is busy with: nothing (IDLE), picking axis points, choosing the operating point, a
grid voltage tangent session, or editing the visibility. While anything is underway only that activity's own finish or
cancel, View, Help and Quit work (and panning and zooming). When IDLE, the document decides: what exists (axes, a load
line, grid voltage tangents) says what may be done.

`allowed_operations(doc, image_open, activity)` is the one place the rules live. The menus, the commands, the
right-click menu, the label dragging and the hint for what to do next are all built from its answer, so they cannot
disagree."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum, auto

from .. import strings as STR
from .document import Document


class Activity(Enum):
    IDLE = auto()
    PICKING_AXES = auto()  # defining the axes, or choosing a new place for an axis point
    CHOOSING_OPERATING_POINT = auto()
    GRID_SESSION = auto()  # marking, moving or adding grid voltage tangents
    EDITING_VISIBILITY = auto()  # the visibility popup is open


class GridState(IntEnum):
    """What the grid tangent tool is doing. The three sessions are numbered from 0 because they index the grid tangent
    panel's `PANEL_SETUPS` (in `grid_panel`), in this order; IDLE, which has no panel, comes last."""

    MARKING = 0  # picking the grid tangents one after the other
    ADDING = 1  # waiting for the click that places a grid tangent added from the right-click menu
    ADJUSTING = 2  # waiting for the click that gives a tangent its new place
    IDLE = 3


@dataclass(frozen=True)
class AllowedOperations:
    """Which operations are allowed now."""

    open_files: bool  # Import, Load, Open, Open Recent
    save: bool  # Save, Save As, Save as Template
    close: bool  # File > Close
    define_axes: bool  # the axes do not exist yet
    edit_axis_points: bool  # Edit <point>, Select new <point>
    axis_points_lock_reason: str | None  # why they can't be edited, when grid voltage tangents are the reason
    edit_graph: bool  # show / hide the axes, the electrical limits, the label backgrounds
    draw_load_line: bool
    load_line_commands: bool  # everything about an existing load line: remove it, operating point, grid tangents
    context_menu: bool  # the right-click menus, and moving a label with the mouse


def allowed_operations(doc: Document, image_open: bool, activity: Activity) -> AllowedOperations:
    """The rules, from what the document has and what is underway."""

    idle = image_open and activity is Activity.IDLE
    has_axes = doc.axes is not None
    has_line = doc.load_line is not None
    line = doc.load_line
    has_tangents = (line is not None
                    and (bool(line.grid_tangents)
                         or (line.ac_load is not None
                             and bool(line.ac_load.grid_tangents))))
    editable = idle and has_axes

    return AllowedOperations(
            open_files=activity is Activity.IDLE,
            save=editable,
            close=idle,
            define_axes=idle and not has_axes,
            edit_axis_points=editable and not has_tangents,
            axis_points_lock_reason=STR.AXES_LOCKED_BY_TANGENTS if editable and has_tangents else None,
            edit_graph=editable,
            draw_load_line=editable and not has_line,  # (one load line: remove it to draw another)
            load_line_commands=idle and has_line,
            context_menu=idle)
