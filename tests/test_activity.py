"""Table test of what may be done (pcg/activity.py): the document's facts and what is underway give
`AllowedOperations`. No Qt."""
from dataclasses import replace

from helpers import Checks
from pcg import STR
from pcg.activity import Activity, AllowedOperations, allowed_operations
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.load_line_model import GridTangent, LoadLine

check = Checks()
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
gridded = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
gridded.grid_tangents = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.25)]


def allowed(axes=None, load_line=None, image_open=True, activity=Activity.IDLE) -> AllowedOperations:
    return allowed_operations(Document(axes=axes, load_line=load_line), image_open=image_open, activity=activity)


NOTHING = AllowedOperations(
        open_files=False, save=False, close=False, define_axes=False, edit_axis_points=False,
        axis_points_lock_reason=None,
        edit_graph=False, draw_load_line=False, load_line_commands=False, context_menu=False)

# no file open: only opening
check(allowed(image_open=False) == replace(NOTHING, open_files=True), "no file")

# an image, no axes: define them, close; nothing that needs axes
a = allowed()
check(a.open_files and a.close and a.define_axes and a.context_menu, "image: open, close, define, right-click")
check(not (a.save or a.edit_graph or a.draw_load_line or a.load_line_commands or a.edit_axis_points), "image: rest")

# axes only
a = allowed(axes=cal)
check(a.save and a.edit_graph and a.draw_load_line and a.edit_axis_points and a.close, "axes: the graph is editable")
check(not a.define_axes and not a.load_line_commands and a.axis_points_lock_reason is None, "axes: no load line yet")

# a load line
a = allowed(axes=cal, load_line=line)
check(a.load_line_commands and a.edit_axis_points and a.axis_points_lock_reason is None, "load line, no tangents")

# grid voltage tangents lock the axis points, and say why
a = allowed(axes=cal, load_line=gridded)
check(not a.edit_axis_points and a.axis_points_lock_reason == STR.AXES_LOCKED_BY_TANGENTS, "tangents lock the axes")
check(a.save and a.load_line_commands and a.draw_load_line, "tangents: the rest is allowed")

# anything underway: nothing but the activity's own work
for activity in (Activity.PICKING_AXES, Activity.CHOOSING_OPERATING_POINT, Activity.GRID_SESSION):
    for doc_line in (None, line, gridded):
        a = allowed(axes=cal, load_line=doc_line, activity=activity)
        check(a == NOTHING, f"{activity} with {doc_line}: nothing else is allowed")
a = allowed(activity=Activity.PICKING_AXES)  # defining the axes
check(a == NOTHING, "picking the axes of a fresh image")

check.finish()
