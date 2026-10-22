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
        d.load_line = {"kind": "current", "current_ma": 3.0}
    data = json.loads(json.dumps(d.to_dict(kind)))
    assert validate_document(data, kind) == [], kind.key
    if kind.has_load_line:
        data["template_path"] = None
    r = Document.from_dict(data, kind, "/a/b" + kind.ext)
    assert (r.axes_visible, r.power_visible, r.power_watts, r.axes) == (False, False, 2.0, level)
    assert r.load_line == ({"kind": "current", "current_ma": 3.0} if kind.has_load_line else None)
    bad = dict(data, power_visible="yes")
    assert any("power_visible" in p for p in validate_document(bad, kind))
    other = G if kind is T else T
    assert any("expected" in p for p in validate_document(data, other))
    assert validate_document([], kind) == ["the file does not contain a JSON object"]
    assert any("image data" in p for p in validate_document(dict(data, image_data="..."), kind))
assert any("no axis definitions" in p for p in validate_document(
    dict(mini(G.format), load_line={"kind": "current", "current_ma": 1.0}), G))

assert any("unknown kind" in p for p in validate_document(
    dict(mini(G.format), axes=data["axes"], load_line={"kind": ["x"]}), G))  # not a text value: still a message
ends = Document(axes=level, load_line={"kind": "resistor", "ra_kohm": 2.0, "b_plus_v": 250.0}).load_line_data_ends()
assert ends == ((0.0, 125.0), (250.0, 0.0)), ends
ends = Document(axes=level, load_line={"kind": "current", "current_ma": 5.0}).load_line_data_ends()
assert ends == ((0.0, 5.0), (300.0, 5.0)), ends
print("document and files: ok")

assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
