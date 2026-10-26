"""Tests of the grid tangents of a load line: the rules (grid_rules), the tick and label geometry
(grid_geometry), the data and file format (load_line_model, file_validation), and the commands that show the labels
and remove the points (load_line_tool). No Qt is needed except for the tool's fake host."""
import math
import types
from dataclasses import replace

from qt_stubs import FakeImage  # noqa: F401  (installs the fake PySide6 for the tool)

from helpers import Checks

import pcg.grid_geometry as geometry
import pcg.grid_rules as rules
from pcg import STR
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.file_validation import validate_document
from pcg.filekinds import GRAPH_FILE
from pcg.load_line_model import GridTangent, LoadLine
from pcg.load_line_tool import LoadLineTool

check = Checks()
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)


def point(grid_V, plate_V):
    """A grid tangent on the resistor line Ra = 2 k, B+ = 300 V (current = (300 - V) / 2)."""
    return GridTangent(grid_V=grid_V, plate_V=plate_V, slope_mA_per_V=0.25)


points = [point(0.0, 50.0), point(-2.0, 100.0), point(-4.0, 150.0)]

# ---- rules: where a point goes, and what it may be
check(rules.insert_index(points, 10.0) == 0 and rules.insert_index(points, 120.0) == 2, "insert_index")
check(rules.insert_index(points, 400.0) == 3 and rules.insert_index([], 5.0) == 0, "insert_index ends")
check(rules.insert_index(points, 100.0, skip=1) == 1, "skip leaves the point out")
check(rules.allowed_range(points, 120.0) == (-2.0, -4.0), "range between")
check(rules.allowed_range(points, 10.0) == (None, 0.0), "range before the first")
check(rules.allowed_range(points, 400.0) == (-4.0, None), "range after the last")
check(rules.allowed_range([], 5.0) == (None, None), "no points, no limit")
check(rules.allowed_range(points, 100.0, skip=1) == (0.0, -4.0), "range of a point being moved")
check(rules.grid_problem(points, 120.0, -3.0) is None, "inside the range")
check(rules.grid_problem(points, 120.0, -2.0) == STR.GRID_RANGE_BETWEEN.format(above=STR.volts(-2.0),
        below=STR.volts(-4.0)),
        "equal to the upper limit")
check(rules.grid_problem(points, 120.0, -4.0) == STR.GRID_RANGE_BETWEEN.format(above=STR.volts(-2.0),
        below=STR.volts(-4.0)),
        "equal to the lower limit")
check(rules.grid_problem(points, 120.0, 1.0) == STR.GRID_RANGE_BETWEEN.format(above=STR.volts(-2.0),
        below=STR.volts(-4.0)),
        "above the range")
check(rules.grid_problem(points, 10.0, -1.0) == STR.GRID_RANGE_ABOVE.format(below=STR.volts(0.0)),
        "before the first, too low")
check(rules.grid_problem(points, 10.0, 1.5) is None, "before the first, ok")
check(rules.grid_problem(points, 400.0, -4.0) == STR.GRID_RANGE_BELOW.format(above=STR.volts(-4.0)),
        "after the last, too high")
check(rules.grid_problem(points, 400.0, -9.0) is None, "after the last, ok")
check(rules.grid_problem([], 5.0, 7.0) is None, "the first point can be anything")
check(rules.same_place(points, 100.0) and not rules.same_place(points, 100.5), "same_place")
check(not rules.same_place(points, 100.0, skip=1), "a point does not collide with itself")
check(rules.suggested_grid_V(points[:1]) is None and rules.suggested_grid_V(points) == -6.0, "suggested value")
added = rules.with_point(points, point(-1.0, 75.0))
check([p.grid_V for p in added] == [0.0, -1.0, -2.0, -4.0], "with_point puts it in its place")
check(len(points) == 3, "with_point leaves the list alone")
check(not rules.can_finish(0) and not rules.can_finish(1) and rules.can_finish(2), "Done needs 2 points")
check(rules.operating_between(points, 50.0) and rules.operating_between(points, 150.0), "on a point counts")
check(rules.operating_between(points, 100.0) and not rules.operating_between(points, 49.9), "inside the range")
check(not rules.operating_between(points, 150.1) and not rules.operating_between(points[:1], 50.0), "outside / one")
misplaced = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
check(not rules.operating_misplaced(misplaced), "no tangents, no operating point")
misplaced.operating_point_plate_V = 10.0
check(not rules.operating_misplaced(misplaced), "an operating point alone is fine")
misplaced.grid_tangents = list(points)
check(rules.operating_misplaced(misplaced), "outside the tangents")
misplaced.operating_point_plate_V = 120.0
check(not rules.operating_misplaced(misplaced), "between")
misplaced.grid_tangents = points[:1]
check(rules.operating_misplaced(misplaced), "one tangent is not enough")
misplaced.operating_point_plate_V = None
check(not rules.operating_misplaced(misplaced), "no operating point: nothing to place")
check(rules.order_problem(points) is None and rules.order_problem([]) is None, "a good list")
check(rules.order_problem([points[1], points[0]]) is not None, "plate voltages must increase")
check(rules.order_problem([points[0], replace(points[1], grid_V=0.0)]) is not None, "grid voltages must decrease")
check(rules.order_problem([points[0], replace(points[1], plate_V=50.0)]) is not None, "same place")

# ---- geometry: which end of a tangent is up, and how the label is turned
# (an axes frame with equal scales and no tilt: 1 mA per V on the screen is 45 degrees, y pointing down)
square = AC(ox=0, oy=100, angle=0, x_len=100, y_len=100, x0=0, y0=0, x1=100, y1=100)
for slope, outward, tilt, ends in (
        (0.0, (1.0, 0.0), 0.0, False),  # level: its right-hand end, level text
        (1.0, (math.sqrt(0.5), -math.sqrt(0.5)), 45.0, False),  # rising to the right: up and right
        (-1.0, (-math.sqrt(0.5), -math.sqrt(0.5)), -45.0, True),  # falling: the up end is on the left, text ends there
        (10.0, (math.sin(math.atan(1 / 10)), -math.cos(math.atan(1 / 10))), math.degrees(math.atan(10)), False)):
    got = geometry.tangent_direction(square, slope)
    check(all(abs(a - b) < 1e-9 for a, b in zip(got, outward)), f"tangent_direction({slope}) = {got}")
    got_tilt, got_ends = geometry.label_style(got)
    expected_tilt = max(-geometry.MAX_LABEL_TILT, min(geometry.MAX_LABEL_TILT, tilt))
    check(abs(got_tilt - expected_tilt) < 1e-9 and got_ends is ends, f"label_style{outward} = {(got_tilt, got_ends)}")

check(geometry.tangent_length(1000.0) == 80.0 and geometry.tangent_length(450) == 36.0, "8% of the image height")

# ---- data: saved and read back
line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
check("grid_tangents" not in line.to_dict() and "grid_labels_shown" not in line.to_dict(), "no points, nothing")
line.grid_tangents = list(points)
line.grid_labels_shown = True
saved = line.to_dict()
check(saved["grid_tangents"][1] == {"grid_V": -2.0, "plate_V": 100.0, "slope_mA_per_V": 0.25}, "saved form")
check(saved["grid_labels_shown"] is True, "saved flag")
again = LoadLine.from_dict(saved)
check(again.grid_tangents == points and again.grid_labels_shown is True, "read back")
del saved["grid_labels_shown"]
check(LoadLine.from_dict(saved).grid_labels_shown is True, "flag defaults to shown")
saved["grid_labels_shown"] = False
check(LoadLine.from_dict(saved).grid_labels_shown is False, "a saved 'hidden' is respected")
check(LoadLine.resistor(ra_kohm=1.0, b_plus_v=2.0).grid_tangents == [], "a new line has none")
check(LoadLine.resistor(1.0, 2.0).grid_tangents is not LoadLine.resistor(1.0, 2.0).grid_tangents, "own list")

# ---- the tangent slope: always there, saved with the point
check(points[0].to_dict() == {"grid_V": 0.0, "plate_V": 50.0, "slope_mA_per_V": 0.25}, "the point's saved form")
sloped = replace(points[1], slope_mA_per_V=0.35)
check(sloped.to_dict()["slope_mA_per_V"] == 0.35, "slope saved")
check(GridTangent.from_dict(sloped.to_dict()) == sloped, "slope round trip")
check(sloped != points[1] and GridTangent(-2.0, 100.0, 0.25) == points[1], "the slope is part of the value")
line_with_slope = LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)
line_with_slope.grid_tangents = [points[0], sloped, points[2]]
check(LoadLine.from_dict(line_with_slope.to_dict()).grid_tangents == [points[0], sloped, points[2]], "line round trip")

# ---- the file: validation
doc = Document(image_path="/x.png", image_sha256="ab", axes=cal, load_line=line)
data = doc.to_dict(GRAPH_FILE)
check(validate_document(data, GRAPH_FILE) == [], f"valid: {validate_document(data, GRAPH_FILE)}")
check(Document.from_dict(data, GRAPH_FILE, "/a/b.pcg").load_line.grid_tangents == points, "document round trip")


def problems_after(change):
    copy = Document(image_path="/x.png", image_sha256="ab", axes=cal, load_line=LoadLine.from_dict(line.to_dict()))
    changed = copy.to_dict(GRAPH_FILE)
    change(changed["load_line"])
    return validate_document(changed, GRAPH_FILE)


def has(problems, text):
    return any(text in p for p in problems)


check(problems_after(lambda l: l.update(grid_tangents=[])) == [], "an empty list is fine")
check(problems_after(lambda l: l.update(grid_tangents=None)) == [], "null is none")
check(has(problems_after(lambda l: l.update(grid_tangents="x")), "must be a list"), "not a list")
check(has(problems_after(lambda l: l["grid_tangents"].append(5)), "must be an object"), "not an object")
check(has(problems_after(lambda l: l["grid_tangents"][0].pop("grid_V")), STR.FILE_MISSING_TOP.format(items="grid_V")),
        "missing field")
check(has(problems_after(lambda l: l["grid_tangents"][0].update(extra=1)), "unexpected data: extra"), "extra field")
check(has(problems_after(lambda l: l["grid_tangents"][1].update(grid_V="x")), "must be numbers: grid_V"), "bad number")
check(has(problems_after(lambda l: l.update(grid_labels_shown=1)),
        STR.FILE_NOT_TRUE_FALSE.format(label="grid_labels_shown")), "flag")


def slope_problems(value):
    return problems_after(lambda l: l["grid_tangents"][1].update(slope_mA_per_V=value))


check(slope_problems(0.4) == [], "a slope is fine")
check(has(slope_problems(None), "must be numbers: slope_mA_per_V"), "a null slope")
check(has(problems_after(lambda l: l["grid_tangents"][1].pop("slope_mA_per_V")),
        STR.FILE_MISSING_TOP.format(items="slope")), "no slope")
check(has(slope_problems("x"), "must be numbers: slope_mA_per_V"), "bad slope")
check(has(slope_problems(float("inf")), "finite"), "infinite slope")
check(has(slope_problems(float("nan")), "finite"), "nan slope")
check(has(problems_after(lambda l: l["grid_tangents"][1].update(plate_V=400.0)), "not on the load"), "off the line")
check(has(problems_after(lambda l: l["grid_tangents"][1].update(grid_V=1.0)), "grid voltages must decrease"), "rising")
check(has(problems_after(lambda l: l["grid_tangents"].reverse()), "plate voltages must increase"), "reversed")
check(has(problems_after(lambda l: l["grid_tangents"].append(dict(l["grid_tangents"][2]))), "increase"), "same place")

# ---- the commands: show or hide the labels, remove the points
status = []
host = types.SimpleNamespace(
    doc=Document(axes=cal, load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_v=300.0)),
    commit=lambda message=None: status.append(message))
tool = LoadLineTool(host)
tool.toggle_grid_labels()
tool.remove_grid_tangents()
check(status == [] and host.doc.load_line.grid_labels_shown is True, "nothing to do without points")
host.doc.load_line.grid_tangents = list(points)
tool.toggle_grid_labels()
check(host.doc.load_line.grid_labels_shown is False and status[-1] == STR.GRID_MSG_LABELS_HIDDEN, "hidden")
tool.toggle_grid_labels()
check(host.doc.load_line.grid_labels_shown is True and status[-1] == STR.GRID_MSG_LABELS_SHOWN, "shown")
tool.toggle_grid_labels()
tool.remove_grid_tangents()
check(host.doc.load_line.grid_tangents == [] and host.doc.load_line.grid_labels_shown is True, "removed: default again")
check(status[-1] == STR.GRID_MSG_REMOVED, "removed message")
host.doc.load_line = None
tool.toggle_grid_labels()
tool.remove_grid_tangents()  # no load line: nothing happens
check(len(status) == 4, "no load line, no commands")

check.finish()
