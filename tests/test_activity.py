#
#  test_activity.py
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

"""Table test of what may be done (pcg/core/activity.py): the document's facts and what is underway give
`AllowedOperations`. No Qt."""

from helpers import Checks
from pcg import strings as STR
from pcg.core.aliases import ImagePoint
from pcg.core.activity import Activity, AllowedOperations, allowed_operations
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine

check = Checks()
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


def allowed(axes=None, load_line=None, image_open=True, activity=Activity.IDLE) -> AllowedOperations:
    return allowed_operations(Document(axes=axes, load_line=load_line), image_open=image_open, activity=activity)


NOTHING = AllowedOperations(
        save=False, close=False, define_axes=False,
        axis_points_lock_reason=None,
        draw_load_line=False, load_line_commands=False, context_menu=False)


####################################################################################################
##  APPLICATION SHELL  >  Modes and what is allowed
####################################################################################################
def test_allowed_operations():
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    gridded = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    gridded.tangents.points = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.25)]

    # no file open: nothing (opening is not among these operations)
    check(allowed(image_open=False) == NOTHING, "no file")

    # an image, no axes: define them, close; nothing that needs axes
    a = allowed()
    check(a.close and a.define_axes and a.context_menu, "image: close, define, right-click")
    check(not (a.save or a.draw_load_line or a.load_line_commands), "image: rest")

    # axes only
    a = allowed(axes=cal)
    check(a.save and a.draw_load_line and a.close, "axes: the graph is editable")
    check(not a.define_axes and not a.load_line_commands and a.axis_points_lock_reason is None, "axes: no load line yet")

    # a load line
    a = allowed(axes=cal, load_line=line)
    check(a.load_line_commands and a.axis_points_lock_reason is None, "load line, no tangents")

    # grid voltage tangents lock the axis points, and say why
    a = allowed(axes=cal, load_line=gridded)
    check(a.axis_points_lock_reason == STR.AXES_LOCKED_BY_TANGENTS, "tangents lock the axes")
    check(a.save and a.load_line_commands and not a.draw_load_line, "tangents: the rest is allowed, no second line")

    # anything underway: nothing but the activity's own work
    for activity in (Activity.PICKING_AXES, Activity.CHOOSING_OPERATING_POINT, Activity.GRID_SESSION):
        for doc_line in (None, line, gridded):
            a = allowed(axes=cal, load_line=doc_line, activity=activity)
            check(a == NOTHING, f"{activity} with {doc_line}: nothing else is allowed")
    a = allowed(activity=Activity.PICKING_AXES)  # defining the axes
    check(a == NOTHING, "picking the axes of a fresh image")


test_allowed_operations()
check.finish()
