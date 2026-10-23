"""Tests of the document, the file kinds and file validation (no Qt): the file format, round trips
and the ways a file can be wrong. Also checks that those modules do not import Qt."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg.axis_calibration import AXIS_FIELDS, AxisCalibration as AC  # noqa: E402
from pcg.document import Document  # noqa: E402
from pcg.filekinds import GRAPH_FILE, OPEN_KINDS, TEMPLATE_FILE, kind_for_path  # noqa: E402
from pcg.file_validation import validate_document  # noqa: E402
from pcg.load_line_model import BiasPoint, LoadLine  # noqa: E402

level = AC(ox=50, oy=400, angle=0, x_len=300, y_len=350, x0=0, y0=0, x1=300, y1=50)
tilted = AC(ox=50, oy=400, angle=3.8, x_len=300.67, y_len=337.9, x0=0, y0=0, x1=300, y1=100)

# ---------------------------------------------------------------- the document and its file format
T, G = TEMPLATE_FILE, GRAPH_FILE
assert [kind_for_path(p).key for p in ("a.PCG_TMPL", "x/b.pcg", "c.jpg", "d.png", "e")] == [
    "template", "graph", "image", "image", "image"]
assert [k.shortcut for k in OPEN_KINDS] == ["Ctrl+I", "Ctrl+L", "Ctrl+O"]

mini = lambda f: {"format": f, "version": "0.1", "image_path": "/x.png", "image_sha256": "ab"}
doc = Document(image_path="/x.png", image_sha256="ab", axes=tilted)
data = doc.to_dict(T)
assert list(data["axes"]) == list(AXIS_FIELDS) and validate_document(data, T) == []
assert Document.from_dict(data, T, "/a/b.pcg_tmpl").axes == tilted
old = dict(mini(T.format), axes=dict(ox=10, oy=70, x0=0, y0=0, x1_px=90, x1=400, y1_px=5, y1=100))
problems = validate_document(old, T)  # files from before the tilt-aware axes are invalid, not repaired
assert any("missing data" in p and "angle" in p for p in problems), problems
assert any("unexpected data" in p and "x1_px" in p for p in problems), problems

for kind in (T, G):  # round trip, and the ways a file can be wrong
    d = Document(image_path="/x.png", image_sha256="ab", axes=level, axes_visible=False,
                 power_watts=2.0, power_visible=False)
    if kind.has_load_line:
        d.load_line = LoadLine.constant_current(current_ma=3.0)
    data = json.loads(json.dumps(d.to_dict(kind)))
    assert validate_document(data, kind) == [], kind.key
    if kind.has_load_line:
        data["template_path"] = None
    r = Document.from_dict(data, kind, "/a/b" + kind.ext)
    assert (r.axes_visible, r.power_visible, r.power_watts, r.axes) == (False, False, 2.0, level)
    assert r.load_line == (LoadLine.constant_current(current_ma=3.0) if kind.has_load_line else None)
    bad = dict(data, power_visible="yes")
    assert any("power_visible" in p for p in validate_document(bad, kind))
    other = G if kind is T else T
    assert any("expected" in p for p in validate_document(data, other))
    assert validate_document([], kind) == ["the file does not contain a JSON object"]
    assert any("image data" in p for p in validate_document(dict(data, image_data="..."), kind))
assert any("no axis definitions" in p for p in validate_document(
    dict(mini(G.format), load_line={"kind": "current", "current_ma": 1.0}), G))

for kind in (T, G):  # a template or graph file without axes is invalid (and so can never be opened into a mode)
    for no_axes in (dict(mini(kind.format)), dict(mini(kind.format), axes=None)):
        assert any("no axis definitions" in p for p in validate_document(no_axes, kind)), (kind.key, no_axes)
    assert validate_document(dict(mini(kind.format), axes=data["axes"]), kind) == []
    assert any("axes must be an object" in p for p in validate_document(dict(mini(kind.format), axes=[1]), kind))

assert any("unknown kind" in p for p in validate_document(
    dict(mini(G.format), axes=data["axes"], load_line={"kind": ["x"]}), G))  # not a text value: still a message
ends = LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0).data_ends(level)
assert ends == ((0.0, 125.0), (250.0, 0.0)), ends
ends = LoadLine.constant_current(current_ma=5.0).data_ends(level)
assert ends == ((0.0, 5.0), (300.0, 5.0)), ends

# the bias point is saved with the load line, only in graph files, and must be on the line
res = LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0)
res.bias_point = BiasPoint(plate_V=150.0, plate_mA=50.0)
assert res.to_dict()["bias_point"] == {"plate_V": 150.0, "plate_mA": 50.0}
assert LoadLine.from_dict(json.loads(json.dumps(res.to_dict()))) == res
assert "bias_point" not in LoadLine.constant_current(current_ma=5.0).to_dict()
graph = Document(image_path="/x.png", image_sha256="ab", axes=level, load_line=res)
saved = json.loads(json.dumps(graph.to_dict(G)))
assert validate_document(saved, G) == []
assert Document.from_dict(saved, G, "/a/b.pcg").load_line == res
saved["load_line"]["bias_point"] = None  # null is the same as none
assert validate_document(saved, G) == [] and Document.from_dict(saved, G, "/a/b.pcg").load_line.bias_point is None
del saved["load_line"]["bias_point"]  # files from before the bias point
assert validate_document(saved, G) == []
saved["load_line"]["bias_point"] = {"plate_V": 150.0, "plate_mA": 60.0}  # not on the line
assert any("not on the load line" in p for p in validate_document(saved, G)), validate_document(saved, G)
saved["load_line"]["bias_point"] = {"plate_V": 150.0}
assert any("missing data" in p and "plate_mA" in p for p in validate_document(saved, G))
saved["load_line"]["bias_point"] = {"plate_V": 150.0, "plate_mA": "x"}
assert any("must be numbers" in p for p in validate_document(saved, G))
saved["load_line"]["bias_point"] = [1, 2]
assert any("bias_point must be an object" in p for p in validate_document(saved, G))
saved["load_line"] = {"kind": "current", "current_ma": 5.0, "bias_point": {"plate_V": 7.0, "plate_mA": 5.0}}
assert validate_document(saved, G) == []
saved["load_line"]["bias_point"]["plate_mA"] = 5.5
assert any("not on the load line" in p for p in validate_document(saved, G))

# a load line with no useful part inside the plot is an error (a constant current line along an edge too)
off = json.loads(json.dumps(graph.to_dict(G)))
assert validate_document(off, G) == []
for bad_line in (dict(kind="current", current_ma=60.0), dict(kind="current", current_ma=50.0),
                 dict(kind="resistor", ra_kohm=2.0, b_plus_v=1000.0),
                 dict(kind="resistor", ra_kohm=2.0, b_plus_v=-5.0)):
    off["load_line"] = bad_line
    assert any("completely off the graph" in p for p in validate_document(off, G)), bad_line
for fine_line in (dict(kind="current", current_ma=49.0), dict(kind="resistor", ra_kohm=2.0, b_plus_v=300.0)):
    off["load_line"] = fine_line
    assert validate_document(off, G) == [], fine_line

# the model: snapping along the visible part, the point at a current, and "on the line"
part = res.visible_part(level)
assert part == ((150.0, 50.0), (250.0, 0.0)), part
assert all(res.contains(res.point_at_fraction(level, f)) for f in (0.0, 0.3, 1.0))
assert res.point_at_ma(plate_mA=40.0) == BiasPoint(plate_V=170.0, plate_mA=40.0) and res.contains(res.point_at_ma(40.0))
assert not res.contains(BiasPoint(plate_V=170.0, plate_mA=41.0))
assert BiasPoint(plate_V=200.0, plate_mA=50.0).power_watts() == 10.0
assert LoadLine.resistor(ra_kohm=2.0, b_plus_v=1000.0).visible_part(level) is None  # all above the plot
assert LoadLine.constant_current(current_ma=500.0).visible_part(level) is None  # above the plot
# is_visible: a useful part strictly inside the plot (not on an edge, not touching a corner, not a sliver)
assert LoadLine.constant_current(current_ma=5.0).is_visible(level)
assert not any(LoadLine.constant_current(current_ma=i).is_visible(level) for i in (0.0, 50.0, 60.0, -1.0))
assert LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0).is_visible(level)
assert not LoadLine.resistor(ra_kohm=2.0, b_plus_v=1000.0).is_visible(level)  # all above the plot
assert not LoadLine.resistor(ra_kohm=2.0, b_plus_v=400.0).is_visible(level)  # touches only the corner (300 V, 50 mA)
assert not LoadLine.resistor(ra_kohm=1.0, b_plus_v=0.2).is_visible(level)  # a sliver at the origin
print("document and files: ok")

assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
