#
#  test_electrical_limits.py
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

"""Tests of the electrical limits (pcg/core/electrical_limits.py): the table, the off-the-graph check, and how
the limits are saved, loaded and validated. No Qt."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from helpers import limits, limit_text  # noqa: E402
from pcg.core.aliases import ImagePoint, ImageVector
from pcg.core.graph_type import GraphType
from pcg import strings as STR  # noqa: E402
from pcg.core.axis_calibration import AxisCalibration as AC  # noqa: E402
from pcg.core.display import Background, LabelSettings, LabeledElementVisibility
from pcg.core.document import Document  # noqa: E402
from pcg.core.electrical_limits import CURRENT, ELECTRICAL_LIMITS, POWER, VOLTAGE, DefinedLimit  # noqa: E402
from pcg.core.file_validation import validate_document  # noqa: E402
from pcg.core.filekinds import GRAPH_FILE, TEMPLATE_FILE  # noqa: E402


####################################################################################################
##  ELECTRICAL LIMITS  >  Data and file
####################################################################################################
def test_limit_table():
    a = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)

    # ---------------------------------------------------------------- the table
    assert [limit.key for limit in ELECTRICAL_LIMITS] == ["power", "voltage", "current"]
    assert [limit.remove_text for limit in ELECTRICAL_LIMITS] == [
        limit_text("remove", "power"), limit_text("remove", "voltage"), limit_text("remove", "current")]
    assert [limit.name for limit in ELECTRICAL_LIMITS] == [
        "max plate dissipation", "max plate voltage", "max plate current"]
    assert [limit.description for limit in ELECTRICAL_LIMITS] == [
        "Max plate dissipation curve", "Max plate voltage line", "Max plate current line"]

    doc = Document()
    for limit in ELECTRICAL_LIMITS:
        assert limit.value(doc) is None
        limit.define(doc, 5.0)
        assert limit.value(doc) == 5.0 and doc.electrical_limits[limit.key].visibility is LabeledElementVisibility.SHOWN
        doc.electrical_limits[limit.key] = DefinedLimit(value=5.0, visibility=LabeledElementVisibility.HIDDEN)
        limit.define(doc, 7.0)  # replaces the value and shows the limit again
        assert limit.value(doc) == 7.0 and doc.electrical_limits[limit.key].visibility is LabeledElementVisibility.SHOWN
        limit.remove(doc)
        assert limit.value(doc) is None and limit.key not in doc.electrical_limits
    # redefining a hidden limit shows it, and keeps the moved label's settings
    moved = LabelSettings(offset=ImageVector(5.0, -3.0), background=Background.OPAQUE)
    doc.electrical_limits["power"] = DefinedLimit(value=2.0, visibility=LabeledElementVisibility.HIDDEN, label_settings=moved)
    POWER.define(doc, 3.0)
    assert doc.electrical_limits["power"] == DefinedLimit(value=3.0, visibility=LabeledElementVisibility.SHOWN, label_settings=moved)
    print("table: ok")

    # ---------------------------------------------------------------- files
    d = Document(
        image_path="g.png", image_sha256="x", graph_type=GraphType.TRIODE,
            axes=a, electrical_limits=limits(power=2.0, voltage=250.0, current=60.0,
                                                                    hidden=("power", "current")))
    d.electrical_limits["voltage"] = DefinedLimit(value=250.0, visibility=LabeledElementVisibility.LABEL_HIDDEN, label_settings=moved)
    for kind in (TEMPLATE_FILE, GRAPH_FILE):
        data = d.to_dict(kind)
        assert data["max_power"] == {"value_W": 2.0, "visibility": "hidden",
                                     "label": {"dx_px": 0.0, "dy_px": 0.0, "background": "transparent"}}
        assert data["max_voltage"] == {"value_V": 250.0, "visibility": "label_hidden",
                                       "label": {"dx_px": 5.0, "dy_px": -3.0, "background": "opaque"}}
        assert data["max_current"]["value_mA"] == 60.0 and data["max_current"]["visibility"] == "hidden"
        assert validate_document(data, kind) == []
        back = Document.from_dict(data, kind, "/x/file")
        for limit in ELECTRICAL_LIMITS:
            assert limit.defined(back) == limit.defined(d), limit.key
        assert back.electrical_limits == d.electrical_limits
    old = {k: v for k, v in d.to_dict(TEMPLATE_FILE).items() if "voltage" not in k and "current" not in k}
    assert validate_document(old, TEMPLATE_FILE) == []  # a limit that is left out is not defined
    back = Document.from_dict(old, TEMPLATE_FILE, "/x/t.pcg_tmpl")
    assert list(back.electrical_limits) == ["power"] and back.electrical_limits["power"].value == 2.0
    bare = dict(d.to_dict(TEMPLATE_FILE), max_power={"value_W": 2.0})  # display data may be left out: the defaults apply
    assert validate_document(bare, TEMPLATE_FILE) == []
    assert Document.from_dict(bare, TEMPLATE_FILE, "/x/t.pcg_tmpl").electrical_limits["power"] == DefinedLimit(value=2.0)
    for key, bad, word in (
            ("max_voltage", "5", "object"), ("max_voltage", {"value_V": "5"}, "numbers"), ("max_current", {}, "missing"),
            ("max_current", {"value_mA": 5, "extra": 1}, "unexpected"),
            ("max_power", {"value_W": 5, "visibility": "gone"}, "visibility"),
            ("max_power", {"value_W": 5, "visibility": True}, "visibility"),
            ("max_power", {"value_W": 5, "label": {"dx_px": "1"}}, "numbers"),
            ("max_power", {"value_W": 5, "label": {"background": "red"}}, "background"),
            ("max_power", {"value_W": 5, "label": {"dx_px": float("inf")}}, "finite"),
            ("max_power", {"value_W": 5, "label": 3}, "object")):
        data = d.to_dict(TEMPLATE_FILE)
        data[key] = bad
        problems = validate_document(data, TEMPLATE_FILE)
        assert len(problems) == 1 and key in problems[0] and word in problems[0], (key, bad, problems)
    print("files: ok")


####################################################################################################
##  ELECTRICAL LIMITS  >  Geometry, hit testing, off the graph
####################################################################################################
def test_limits_off_the_graph():
    a = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)

    # ---------------------------------------------------------------- completely off the graph?
    assert VOLTAGE.problem(a, 0.0) is None and VOLTAGE.problem(a, 400.0) is None and VOLTAGE.problem(a, 200.0) is None
    assert "off the graph" in VOLTAGE.problem(a, 400.5)
    assert f"{STR.volts(0)} to {STR.volts(400)}" in VOLTAGE.problem(a, -1.0)
    assert CURRENT.problem(a, 100.0) is None and f"{STR.milliamps(0)} to {STR.milliamps(100)}" in CURRENT.problem(a, 100.5)
    assert POWER.problem(a, 40.0) is None and POWER.problem(a, 0.5) is None  # 40 W just touches the top right corner
    assert STR.LIMIT_POWER_OFF_GRAPH == POWER.problem(a, 40.5)
    assert VOLTAGE.problem(AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=100, y0_mA=0,
            x1_V=400, y1_mA=100), 50.0)
    reversed_axes = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=400, y0_mA=100, x1_V=0,
            y1_mA=0)  # the range is the same
    assert VOLTAGE.problem(reversed_axes, 200.0) is None and CURRENT.problem(reversed_axes, 50.0) is None
    # the curve falls as the voltage rises, so with a plot that starts above 0 V and above 0 mA it can pass below it
    raised = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=100, y0_mA=20, x1_V=400,
            y1_mA=100)
    assert POWER.problem(raised, 1.0)  # 10 mA at 100 V, below the bottom edge (20 mA)
    assert POWER.problem(raised, 2.0) is None  # 20 mA at 100 V, on the bottom edge
    assert POWER.problem(raised, 40.0) is None  # passes through the plot
    assert POWER.problem(raised, 41.0)  # 102.5 mA even at 400 V: above the top
    negative = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=-100, y0_mA=0, x1_V=-10,
            y1_mA=100)
    assert POWER.problem(negative, 5.0)  # no positive voltage on the plot
    print("off the graph: ok")


test_limit_table()
test_limits_off_the_graph()
assert "PySide6" not in sys.modules
print("ALL OK")
