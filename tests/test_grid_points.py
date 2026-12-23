#
#  test_grid_points.py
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

"""Tests of the grid tangents of a load line: the rules (grid_rules), the tick and label geometry
(grid_geometry), the data and file format (load_line_model, file_validation), and the commands that show the labels
and remove the points (load_line_tool). No Qt is needed except for the tool's fake host."""
import math
import types
from dataclasses import replace

from qt_stubs import FakeImage  # noqa: F401  (installs the fake PySide6 for the tool)

from helpers import Checks

import pcg.calc.grid_geometry as geometry
import pcg.core.grid_rules as rules
from pcg.core.aliases import ImagePoint
from pcg.core.tangent_set import TangentSet
from pcg.core.graph_type import GraphType
from pcg import strings as STR
from pcg.core.ac_load_line import AcLoadLine
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.core.file_validation import validate_document
from pcg.core.filekinds import GRAPH_FILE
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.ui.tools.load_line_tool import LoadLineTool

check = Checks()
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


def point(grid_V, plate_V):
    """A grid tangent on the resistor line Ra = 2 k, B+ = 300 V (current = (300 - V) / 2)."""
    return GridTangent(grid_V=grid_V, plate_V=plate_V, slope_mA_per_V=0.25)


def has(problems, text):
    return any(text in p for p in problems)


####################################################################################################
##  GRID TANGENTS  >  Rules, data, file
####################################################################################################
def test_rules():
    points = [point(0.0, 50.0), point(-2.0, 100.0), point(-4.0, 150.0)]

    # ---- rules: where a point goes, and what it may be
    check(rules.insert_index(points, 10.0) == 0 and rules.insert_index(points, 120.0) == 2, "insert_index")
    check(rules.insert_index(points, 400.0) == 3 and rules.insert_index([], 5.0) == 0, "insert_index ends")
    check(rules.insert_index(points, 100.0, skip=1) == 1, "skip leaves the point out")
    check(rules._allowed_range(points, 120.0) == (-2.0, -4.0), "range between")
    check(rules._allowed_range(points, 10.0) == (None, 0.0), "range before the first")
    check(rules._allowed_range(points, 400.0) == (-4.0, None), "range after the last")
    check(rules._allowed_range([], 5.0) == (None, None), "no points, no limit")
    check(rules._allowed_range(points, 100.0, skip=1) == (0.0, -4.0), "range of a point being moved")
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
    added = rules.with_tangent(points, point(-1.0, 75.0))
    check([p.grid_V for p in added] == [0.0, -1.0, -2.0, -4.0], "with_tangent puts it in its place")
    check(len(points) == 3, "with_tangent leaves the list alone")
    check(not rules.can_finish(0) and rules.can_finish(1) and rules.can_finish(2), "Done needs a point")
    check(rules.operating_between(points, 50.0) and rules.operating_between(points, 150.0), "on a point counts")
    check(rules.operating_between(points, 100.0) and not rules.operating_between(points, 49.9), "inside the range")
    check(not rules.operating_between(points, 150.1) and not rules.operating_between(points[:1], 50.0), "outside / one")
    misplaced = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    check(not rules.operating_misplaced(misplaced), "no tangents, no operating point")
    misplaced.operating_point_plate_V = 10.0
    check(not rules.operating_misplaced(misplaced), "an operating point alone is fine")
    misplaced.tangents.marked = list(points)
    check(rules.operating_misplaced(misplaced), "outside the tangents")
    misplaced.operating_point_plate_V = 120.0
    check(not rules.operating_misplaced(misplaced), "between")
    misplaced.tangents.marked = points[:1]
    check(rules.operating_misplaced(misplaced), "one tangent is not enough")
    misplaced.operating_point_plate_V = None
    check(not rules.operating_misplaced(misplaced), "no operating point: nothing to place")
    check(rules.plate_order_problem(points) is None and rules.grid_order_problem(points) is None, "a good list")
    check(rules.plate_order_problem([points[1], points[0]]) is not None, "plate voltages must increase")
    check(rules.grid_order_problem([points[0], replace(points[1], grid_V=0.0)]) is not None, "grid voltages must decrease")
    check(rules.plate_order_problem([points[0], replace(points[1], plate_V=50.0)]) is not None, "same place")


def test_saved_and_read_back():
    points = [point(0.0, 50.0), point(-2.0, 100.0), point(-4.0, 150.0)]

    # ---- data: saved and read back
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    check("grid_tangents" not in line.to_dict() and "grid_labels_visible" not in line.to_dict(), "no points, nothing")
    line.tangents.marked = list(points)
    line.tangents.labels_visible = False
    saved = line.to_dict()
    check(saved["grid_tangents"][1] == {"grid_V": -2.0, "plate_V": 100.0, "slope_mA_per_V": 0.25}, "saved form")
    check(saved["grid_labels_visible"] is False, "saved flag")
    again = LoadLine.from_dict(saved)
    check(again.tangents.marked == points and again.tangents.labels_visible is False, "read back")
    del saved["grid_labels_visible"]
    check(LoadLine.from_dict(saved).tangents.labels_visible is True, "flag defaults to shown")
    saved["grid_labels_visible"] = False
    check(LoadLine.from_dict(saved).tangents.labels_visible is False, "a saved 'hidden' is respected")
    check(LoadLine.resistor(ra_kohm=1.0, b_plus_V=2.0).tangents.marked == [], "a new line has none")
    check(LoadLine.resistor(1.0, 2.0).tangents.marked is not LoadLine.resistor(1.0, 2.0).tangents.marked, "own list")

    # ---- the tangent slope: always there, saved with the point
    check(points[0].to_dict() == {"grid_V": 0.0, "plate_V": 50.0, "slope_mA_per_V": 0.25}, "the point's saved form")
    sloped = replace(points[1], slope_mA_per_V=0.35)
    check(sloped.to_dict()["slope_mA_per_V"] == 0.35, "slope saved")
    check(GridTangent.from_dict(sloped.to_dict()) == sloped, "slope round trip")
    check(sloped != points[1] and GridTangent(-2.0, 100.0, 0.25) == points[1], "the slope is part of the value")
    line_with_slope = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    line_with_slope.tangents.marked = [points[0], sloped, points[2]]
    check(LoadLine.from_dict(line_with_slope.to_dict()).tangents.marked == [points[0], sloped, points[2]], "line round trip")

    # ---- the file: validation
    doc = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=cal, load_line=line)
    data = doc.to_dict(GRAPH_FILE)
    check(validate_document(data, GRAPH_FILE) == [], f"valid: {validate_document(data, GRAPH_FILE)}")
    check(Document.from_dict(data, GRAPH_FILE, "/a/b.pcg").load_line.tangents.marked == points, "document round trip")

    def problems_after(change):
        copy = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE,
            axes=cal, load_line=LoadLine.from_dict(line.to_dict()))
        changed = copy.to_dict(GRAPH_FILE)
        change(changed["load_line"])
        return validate_document(changed, GRAPH_FILE)

    check(problems_after(lambda l: l.update(grid_tangents=[])) == [], "an empty list is fine")
    check(problems_after(lambda l: l.update(grid_tangents=None)) == [], "null is none")
    check(has(problems_after(lambda l: l.update(grid_tangents="x")), "must be a list"), "not a list")
    check(has(problems_after(lambda l: l["grid_tangents"].append(5)), "must be an object"), "not an object")
    check(has(problems_after(lambda l: l["grid_tangents"][0].pop("grid_V")), STR.FILE_MISSING_TOP.format(items="grid_V")),
            "missing field")
    check(has(problems_after(lambda l: l["grid_tangents"][0].update(extra=1)), "unexpected data: extra"), "extra field")
    check(has(problems_after(lambda l: l["grid_tangents"][1].update(grid_V="x")), "must be finite numbers: grid_V"), "bad number")
    check(has(problems_after(lambda l: l.update(grid_labels_visible=1)),
            STR.FILE_NOT_TRUE_FALSE.format(label=STR.FILE_LOAD_LINE_FIELD.format(key="grid_labels_visible"))), "flag")

    def slope_problems(value):
        return problems_after(lambda l: l["grid_tangents"][1].update(slope_mA_per_V=value))

    check(slope_problems(0.4) == [], "a slope is fine")
    check(has(slope_problems(None), "must be finite numbers: slope_mA_per_V"), "a null slope")
    check(has(problems_after(lambda l: l["grid_tangents"][1].pop("slope_mA_per_V")),
            STR.FILE_MISSING_TOP.format(items="slope")), "no slope")
    check(has(slope_problems("x"), "must be finite numbers: slope_mA_per_V"), "bad slope")
    check(has(slope_problems(float("inf")), "finite"), "infinite slope")
    check(has(slope_problems(float("nan")), "finite"), "nan slope")
    check(has(problems_after(lambda l: l["grid_tangents"][1].update(plate_V=400.0)), "not on the load"), "off the line")
    check(problems_after(lambda l: l["grid_tangents"][1].update(grid_V=1.0)) == [], "rising grid voltages are allowed")
    check(has(problems_after(lambda l: l["grid_tangents"].reverse()), "plate voltages must increase"), "reversed")
    check(has(problems_after(lambda l: l["grid_tangents"].append(dict(l["grid_tangents"][2]))), "increase"), "same place")


def test_tangents_are_by_plate_voltage():
    # ---------------------------------------------------------------- the tangents are by plate voltage; their grid order
    ordered_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    ordered_line.tangents.marked = [point(-2.0, 60.0), point(-4.0, 100.0), point(-6.0, 140.0)]
    check(ordered_line.tangents.ordered() and ordered_line.tangents.calculable() is ordered_line.tangents.marked,
            "in order: the tangents themselves")
    ordered_line.tangents.marked = [point(-2.0, 60.0), point(-1.0, 100.0), point(-6.0, 140.0)]
    check(not ordered_line.tangents.ordered() and ordered_line.tangents.calculable() == [],
            "grid voltages out of order: nothing to calculate from")
    ordered_line.tangents.marked = [point(-2.0, 60.0), point(-2.0, 100.0)]
    check(not ordered_line.tangents.ordered(), "the same grid voltage twice is out of order")
    ac = AcLoadLine(rl_kohm=None, tangents=TangentSet([point(-1.0, 80.0), point(-3.0, 120.0)]))
    check(ac.tangents.ordered() and ac.tangents.calculable() is ac.tangents.marked, "the AC line's, in order")
    ac.tangents.marked = [point(-3.0, 80.0), point(-1.0, 120.0)]
    check(not ac.tangents.ordered() and ac.tangents.calculable() == [], "the AC line's, out of order")
    check(LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0).tangents.ordered(), "no tangents: nothing is out of order")


def test_marking_in_any_order_keeps_the_list():
    # marking in any order keeps the list by plate voltage (the calculations rely on it)
    marked: list[GridTangent] = []
    for plate_V in (140.0, 60.0, 200.0, 100.0, 20.0, 180.0):
        marked = rules.with_tangent(marked, point(-plate_V / 20, plate_V))
        check(rules.plate_order_problem(marked) is None, f"by plate voltage after adding {plate_V}")
    check([p.plate_V for p in marked] == [20.0, 60.0, 100.0, 140.0, 180.0, 200.0], "sorted")
    # an edit of a grid voltage leaves the plate voltages alone
    edited = [*marked[:2], replace(marked[2], grid_V=-0.5), *marked[3:]]
    check(rules.plate_order_problem(edited) is None and not rules.grid_ordered(edited), "edited: plate order kept")


####################################################################################################
##  GRID TANGENTS  >  Gauge: math
####################################################################################################
def test_geometry():
    # ---- geometry: which end of a tangent is up, and how the label is turned
    # (an axes frame with equal scales and no tilt: 1 mA per V on the screen is 45 degrees, y pointing down)
    square = AC(origin=ImagePoint(x=0, y=100), angle_deg=0, x_len_px=100, y_len_px=100, x0_V=0, y0_mA=0, x1_V=100,
            y1_mA=100)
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


####################################################################################################
##  GRID TANGENTS  >  Editing: remove and move
####################################################################################################
def test_commands():
    points = [point(0.0, 50.0), point(-2.0, 100.0), point(-4.0, 150.0)]

    # ---- the commands: remove the points
    status = []
    host = types.SimpleNamespace(
        doc=Document(axes=cal, load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)),
        commit=lambda message=None: status.append(message))
    tool = LoadLineTool(host)
    tool.remove_grid_tangents()
    check(status == [] and host.doc.load_line.tangents.labels_visible is True, "nothing to do without points")
    host.doc.load_line.tangents.marked = list(points)
    host.doc.load_line.tangents.labels_visible = False
    tool.remove_grid_tangents()
    check(host.doc.load_line.tangents.marked == [] and host.doc.load_line.tangents.labels_visible is True,
            "removed: default again")
    check(status[-1] == STR.GRID_MSG_REMOVED, "removed message")
    host.doc.load_line = None
    tool.remove_grid_tangents()  # no load line: nothing happens
    check(len(status) == 1, "no load line, no commands")


test_rules()
test_saved_and_read_back()
test_tangents_are_by_plate_voltage()
test_marking_in_any_order_keeps_the_list()
test_geometry()
test_commands()
check.finish()
