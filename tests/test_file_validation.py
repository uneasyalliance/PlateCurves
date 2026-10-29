"""Tests of the document, the file kinds and file validation (no Qt): the file format, round trips
and the ways a file can be wrong. Also checks that those modules do not import Qt."""
import json
import os
import sys
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from helpers import limits  # noqa: E402
from pcg import STR  # noqa: E402
from pcg.axis_calibration import AXIS_FIELDS, AxisCalibration as AC  # noqa: E402
from pcg.display import Background, LabelDisplay, Placement  # noqa: E402
from pcg.document import Document  # noqa: E402
from pcg.electrical_limits import POWER  # noqa: E402
from pcg.filekinds import GRAPH_FILE, OPEN_KINDS, TEMPLATE_FILE, kind_for_path  # noqa: E402
from pcg.file_validation import validate_document  # noqa: E402
from pcg.load_line_model import LoadLine  # noqa: E402

level = AC(ox=50, oy=400, angle=0, x_len=300, y_len=350, x0=0, y0=0, x1=300, y1=50)
tilted = AC(ox=50, oy=400, angle=3.8, x_len=300.67, y_len=337.9, x0=0, y0=0, x1=300, y1=100)

# ---------------------------------------------------------------- the document and its file format
T, G = TEMPLATE_FILE, GRAPH_FILE
assert [kind_for_path(p).key for p in ("a.PCG_TMPL", "x/b.pcg", "c.jpg", "d.png", "e")] == [
    "template", "graph", "image", "image", "image"]
assert [k.shortcut for k in OPEN_KINDS] == ["Ctrl+I", "Ctrl+T", "Ctrl+O"]

mini = lambda f: {"format": f, "version": "0.1", "image_path": "/x.png", "image_sha256": "ab"}
doc = Document(image_path="/x.png", image_sha256="ab", axes=tilted)
data = doc.to_dict(T)
assert list(data["axes"]) == list(AXIS_FIELDS) + [
    "visible", "numbers_visible", "titles_visible", "x_title", "y_title"] and validate_document(data, T) == []
assert Document.from_dict(data, T, "/a/b.pcg_tmpl").axes == tilted
old = dict(mini(T.format), axes=dict(ox=10, oy=70, x0=0, y0=0, x1_px=90, x1=400, y1_px=5, y1=100))
problems = validate_document(old, T)  # files from before the tilt-aware axes are invalid, not repaired
assert any("missing data" in p and "angle" in p for p in problems), problems
assert any("unexpected data" in p and "x1_px" in p for p in problems), problems

for kind in (T, G):  # round trip, and the ways a file can be wrong
    hidden_axes = replace(level, visible=False, x_title=Placement(dx=4.0, dy=2.0, background=Background.OPAQUE))
    d = Document(image_path="/x.png", image_sha256="ab", axes=hidden_axes, limits=limits(power=2.0, hidden=("power",)))
    d.load_line = LoadLine.constant_current(current_ma=3.0)
    data = json.loads(json.dumps(d.to_dict(kind)))
    assert validate_document(data, kind) == [], kind.key
    data["template_path"] = None
    r = Document.from_dict(data, kind, "/a/b" + kind.ext)
    assert r.axes == hidden_axes and r.axes.visible is False and r.axes.y_title == Placement()
    assert (POWER.visible(r), POWER.value(r)) == (False, 2.0)
    assert r.load_line == LoadLine.constant_current(current_ma=3.0)  # both kinds hold the load line
    bad = dict(data, axes=dict(data["axes"], visible="yes"))
    assert any(STR.FILE_NOT_TRUE_FALSE.format(label="axes: visible") in p for p in validate_document(bad, kind))
    for title in ("x_title", "y_title"):
        for junk, word in (({"dx": "1"}, "numbers"), ({"background": "pink"}, "background"), ("x", "object"),
                           ({"dx": 1, "sideways": 2}, "unexpected")):
            bad = dict(data, axes=dict(data["axes"], **{title: junk}))
            problems = validate_document(bad, kind)
            assert len(problems) == 1 and title in problems[0] and word in problems[0], (title, junk, problems)
    for good, junk in ((True, "yes"), (False, 1)):  # a border is true or false
        bad = dict(data, axes=dict(data["axes"], y_title={"border": junk}))
        problems = validate_document(bad, kind)
        assert len(problems) == 1 and "border" in problems[0], problems
        ok = dict(data, axes=dict(data["axes"], y_title={"border": good}))
        assert validate_document(ok, kind) == []
        assert Document.from_dict(ok, kind, "/a/b" + kind.ext).axes.y_title.border is good
    other = G if kind is T else T
    assert any("expected" in p for p in validate_document(data, other))
    assert validate_document([], kind) == [STR.FILE_NOT_JSON_OBJECT]
    assert any("image data" in p for p in validate_document(dict(data, image_data="..."), kind))
assert any("no axis definitions" in p for p in validate_document(
    dict(mini(G.format), load_line={"kind": "current", "current_ma": 1.0}), G))

for kind in (T, G):  # a template or graph file without axes is invalid (and so can never be opened into a mode)
    for no_axes in (dict(mini(kind.format)), dict(mini(kind.format), axes=None)):
        assert any("no axis definitions" in p for p in validate_document(no_axes, kind)), (kind.key, no_axes)
    assert validate_document(dict(mini(kind.format), axes=data["axes"]), kind) == []
    assert any(STR.FILE_NOT_OBJECT.format(label="axes") in p for p in validate_document(dict(mini(kind.format),
            axes=[1]), kind))

assert any("unknown kind" in p for p in validate_document(
    dict(mini(G.format), axes=data["axes"], load_line={"kind": ["x"]}), G))  # not a text value: still a message
ends = LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0).data_ends(level)
assert ends == ((0.0, 125.0), (250.0, 0.0)), ends
ends = LoadLine.constant_current(current_ma=5.0).data_ends(level)
assert ends == ((0.0, 5.0), (300.0, 5.0)), ends

# a file from before the three settings: "visible": false hid the numbers and titles too
old_axes = dict(data["axes"])
for key in ("numbers_visible", "titles_visible"):
    del old_axes[key]
older = Document.from_dict(dict(data, axes=dict(old_axes, visible=False)), kind, "/a/b" + kind.ext).axes
assert (older.visible, older.numbers_visible, older.titles_visible) == (False, False, False)
older = Document.from_dict(dict(data, axes=dict(old_axes, visible=True)), kind, "/a/b" + kind.ext).axes
assert (older.visible, older.numbers_visible, older.titles_visible) == (True, True, True)
partly = dict(old_axes, visible=False, numbers_visible=True)
newer = Document.from_dict(dict(data, axes=partly), kind, "/a/b" + kind.ext).axes
assert (newer.visible, newer.numbers_visible, newer.titles_visible) == (False, True, True)
for key in ("numbers_visible", "titles_visible"):
    bad_axes = dict(data, axes=dict(data["axes"], **{key: 1}))
    assert any(STR.FILE_AXES_FIELD.format(key=key) in p for p in validate_document(bad_axes, kind)), key
assert not Document().axes_hidden() and not Document(axes=level).axes_hidden()
assert not Document(axes=replace(level, visible=False)).axes_hidden()  # (the numbers and titles are still shown)
assert Document(axes=replace(level, visible=False, numbers_visible=False, titles_visible=False)).axes_hidden()

# one background for every label
every = Document(axes=level, limits=limits(power=2.0, current=5.0, hidden=("current",)),
                 load_line=LoadLine.constant_current(current_ma=3.0))
assert every.set_label_backgrounds(Background.OPAQUE) is True
assert every.axes.x_title.background is every.axes.y_title.background is Background.OPAQUE
assert all(d.display.label.background is Background.OPAQUE for d in every.limits.values())
assert every.limits["current"].display.visibility.value == "hidden"  # nothing else about them changes
assert every.load_line.label.placement.background is Background.OPAQUE
assert every.set_label_backgrounds(Background.OPAQUE) is False  # already
assert Document().set_label_backgrounds(Background.OPAQUE) is False  # no labels at all
assert Document().set_label_backgrounds(Background.TRANSPARENT) is False

# the operating point (just its plate voltage) is saved with the load line, only in graph files, and must be on the line
res = LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0)
res.operating_point_plate_V = 150.0
assert res.to_dict()["operating_point_plate_V"] == 150.0
assert LoadLine.from_dict(json.loads(json.dumps(res.to_dict()))) == res
assert "operating_point_plate_V" not in LoadLine.constant_current(current_ma=5.0).to_dict()
graph = Document(image_path="/x.png", image_sha256="ab", axes=level, load_line=res)
saved = json.loads(json.dumps(graph.to_dict(G)))
assert validate_document(saved, G) == []
assert Document.from_dict(saved, G, "/a/b.pcg").load_line == res
saved["load_line"]["operating_point_plate_V"] = None  # null is the same as none
assert validate_document(saved, G) == []
assert Document.from_dict(saved, G, "/a/b.pcg").load_line.operating_point_plate_V is None
del saved["load_line"]["operating_point_plate_V"]
assert validate_document(saved, G) == []
saved["load_line"]["operating_point_plate_V"] = 300.0  # beyond B+: not on the line
assert any("not on the load line" in p for p in validate_document(saved, G)), validate_document(saved, G)
saved["load_line"]["operating_point_plate_V"] = -1.0
assert any("not on the load line" in p for p in validate_document(saved, G)), validate_document(saved, G)
saved["load_line"]["operating_point_plate_V"] = "x"
assert any("operating_point_plate_V must be a number" in p for p in validate_document(saved, G))
saved["load_line"]["operating_point_plate_V"] = float("inf")
assert any("operating_point_plate_V must be a number" in p for p in validate_document(saved, G))
saved["load_line"] = {"kind": "current", "current_ma": 5.0, "operating_point_plate_V": 7.0}
assert validate_document(saved, G) == []

# the cathode resistor: saved with a resistor line (its operating point is calculated, so none is saved)
with_rk = LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0, rk_kohm=0.5)
with_rk.operating_point_plate_V = 100.0
saved_rk = with_rk.to_dict()
assert saved_rk["rk_kohm"] == 0.5 and "operating_point_plate_V" not in saved_rk
assert "rk_kohm" not in LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0).to_dict(), "no Rk: nothing saved"
assert LoadLine.from_dict(json.loads(json.dumps(saved_rk))) == LoadLine.resistor(2.0, 250.0, rk_kohm=0.5)
saved["load_line"] = dict(saved_rk)
assert validate_document(saved, G) == []
saved["load_line"] = dict(saved_rk, operating_point_plate_V=100.0)  # (ignored: the point is calculated)
assert validate_document(saved, G) == []
assert Document.from_dict(saved, G, "/a/b.pcg").load_line.operating_point_plate_V is None
for bad in (0.0, -1.0, "x", float("inf")):
    saved["load_line"] = dict(saved_rk, rk_kohm=bad)
    assert STR.FILE_RK_POSITIVE in validate_document(saved, G), (bad, validate_document(saved, G))
saved["load_line"] = {"kind": "current", "current_ma": 5.0, "rk_kohm": 0.5}
assert STR.FILE_RK_RESISTOR_ONLY in validate_document(saved, G)

# the load line's label: shown or hidden, moved, backgrounds
res.label = LabelDisplay(shown=False, placement=Placement(dx=-8.0, dy=3.5, background=Background.TRANSLUCENT))
assert res.to_dict()["label"] == {"shown": False, "dx": -8.0, "dy": 3.5, "background": "translucent"}
assert LoadLine.from_dict(json.loads(json.dumps(res.to_dict()))) == res
styled = json.loads(json.dumps(Document(
    image_path="/x.png", image_sha256="ab", axes=level, load_line=res).to_dict(G)))
assert "data_label" not in styled  # (the data readout is in the side panel, not a label)
assert validate_document(styled, G) == []
back = Document.from_dict(styled, G, "/a/b.pcg")
assert back.load_line == res
styled["load_line"]["label"] = {"dx": 5}  # only the given values; the others are the defaults
assert validate_document(styled, G) == []
assert Document.from_dict(styled, G, "/a/b.pcg").load_line.label == LabelDisplay(placement=Placement(dx=5.0))
for where, junk, word in (
        ("label", {"shown": "yes"}, STR.FILE_NOT_TRUE_FALSE.format(label="shown")), ("label", {"dx": None}, "numbers"),
        ("label", {"background": 1}, "background"), ("label", [1], "object"),
        ("label", {"visibility": "shown"}, "unexpected")):
    bad = json.loads(json.dumps(graph.to_dict(G)))
    bad["load_line"]["label"] = junk
    problems = validate_document(bad, G)
    assert len(problems) == 1 and word in problems[0] and (where in problems[0] or "label" in problems[0]), problems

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
assert [res.volts_at_fraction(level, f) for f in (0.0, 0.5, 1.0)] == [150.0, 200.0, 250.0]
assert all(res.spans(res.volts_at_fraction(level, f)) for f in (0.0, 0.3, 1.0))
assert res.volts_at_ma(plate_mA=40.0) == 170.0 and res.current_at(170.0) == 40.0
assert res.spans(0.0) and res.spans(250.0) and not res.spans(250.5) and not res.spans(-1.0)
flat = LoadLine.constant_current(current_ma=5.0)
assert flat.spans(1e6) and flat.current_at(7.0) == 5.0
reading = STR.POINT_READING.format(volts=STR.volts(200.0), ma=STR.milliamps(25.0))
assert res.text(200.0) == reading, res.text(200.0)
assert res.readout_rows(200.0) == [
        (STR.READOUT_Eb, STR.volts(200.0)),
        (STR.READOUT_Ib, STR.milliamps(25.0))]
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
