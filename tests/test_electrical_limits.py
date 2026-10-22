"""Tests of the electrical limits (pcg/electrical_limits.py): the table, the off-the-graph check, and how
the limits are saved, loaded and validated. No Qt."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg.axis_calibration import AxisCalibration as AC  # noqa: E402
from pcg.document import Document  # noqa: E402
from pcg.electrical_limits import CURRENT, ELECTRICAL_LIMITS, POWER, VOLTAGE  # noqa: E402
from pcg.file_validation import validate_document  # noqa: E402
from pcg.filekinds import GRAPH_FILE, TEMPLATE_FILE  # noqa: E402

assert "PySide6" not in sys.modules

# ---------------------------------------------------------------- the table
assert [limit.key for limit in ELECTRICAL_LIMITS] == ["power", "voltage", "current"]
assert [(limit.define_text, limit.remove_text) for limit in ELECTRICAL_LIMITS] == [
    ("Define max power", "Remove max power"), ("Define max voltage", "Remove max voltage"),
    ("Define max current", "Remove max current")]
assert [(limit.show_text, limit.hide_text) for limit in ELECTRICAL_LIMITS] == [
    ("Show max power curve", "Hide max power curve"), ("Show max voltage line", "Hide max voltage line"),
    ("Show max current line", "Hide max current line")]
assert [limit.description for limit in ELECTRICAL_LIMITS] == ["Max power curve", "Max voltage line", "Max current line"]

doc = Document()
for limit in ELECTRICAL_LIMITS:
    assert limit.value(doc) is None and limit.visible(doc)
    limit.define(doc, 5.0)
    limit.toggle_visible(doc)
    assert limit.value(doc) == 5.0 and not limit.visible(doc)
    limit.define(doc, 7.0)  # replaces the value and shows the limit again
    assert limit.value(doc) == 7.0 and limit.visible(doc)
    limit.toggle_visible(doc)
    limit.remove(doc)
    assert limit.value(doc) is None and limit.visible(doc)
print("table: ok")

# ---------------------------------------------------------------- completely off the graph?
a = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)
assert VOLTAGE.problem(a, 0.0) is None and VOLTAGE.problem(a, 400.0) is None and VOLTAGE.problem(a, 200.0) is None
assert "off the graph" in VOLTAGE.problem(a, 400.5) and "0 to 400 V" in VOLTAGE.problem(a, -1.0)
assert CURRENT.problem(a, 100.0) is None and "0 to 100 mA" in CURRENT.problem(a, 100.5)
assert POWER.problem(a, 40.0) is None and POWER.problem(a, 0.5) is None  # 40 W just touches the top right corner
assert "power curve" in POWER.problem(a, 40.5)
assert VOLTAGE.problem(AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=100, y0=0, x1=400, y1=100), 50.0)
reversed_axes = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=400, y0=100, x1=0, y1=0)  # the range is the same
assert VOLTAGE.problem(reversed_axes, 200.0) is None and CURRENT.problem(reversed_axes, 50.0) is None
# the curve falls as the voltage rises, so with a plot that starts above 0 V and above 0 mA it can pass below it
raised = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=100, y0=20, x1=400, y1=100)
assert POWER.problem(raised, 1.0)  # 10 mA at 100 V, below the bottom edge (20 mA)
assert POWER.problem(raised, 2.0) is None  # 20 mA at 100 V, on the bottom edge
assert POWER.problem(raised, 40.0) is None  # passes through the plot
assert POWER.problem(raised, 41.0)  # 102.5 mA even at 400 V: above the top
negative = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=-100, y0=0, x1=-10, y1=100)
assert POWER.problem(negative, 5.0)  # no positive voltage on the plot
print("off the graph: ok")

# ---------------------------------------------------------------- files
d = Document(
    image_path="g.png", image_sha256="x", axes=a, power_watts=2.0, power_visible=False, max_voltage=250.0,
    max_current=60.0, current_visible=False)
for kind in (TEMPLATE_FILE, GRAPH_FILE):
    data = d.to_dict(kind)
    assert data["max_power_watts"] == 2.0 and data["power_visible"] is False
    assert data["max_voltage_v"] == 250.0 and data["voltage_visible"] is True
    assert data["max_current_ma"] == 60.0 and data["current_visible"] is False
    assert validate_document(data, kind) == []
    back = Document.from_dict(data, kind, "/x/file")
    for limit in ELECTRICAL_LIMITS:
        assert (limit.value(back), limit.visible(back)) == (limit.value(d), limit.visible(d)), limit.key
old = {k: v for k, v in d.to_dict(TEMPLATE_FILE).items() if "voltage" not in k and "current" not in k}
assert validate_document(old, TEMPLATE_FILE) == []  # files from before the new limits still load
back = Document.from_dict(old, TEMPLATE_FILE, "/x/t.pcg_tmpl")
assert back.max_voltage is None and back.max_current is None and back.power_watts == 2.0
for key, bad in (("max_voltage_v", "5"), ("max_current_ma", True), ("voltage_visible", 1), ("current_visible", "no")):
    data = d.to_dict(TEMPLATE_FILE)
    data[key] = bad
    problems = validate_document(data, TEMPLATE_FILE)
    assert len(problems) == 1 and key in problems[0], (key, problems)
print("files: ok")
print("ALL OK")
