#
#  test_file_validation.py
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

"""Tests of the document, the file kinds and file validation (no Qt): the file format, round trips
and the ways a file can be wrong. Also checks that those modules do not import Qt."""
from copy import deepcopy
import json
import os
import sys
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from helpers import limits  # noqa: E402
from pcg.core.aliases import ImagePoint, ImageVector
from pcg.core.graph_type import GraphType
from pcg import strings as STR  # noqa: E402
from pcg.core.axis_calibration import AXIS_FIELDS, AxisCalibration as AC  # noqa: E402
from pcg.core.display import Background, LabelSettings, LabeledElementVisibility  # noqa: E402
from pcg.core.document import Document  # noqa: E402
from pcg.core.electrical_limits import POWER  # noqa: E402
from pcg.core.filekinds import GRAPH_FILE, OPEN_KINDS, TEMPLATE_FILE, kind_for_path  # noqa: E402
from pcg.core.file_validation import validate_document  # noqa: E402
from pcg.core.load_line_model import LoadLine  # noqa: E402

level = AC(origin=ImagePoint(x=50, y=400), angle_deg=0, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)
tilted = AC(origin=ImagePoint(x=50, y=400), angle_deg=3.8, x_len_px=300.67, y_len_px=337.9, x0_V=0, y0_mA=0,
        x1_V=300, y1_mA=100)

mini = lambda f: {"format": f, "version": "0.1", "image_path": "/x.png", "image_sha256": "ab",
    "graph_type": "triode_plate_curves"}


####################################################################################################
##  FILES AND DOCUMENTS  >  Format and validation
####################################################################################################
def test_document_and_its_file_format():
    # ---------------------------------------------------------------- the document and its file format
    T, G = TEMPLATE_FILE, GRAPH_FILE
    assert [kind_for_path(p).key for p in ("a.PCG_TMPL", "x/b.pcg", "c.jpg", "d.png", "e")] == [
        "template", "graph", "image", "image", "image"]
    assert [k.shortcut for k in OPEN_KINDS] == ["Ctrl+I", "Ctrl+T", "Ctrl+O"]
    doc = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=tilted)
    data = doc.to_dict(T)
    assert list(data["axes"]) == list(AXIS_FIELDS) + [
        "x_title", "y_title"] and validate_document(data, T) == []
    assert Document.from_dict(data, T, "/a/b.pcg_tmpl").axes == tilted
    old = dict(mini(T.format), axes=dict(ox=10, oy=70, x0=0, y0=0, x1_px=90, x1=400, y1_px=5, y1=100))
    problems = validate_document(old, T)  # files from before the tilt-aware axes are invalid, not repaired
    assert any("missing data" in p and "angle" in p for p in problems), problems
    assert any("unexpected data" in p and "x1_px" in p for p in problems), problems

    for kind in (T, G):  # round trip, and the ways a file can be wrong
        hidden_axes = replace(level, lines_visible=False, x_title_settings=LabelSettings(offset=ImageVector(4.0, 2.0), background=Background.OPAQUE))
        d = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE,
            axes=hidden_axes, electrical_limits=limits(power=2.0, hidden=("power",)))
        d.load_line = LoadLine.constant_current(current_mA=3.0)
        data = json.loads(json.dumps(d.to_dict(kind)))
        assert validate_document(data, kind) == [], kind.key
        r = Document.from_dict(data, kind, "/a/b" + kind.ext)
        assert r.axes == hidden_axes and r.axes.lines_visible is False and r.axes.y_title_settings == LabelSettings()
        assert (r.electrical_limits["power"].visibility.value, POWER.value(r)) == ("hidden", 2.0)
        assert r.load_line == LoadLine.constant_current(current_mA=3.0)  # both kinds hold the load line
        bad = dict(data, axes=dict(data["axes"], lines_visible="yes"))
        field = STR.FILE_AXES_FIELD.format(key="lines_visible")
        assert any(STR.FILE_NOT_TRUE_FALSE.format(label=field) in p for p in validate_document(bad, kind))
        for title in ("x_title", "y_title"):
            for junk, word in (({"dx_px": "1"}, "numbers"), ({"background": "pink"}, "background"), ("x", "object"),
                               ({"dx_px": 1, "sideways": 2}, "unexpected")):
                bad = dict(data, axes=dict(data["axes"], **{title: junk}))
                problems = validate_document(bad, kind)
                assert len(problems) == 1 and title in problems[0] and word in problems[0], (title, junk, problems)
        for good, junk in ((True, "yes"), (False, 1)):  # a border is true or false
            bad = dict(data, axes=dict(data["axes"], y_title={"border": junk}))
            problems = validate_document(bad, kind)
            assert len(problems) == 1 and "border" in problems[0], problems
            ok = dict(data, axes=dict(data["axes"], y_title={"border": good}))
            assert validate_document(ok, kind) == []
            assert Document.from_dict(ok, kind, "/a/b" + kind.ext).axes.y_title_settings.border is good
        # RI#1: a value that is not a finite number is reported (Python reads Infinity and NaN from JSON by default)
        for infinite in (float("inf"), float("-inf"), float("nan")):
            for bad in (dict(data, axes=dict(data["axes"], x1_V=infinite)),
                        dict(data, load_line=dict(data["load_line"], current_mA=infinite)),
                        dict(data, axes=dict(data["axes"], x_title={"dx_px": infinite}))):
                assert any("finite numbers" in p for p in validate_document(bad, kind)), (infinite, bad)
        # RI#2: a limit's value is a finite number above zero
        power = data["max_power"]
        for junk in (0, -2.0, float("inf"), float("nan")):
            problems = validate_document(dict(data, max_power=dict(power, value_W=junk)), kind)
            assert len(problems) == 1 and "max_power" in problems[0], (junk, problems)
        other = G if kind is T else T
        assert any("expected" in p for p in validate_document(data, other))
        assert validate_document([], kind) == [STR.FILE_NOT_JSON_OBJECT]
        assert any("image data" in p for p in validate_document(dict(data, image_data="..."), kind))
    assert any("no axis definitions" in p for p in validate_document(
        dict(mini(G.format), load_line={"kind": "current", "current_mA": 1.0}), G))

    for kind in (T, G):  # a template or graph file without axes is invalid (and so can never be opened into a mode)
        for no_axes in (dict(mini(kind.format)), dict(mini(kind.format), axes=None)):
            assert any("no axis definitions" in p for p in validate_document(no_axes, kind)), (kind.key, no_axes)
        assert validate_document(dict(mini(kind.format), axes=data["axes"]), kind) == []
        assert any(STR.FILE_NOT_OBJECT.format(label="axes") in p for p in validate_document(dict(mini(kind.format),
                axes=[1]), kind))

    assert any("unknown kind" in p for p in validate_document(
        dict(mini(G.format), axes=data["axes"], load_line={"kind": ["x"]}), G))  # not a text value: still a message
    ends = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0).data_ends(level)
    assert ends == ((0.0, 125.0), (250.0, 0.0)), ends
    ends = LoadLine.constant_current(current_mA=5.0).data_ends(level)
    assert ends == ((0.0, 5.0), (300.0, 5.0)), ends

    with_graph_type = mini(T.format)

    # the screen grid voltage: a pentode needs a positive number; a triode has none (null is read as none)
    def screen_problems(d):
        return [p for p in validate_document(d, T) if "screen_grid_V" in p]

    pentode_file = dict(with_graph_type, graph_type="pentode_plate_curves")
    assert screen_problems(dict(pentode_file, screen_grid_V=250.0)) == []
    for bad_screen in (None, 0, -5.0, "250", True, float("nan")):
        assert len(screen_problems(dict(pentode_file, screen_grid_V=bad_screen))) == 1, bad_screen

    assert len(screen_problems(pentode_file)) == 1  # (missing)
    assert screen_problems(with_graph_type) == [] and screen_problems(dict(with_graph_type, screen_grid_V=None)) == []
    assert len(screen_problems(dict(with_graph_type, screen_grid_V=250.0))) == 1  # (a triode with one)
    triode_saved = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE).to_dict(G)
    assert "screen_grid_V" not in triode_saved
    pentode_saved = Document(
        image_path="/x.png", image_sha256="ab", graph_type=GraphType.PENTODE, screen_grid_V=250.0).to_dict(G)
    assert pentode_saved["screen_grid_V"] == 250.0 and screen_problems(pentode_saved) == []
    assert Document.from_dict(pentode_saved, G, "/a/b.pcg").screen_grid_V == 250.0
    screen_int = Document.from_dict(dict(pentode_saved, screen_grid_V=250), G, "/a/b.pcg").screen_grid_V
    assert screen_int == 250.0 and isinstance(screen_int, float)  # RI#23: read as a float, like the other numbers
    assert Document.from_dict(dict(triode_saved, screen_grid_V=None), G, "/a/b.pcg").screen_grid_V is None

    # the graph type: required, and one of the two kinds
    with_graph_type = mini(T.format)

    def type_problems(d):
        return [p for p in validate_document(d, T) if "graph_type" in p]

    assert type_problems(with_graph_type) == []
    for bad_type in (None, "", "tetrode_plate_curves", 3):
        assert type_problems(dict(with_graph_type, graph_type=bad_type)) != [], bad_type

    assert type_problems({k: v for k, v in with_graph_type.items() if k != "graph_type"}) != []
    for kind_of in GraphType:
        saved = Document(image_path="/x.png", image_sha256="ab", graph_type=kind_of).to_dict(G)
        assert saved["graph_type"] == kind_of.value and not [p for p in validate_document(saved, G) if "graph_type" in p]
        assert Document.from_dict(saved, G, "/a/b.pcg").graph_type is kind_of
    assert Document().to_dict(G)["graph_type"] is None  # (nothing chosen: not a valid file)
    print("document and files: ok")

    # an integer too large for a float is refused, not a crash
    huge = 10 ** 400
    assert validate_document(dict(mini(T.format), grid_current_V=-huge), T), "a huge number"
    ac_line = {"kind": "resistor", "ra_kohm": 50.0, "b_plus_V": 300.0, "operating_point_plate_V": 150.0,
               "ac_load_line": {"rl_kohm": huge}}
    assert STR.FILE_AC_RL_POSITIVE in validate_document(dict(mini(T.format), load_line=ac_line), T)
    print("huge numbers: ok")


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Visibility: model, file, redraw
####################################################################################################
def test_three_settings_are_independent_and_written_only():
    _T, G = TEMPLATE_FILE, GRAPH_FILE

    # the three settings are independent, and written only when false
    kind = G
    data = json.loads(json.dumps(Document(
            image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=level).to_dict(kind)))
    for flags in ((True, True, True), (False, True, True), (True, False, False), (False, False, True)):
        three = replace(level, lines_visible=flags[0], numbers_visible=flags[1], titles_visible=flags[2])
        saved_axes = three.to_dict()
        assert [k in saved_axes for k in ("lines_visible", "numbers_visible", "titles_visible")] == [not f for f in flags]
        back = Document.from_dict(dict(data, axes=saved_axes), kind, "/a/b" + kind.ext).axes
        assert (back.lines_visible, back.numbers_visible, back.titles_visible) == flags
    for key in ("numbers_visible", "titles_visible"):
        bad_axes = dict(data, axes=dict(data["axes"], **{key: 1}))
        assert any(STR.FILE_AXES_FIELD.format(key=key) in p for p in validate_document(bad_axes, kind)), key
    assert not Document().axes_hidden() and not Document(axes=level).axes_hidden()
    assert not Document(axes=replace(level, lines_visible=False)).axes_hidden()  # (the numbers and titles are still shown)
    assert Document(axes=replace(level, lines_visible=False, numbers_visible=False, titles_visible=False)).axes_hidden()


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  Operating point: drag, drawing, file
####################################################################################################
def test_operating_point_is_saved_with_the_load():
    _T, G = TEMPLATE_FILE, GRAPH_FILE

    # the operating point (just its plate voltage) is saved with the load line, only in graph files, and must be on the line
    res = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
    res.operating_point_plate_V = 150.0
    assert res.to_dict()["operating_point_plate_V"] == 150.0
    assert LoadLine.from_dict(json.loads(json.dumps(res.to_dict()))) == res
    assert LoadLine.constant_current(current_mA=5.0).to_dict()["operating_point_plate_V"] is None
    graph = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=level, load_line=res)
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
    saved["load_line"] = {"kind": "current", "current_mA": 5.0, "operating_point_plate_V": 7.0}
    assert validate_document(saved, G) == []

    # the cathode resistor: saved with a resistor line (its operating point is calculated, so none is saved)
    with_rk = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0, rk_kohm=0.5)
    with_rk.operating_point_plate_V = 100.0
    saved_rk = with_rk.to_dict()
    assert saved_rk["rk_kohm"] == 0.5 and "operating_point_plate_V" not in saved_rk
    assert LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0).to_dict()["rk_kohm"] is None, "no Rk: null"
    assert LoadLine.from_dict(json.loads(json.dumps(saved_rk))) == LoadLine.resistor(2.0, 250.0, rk_kohm=0.5)
    saved["load_line"] = dict(saved_rk)
    assert validate_document(saved, G) == []
    saved["load_line"] = dict(saved_rk, operating_point_plate_V=100.0)  # (not allowed: the point is calculated)
    assert STR.FILE_OPERATING_WITH_RK in validate_document(saved, G)
    saved["load_line"] = dict(saved_rk, operating_point_plate_V=None)
    assert STR.FILE_OPERATING_WITH_RK not in validate_document(saved, G)
    for bad in (0.0, -1.0, "x", float("inf")):
        saved["load_line"] = dict(saved_rk, rk_kohm=bad)
        assert STR.FILE_RK_POSITIVE in validate_document(saved, G), (bad, validate_document(saved, G))
    saved["load_line"] = {"kind": "current", "current_mA": 5.0, "rk_kohm": 0.5}
    assert STR.FILE_RK_RESISTOR_ONLY in validate_document(saved, G)


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Labels: data, backgrounds, border, menus
####################################################################################################
def test_one_background_for_every_label():
    # one background for every label
    every = Document(axes=deepcopy(level), electrical_limits=limits(power=2.0, current=5.0, hidden=("current",)),
                     load_line=LoadLine.constant_current(current_mA=3.0))
    assert every.set_label_backgrounds(Background.OPAQUE) is True
    assert every.axes.x_title_settings.background is every.axes.y_title_settings.background is Background.OPAQUE
    assert all(d.label_settings.background is Background.OPAQUE for d in every.electrical_limits.values())
    assert every.electrical_limits["current"].visibility.value == "hidden"  # nothing else about them changes
    assert every.load_line.label_settings.background is Background.OPAQUE
    assert every.set_label_backgrounds(Background.OPAQUE) is False  # already
    assert Document().set_label_backgrounds(Background.OPAQUE) is False  # no labels at all
    assert Document().set_label_backgrounds(Background.TRANSPARENT) is False


def test_load_line_label():
    _T, G = TEMPLATE_FILE, GRAPH_FILE
    res = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
    res.operating_point_plate_V = 150.0
    graph = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=level, load_line=res)

    # the load line's label: shown or hidden, moved, backgrounds
    res.visibility, res.label_settings = LabeledElementVisibility.LABEL_HIDDEN, LabelSettings(offset=ImageVector(-8.0, 3.5), background=Background.TRANSLUCENT)
    assert res.to_dict()["visibility"] == "label_hidden"
    assert res.to_dict()["label"] == {"dx_px": -8.0, "dy_px": 3.5, "background": "translucent"}
    assert LoadLine.from_dict(json.loads(json.dumps(res.to_dict()))) == res
    styled = json.loads(json.dumps(Document(
        image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=level, load_line=res).to_dict(G)))
    assert "data_label" not in styled  # (the data readout is in the side panel, not a label)
    assert validate_document(styled, G) == []
    back = Document.from_dict(styled, G, "/a/b.pcg")
    assert back.load_line == res
    styled["load_line"]["label"] = {"dx_px": 5}  # only the given values; the others are the defaults
    assert validate_document(styled, G) == []
    assert Document.from_dict(styled, G, "/a/b.pcg").load_line.label_settings == LabelSettings(offset=ImageVector(5.0, 0.0))
    for where, junk, word in (
            ("visibility", "yes", STR.FILE_UNKNOWN_VISIBILITY.format(label="load_line", value="yes")),
            ("label", {"visible": False}, "unexpected"),
            ("label", {"dx_px": None}, "numbers"),
            ("label", {"background": 1}, "background"), ("label", [1], "object"),
            ("label", {"shown": True}, "unexpected")):
        bad = json.loads(json.dumps(graph.to_dict(G)))
        bad["load_line"][where] = junk
        problems = validate_document(bad, G)
        assert len(problems) == 1 and word in problems[0] and (where in problems[0] or "label" in problems[0]), problems


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  DC load line: model and file
####################################################################################################
def test_load_line_outside_the_plot():
    _T, G = TEMPLATE_FILE, GRAPH_FILE
    res = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
    res.operating_point_plate_V = 150.0
    graph = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=level, load_line=res)

    # a load line with no useful part inside the plot is an error (a constant current line along an edge too)
    off = json.loads(json.dumps(graph.to_dict(G)))
    assert validate_document(off, G) == []
    for bad_line in (dict(kind="current", current_mA=60.0), dict(kind="current", current_mA=50.0),
                     dict(kind="resistor", ra_kohm=2.0, b_plus_V=1000.0),
                     dict(kind="resistor", ra_kohm=2.0, b_plus_V=-5.0)):
        off["load_line"] = bad_line
        assert any("completely off the graph" in p for p in validate_document(off, G)), bad_line
    for fine_line in (dict(kind="current", current_mA=49.0), dict(kind="resistor", ra_kohm=2.0, b_plus_V=300.0)):
        off["load_line"] = fine_line
        assert validate_document(off, G) == [], fine_line


def test_load_line_model():
    res = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
    res.operating_point_plate_V = 150.0

    # the model: snapping along the visible part, the point at a current, and "on the line"
    part = res.visible_part(level)
    assert part == ((150.0, 50.0), (250.0, 0.0)), part
    assert [res.volts_at_fraction(level, f) for f in (0.0, 0.5, 1.0)] == [150.0, 200.0, 250.0]
    assert all(res.spans(res.volts_at_fraction(level, f)) for f in (0.0, 0.3, 1.0))
    assert res.volts_at_ma(plate_mA=40.0) == 170.0 and res.current_at(170.0) == 40.0
    assert res.spans(0.0) and res.spans(250.0) and not res.spans(250.5) and not res.spans(-1.0)
    flat = LoadLine.constant_current(current_mA=5.0)
    assert flat.spans(1e6) and flat.current_at(7.0) == 5.0
    reading = STR.POINT_READING.format(volts=STR.volts(200.0), ma=STR.milliamps(25.0))
    assert res.text(200.0) == reading, res.text(200.0)
    assert res.readout_rows(200.0) == [
            (STR.READOUT_Eb, STR.volts(200.0)),
            (STR.READOUT_Ib, STR.milliamps(25.0))]
    assert LoadLine.resistor(ra_kohm=2.0, b_plus_V=1000.0).visible_part(level) is None  # all above the plot
    assert LoadLine.constant_current(current_mA=500.0).visible_part(level) is None  # above the plot
    # is_visible: a useful part strictly inside the plot (not on an edge, not touching a corner, not a sliver)
    assert LoadLine.constant_current(current_mA=5.0).is_visible(level)
    assert not any(LoadLine.constant_current(current_mA=i).is_visible(level) for i in (0.0, 50.0, 60.0, -1.0))
    assert LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0).is_visible(level)
    assert not LoadLine.resistor(ra_kohm=2.0, b_plus_V=1000.0).is_visible(level)  # all above the plot
    assert not LoadLine.resistor(ra_kohm=2.0, b_plus_V=400.0).is_visible(level)  # touches only the corner (300 V, 50 mA)
    assert not LoadLine.resistor(ra_kohm=1.0, b_plus_V=0.2).is_visible(level)  # a sliver at the origin


test_document_and_its_file_format()
test_three_settings_are_independent_and_written_only()
test_operating_point_is_saved_with_the_load()
test_one_background_for_every_label()
test_load_line_label()
test_load_line_outside_the_plot()
test_load_line_model()
assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
