#
#  test_ac_load.py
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

"""Tests of the AC load line: the numbers (pcg/core/ac_load.py), its geometry and loaded gain, the file form and checks,
the commands (set, remove, removed with the operating point), the label, the visibility rows and the readout. No Qt."""
import json
import types
from dataclasses import replace

from helpers import Checks, AC_LABEL_NAME, LINE_REMOVED_AC
from qt_stubs import FakeImage

import pcg.ui.tools.load_line_tool as llt
from pcg.core.aliases import ViewportPoint
from pcg.core.graph_type import GraphType
from pcg import strings as STR
from pcg.core.ac_load import AcLoad, plate_load_kohm, rac_kohm, swing
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.ui.dialogs import NumbersAnswer
from pcg.core.display import Background, ElementDisplay, Placement, Visibility
from pcg.core.document import Document
from pcg.core.file_validation import validate_document
from pcg.core.filekinds import GRAPH_FILE
from pcg.presentation.graph_data import graph_data_groups, readout_info
from pcg.core.labels import AC_LOAD_LABEL, LOAD_LINE_LABEL, background, is_shown, name, placement, set_background
from pcg.core.labels import set_placement, set_shown
from pcg.core.load_line_model import GridTangent, LoadLine
from pcg.core.mode_id import ModeId
from pcg.ui.tools.modes import mode_for
from pcg.calc.tube_calc import loaded_gain, small_signal
from pcg.presentation.visibility_items import KEY_AC_LABEL, KEY_AC_LINE, VisibilityModel, rows

check = Checks()
cal = AC(origin_x_px=10, origin_y_px=70, angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


def near(a, b, tolerance=1e-9):
    return a is not None and abs(a - b) <= tolerance * max(1.0, abs(b))


# ---- Rac: Ra || RL, plus Rk if it is not bypassed; RL alone without Ra
check(near(plate_load_kohm(20.0, 20.0), 10.0) and near(plate_load_kohm(None, 33.0), 33.0), "plate load")
check(near(rac_kohm(20.0, 0.0, AcLoad(rl_kohm=20.0)), 10.0), "Ra || RL")
check(near(rac_kohm(20.0, 1.5, AcLoad(rl_kohm=20.0)), 10.0), "a bypassed Rk is not in it")
check(near(rac_kohm(20.0, 1.5, AcLoad(rl_kohm=20.0, rk_bypassed=False)), 11.5), "an unbypassed Rk adds")
check(near(rac_kohm(None, 0.0, AcLoad(rl_kohm=47.0)), 47.0), "constant current: RL alone")

# ---- the swing numbers
s = swing(plate_V=150.0, plate_mA=1.5, rac=50.0)
check(near(s.slope_mA_per_V, -0.02) and near(s.cutoff_V, 225.0) and near(s.current_at_zero_V_mA, 4.5), "ends")
check(near(s.peak_V, 75.0) and near(s.peak_mA, 1.5) and near(s.power_mW, 56.25), "peak: the smaller of Eb, Ib Rac")
s = swing(plate_V=40.0, plate_mA=5.0, rac=50.0)
check(near(s.peak_V, 40.0) and near(s.peak_mA, 0.8), "limited by 0 V when Eb is the smaller")
check(swing(0.0, 1.0, 10.0) is None and swing(100.0, 0.0, 10.0) is None and swing(100.0, 1.0, 0.0) is None,
      "nothing unless all three are above zero")


def ac_line(rl=20.0, bypassed=True, plate_V=150.0, rk=0.0):
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0, rk_kohm=rk)
    if not rk:
        line.operating_point_plate_V = plate_V
    line.ac_load = AcLoad(rl_kohm=rl, rk_bypassed=bypassed)
    return line


# ---- the geometry: through the operating point with the slope -1 / Rac, across the plot
line = ac_line()
(v1, i1), (v2, i2) = line.ac_data_ends(cal)
at_150 = i1 + (150.0 - v1) * (i2 - i1) / (v2 - v1)
check(near((i2 - i1) / (v2 - v1), -1 / 10.0) and near(at_150, line.current_at(150.0)), "slope -1/Rac, through (Eb, Ib)")
part = line.ac_visible_part(cal)
check(part is not None and all(0 <= v <= 400 and 0 <= i <= 100 for v, i in part), "clipped to the plot")
check(replace(line, operating_point_plate_V=None).ac_data_ends(cal) is None, "no operating point: no line")
check(replace(line, ac_load=None).ac_data_ends(cal) is None and replace(line, ac_load=None).ac_swing() is None,
      "no AC load: no line")
check(near(line.ac_data_ends(cal, plate_V=100.0)[0][1] - (line.current_at(100.0) + (100.0 - 0.0) / 10.0), 0.0, 1e-6),
      "a preview plate voltage moves the line")

# ---- the loaded gain (an ideal triode with mu = 20, rp = 10 kilohms, gm = 2 mA/V)
tri = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
tri.grid_tangents = [GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.1),
                     GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.1)]
values = small_signal(tri, 140.0)
check(loaded_gain(values, tri) is None, "no AC load: no loaded gain")
tri.ac_load = AcLoad(rl_kohm=20.0)
check(near(loaded_gain(values, tri), -10.0), "bypassed: -gm (rp || Ra || RL) = -2 (10 || 10)")
tri.ac_load = AcLoad(rl_kohm=1e9)
check(near(loaded_gain(values, tri), values.small_signal_gain, 1e-6), "a huge RL: the unloaded gain")
rk_line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0, rk_kohm=1.0)
rk_values = replace(values, ra_kohm=20.0)
rk_line.ac_load = AcLoad(rl_kohm=20.0, rk_bypassed=False)
check(near(loaded_gain(rk_values, rk_line), -20 * 10 / (10 + 10 + 21 * 1.0)), "unbypassed Rk: degenerated gain")
rk_line.ac_load = AcLoad(rl_kohm=20.0, rk_bypassed=True)
check(near(loaded_gain(rk_values, rk_line), -10.0), "bypassed Rk: no effect")
const = LoadLine.constant_current(current_mA=5.0)
const.ac_load = AcLoad(rl_kohm=10.0)
check(near(loaded_gain(replace(values, ra_kohm=None), const), -2.0 * 5.0), "constant current: rp || RL = 5")

# ---- the file: always written (null when none), the bypass flag only when false; round trip
check(LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0).to_dict()["ac_load_line"] is None, "null when there is none")
saved = ac_line().to_dict()["ac_load_line"]
check(saved == {"rl_kohm": 20.0, "visibility": "shown",
                "label": {"dx_px": 0.0, "dy_px": 0.0, "background": "transparent"}}, f"saved form: {saved}")
check(ac_line(bypassed=False).to_dict()["ac_load_line"]["rk_bypassed"] is False, "rk_bypassed written when false")
styled = ac_line()
styled.ac_load = AcLoad(
    rl_kohm=47.0,
    rk_bypassed=False,
    display=ElementDisplay(Visibility.LABEL_HIDDEN, Placement(dx_px=4.0, dy_px=-2.0, background=Background.OPAQUE)))
check(LoadLine.from_dict(json.loads(json.dumps(styled.to_dict()))) == styled, "round trip")
doc = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=cal, load_line=styled)
data = json.loads(json.dumps(doc.to_dict(GRAPH_FILE)))
check(validate_document(data, GRAPH_FILE) == [], "a valid file")
check(Document.from_dict(data, GRAPH_FILE, "/a/b.pcg").load_line == styled, "the document round trip")


def problems(**change):
    bad = json.loads(json.dumps(data))
    old = bad["load_line"]["ac_load_line"]
    bad["load_line"]["ac_load_line"] = change["ac"] if "ac" in change else dict(old, **change)
    return validate_document(bad, GRAPH_FILE)


check(problems(ac=None) == [], "null is none")
check(problems(ac=5) == [STR.FILE_NOT_OBJECT_OR_NULL.format(label=STR.FILE_AC_LOAD_LINE)], "not an object")
check(problems(rl_kohm=0.0) == [STR.FILE_AC_RL_POSITIVE], "RL > 0")
check(problems(rl_kohm=-3) == [STR.FILE_AC_RL_POSITIVE], "RL not negative")
check(len(problems(rl_kohm="x")) == 1, "RL a number")
field = STR.FILE_AC_LOAD_FIELD.format(key="rk_bypassed")
check(problems(rk_bypassed="no") == [STR.FILE_NOT_TRUE_FALSE.format(label=field)], "rk_bypassed true or false")
check(len(problems(visibility="gone")) == 1 and len(problems(extra=1)) == 1, "unknown visibility, extra key")
check(len(problems(label={"background": "pink"})) == 1, "label checked")
check(problems(ac={"visibility": "shown"}) == [], "RL is optional: no load")
bad = json.loads(json.dumps(data))
bad["load_line"]["operating_point_plate_V"] = None
check(validate_document(bad, GRAPH_FILE) == [STR.FILE_AC_NEEDS_OPERATING], "needs an operating point")
rk_data = json.loads(json.dumps(Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=cal,
                                         load_line=ac_line(rk=1.0)).to_dict(GRAPH_FILE)))
check(validate_document(rk_data, GRAPH_FILE) == [], "a line with Rk calculates its own point: allowed")

# ---- the label
doc = Document(axes=cal, load_line=ac_line())
check(is_shown(doc, AC_LOAD_LABEL) and not is_shown(Document(axes=cal), AC_LOAD_LABEL), "shown")
set_shown(doc, AC_LOAD_LABEL, False)
check(doc.load_line.ac_load.display.visibility is Visibility.LABEL_HIDDEN and not is_shown(doc, AC_LOAD_LABEL),
      "hidden: the line stays")
set_shown(doc, AC_LOAD_LABEL, True)
check(doc.load_line.ac_load.display.visibility is Visibility.SHOWN, "shown again")
doc.load_line.ac_load = replace(doc.load_line.ac_load, display=ElementDisplay(Visibility.HIDDEN))
set_shown(doc, AC_LOAD_LABEL, True)
check(doc.load_line.ac_load.display.visibility is Visibility.HIDDEN, "a hidden line keeps its label hidden")
doc.load_line.ac_load = replace(doc.load_line.ac_load, display=ElementDisplay())
moved = Placement(dx_px=5.0, dy_px=6.0)
set_placement(doc, AC_LOAD_LABEL, moved)
check(placement(doc, AC_LOAD_LABEL) == moved and doc.load_line.ac_load.display.label == moved, "moved")
set_background(doc, AC_LOAD_LABEL, Background.OPAQUE)
check(background(doc, AC_LOAD_LABEL) is Background.OPAQUE, "background")
check(name(AC_LOAD_LABEL) == AC_LABEL_NAME, "name")
doc.set_label_backgrounds(Background.TRANSLUCENT)
check(background(doc, AC_LOAD_LABEL) is Background.TRANSLUCENT and background(doc, LOAD_LINE_LABEL)
      is Background.TRANSLUCENT, "Change all labels' background reaches it")
check(placement(Document(axes=cal), AC_LOAD_LABEL) == Placement(), "nothing there: the default")

# ---- the visibility rows
doc = Document(axes=cal, load_line=ac_line())
model = VisibilityModel(doc)
texts = [r.node.text for r in rows(model.tree)]
check(STR.LINE_AC in texts, "the AC row is there")
check(model.enabled(KEY_AC_LINE) and model.enabled(KEY_AC_LABEL), "enabled with an AC load")
model.set_leaf(KEY_AC_LABEL, False)
model.apply(doc)
check(doc.load_line.ac_load.display.visibility is Visibility.LABEL_HIDDEN, "label off")
model.set_leaf(KEY_AC_LINE, False)
model.apply(doc)
check(doc.load_line.ac_load.display.visibility is Visibility.HIDDEN, "line off hides both")
check(VisibilityModel(doc).states[KEY_AC_LINE] is False, "read back")
plain = VisibilityModel(Document(axes=cal, load_line=replace(ac_line(), ac_load=None)))
check(not plain.enabled(KEY_AC_LINE) and not plain.enabled(KEY_AC_LABEL), "grayed out with none")
no_point = VisibilityModel(Document(axes=cal, load_line=replace(ac_line(), operating_point_plate_V=None)))
check(not no_point.enabled(KEY_AC_LINE), "grayed out without an operating point")

# ---- the readout
doc = Document(axes=cal, load_line=ac_line(plate_V=150.0))
groups = dict(graph_data_groups(doc))
ac_rows = dict(groups[STR.READOUT_HEADING_AC_LOAD])
check(list(ac_rows) == [STR.READOUT_AC_RL, STR.READOUT_AC_RAC, STR.READOUT_AC_ZERO_V, STR.READOUT_AC_PEAK],
      f"rows: {list(ac_rows)}")
check(ac_rows[STR.READOUT_AC_RAC] == STR.kilohms(10.0), "Rac")
check(STR.READOUT_AC_GAIN not in ac_rows, "no gain without small-signal values")
info = readout_info(doc)
check(all(row in info for row in ac_rows), "every row has an explanation")
rac_info = info[STR.READOUT_AC_RAC]
check("Rac = Ra" in rac_info and "= " in rac_info.split("\n")[-1], "formula and numbers")
check(STR.READOUT_HEADING_AC_LOAD not in dict(graph_data_groups(Document(axes=cal, load_line=ac_line(plate_V=None)))),
      "no operating point: no group")
check(STR.READOUT_HEADING_AC_LOAD not in dict(graph_data_groups(
    Document(axes=cal, load_line=replace(ac_line(), ac_load=None)))), "no AC load: no group")
rows_rk = dict(dict(graph_data_groups(Document(axes=cal, load_line=ac_line(rk=1.0, bypassed=False)))))
check(rows_rk == {} or STR.READOUT_HEADING_AC_LOAD not in rows_rk, "Rk line without tangents: no operating point")
tri_doc = Document(axes=cal, load_line=tri)
tri.operating_point_plate_V = 140.0
tri.ac_load = AcLoad(rl_kohm=20.0)
tri_rows = dict(dict(graph_data_groups(tri_doc))[STR.READOUT_HEADING_AC_LOAD])
check(tri_rows[STR.READOUT_AC_GAIN] == STR.gain(-10.0), "the gain with the load, next to the unloaded one")
check(STR.READOUT_AC_GAIN in readout_info(tri_doc) and "in parallel" in readout_info(tri_doc)[STR.READOUT_AC_GAIN],
      "its explanation")
const_doc = Document(axes=cal, load_line=const)
const.operating_point_plate_V = 100.0
check("RL" in readout_info(const_doc)[STR.READOUT_AC_RAC].split("\n")[-2], "constant current: Rac = RL")

# ---- the commands, with a fake host
S = ModeId


def make_host(**doc_kw):
    h = types.SimpleNamespace(doc=Document(axes=cal, **doc_kw), status=[], scene=None, redraws=0)
    h.view = types.SimpleNamespace(set_picking=lambda on, small_cursor=False: None, viewport_point=lambda point: ViewportPoint(*point),
                                   focus_view=lambda: None)
    h.overlay = types.SimpleNamespace(label_at=lambda pt: None)
    h.show_status_message = h.status.append
    h.show_prompt = lambda text: None
    h.clear_prompt = lambda: None
    h.update_menus = lambda: None
    h.redraw_overlays = lambda: None
    h.image = FakeImage(450, 450)
    h.save = lambda: None
    h.set_modified = lambda m: setattr(h.doc, "modified", m)

    def commit(message=None):
        h.doc.modified = True
        h.status.append(message)

    h.commit = commit
    h.mode = mode_for(S.GRAPH, h)
    h.mode.axis_tool = types.SimpleNamespace(
        picking=False, near_point=None, update_near=lambda pt: None, set_near=lambda which: None,
        cancel=lambda message: None, handle_escape=lambda: False, axis_point_near=lambda pos: None,
        on_click=lambda pt: None)
    return h


asked = []
llt.ask_numbers_or_extra = lambda **k: asked.append(k) or NumbersAnswer(numbers=[20.0], used_extra=False)
h = make_host(load_line=LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0))
h.mode.set_ac_load_line()
check(h.doc.load_line.ac_load is None and asked == [], "no operating point: nothing to go through")
check(not h.mode.menu_state().set_ac_load and not h.mode.menu_state().remove_ac_load, "menu items off")
h.doc.load_line.operating_point_plate_V = 150.0
check(h.mode.menu_state().set_ac_load and not h.mode.menu_state().remove_ac_load, "set on, remove off")
h.mode.set_ac_load_line()
check(h.doc.load_line.ac_load == AcLoad(rl_kohm=20.0) and h.doc.modified, "set")
check(h.status[-1] == STR.AC_LOAD_MSG_SET.format(rac=STR.kilohms(10.0)), f"message: {h.status[-1]}")
check(asked[0]["extra_button"] is None and asked[0]["positive"], "no bypass question without Rk")
check(asked[0]["note"] == STR.AC_LOAD_NOTE + " " + STR.AC_LOAD_NOTE_NO_LOAD, "the note offers no load")
check(asked[0]["toggle"] == STR.AC_LOAD_NO_LOAD, "the No load checkbox")
check(h.mode.menu_state().remove_ac_load, "remove is on")
check(not h.mode.menu_state().set_ac_load or h.mode.menu_state().has_ac_load, "one AC load line: Remove shows")
before = len(asked)
h.mode.set_ac_load_line()
check(len(asked) == before and h.doc.load_line.ac_load == AcLoad(rl_kohm=20.0), "a second one is not asked for")
h.mode.remove_ac_load_line()
check(h.doc.load_line.ac_load is None and h.status[-1] == LINE_REMOVED_AC, "removed")
# while an AC load line goes through the operating point, the point can't be moved, replaced or removed
h.doc.load_line.ac_load = AcLoad(rl_kohm=20.0)
tool, line = h.mode.load_lines, h.doc.load_line
check(line.operating_locked() and tool.operating_locked(), "locked")
before = line.operating_point_plate_V
h.mode.remove_operating_point()
check(line.operating_point_plate_V == before and line.ac_load is not None, "not removed")
tool.set_operating_point(before + 10.0)
tool.set_operating_here(ViewportPoint(0.0, 0.0))
tool.start_pick()
check(line.operating_point_plate_V == before and not tool.picking, "not moved or picked again")
tool.ask_operating_by_parameters()
check(line.operating_point_plate_V == before, "not set by parameters")
state = h.mode.menu_state()
check(not state.select_operating_point and not state.set_operating_by_parameters and not state.remove_operating_point
      and state.remove_ac_load, "the menu items are off; removing the AC load line is on")
h.mode.remove_ac_load_line()
check(not line.operating_locked() and h.mode.menu_state().remove_operating_point, "unlocked without the AC load line")
h.mode.remove_operating_point()
check(line.operating_point_plate_V is None and h.status[-1] == STR.OPERATING_MSG_REMOVED, "removed")
line.operating_point_plate_V = 150.0
# a line with Rk: the question about the bypass
llt.ask_numbers_or_extra = lambda **k: asked.append(k) or NumbersAnswer(numbers=[20.0], used_extra=True)
rk_host = make_host(load_line=LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0, rk_kohm=0.5))
rk_host.doc.load_line.grid_tangents = list(tri.grid_tangents)
check(rk_host.doc.load_line.operating_V() is not None, "the Rk line has a calculated point")
rk_host.mode.set_ac_load_line()
check(asked[-1]["extra_button"] == STR.AC_LOAD_UNBYPASSED, "bypass asked")
check(asked[-1]["note"] == STR.AC_LOAD_NOTE + " " + STR.AC_LOAD_NOTE_NO_LOAD + "\n" + STR.AC_LOAD_NOTE_RK, "its note")
check(rk_host.doc.load_line.ac_load == AcLoad(rl_kohm=20.0, rk_bypassed=False), "the extra button: not bypassed")
check(near(rk_host.doc.load_line.ac_rac_kohm(), 10.5), "Rac with the unbypassed Rk")
# the DC line can't be drawn again while the AC line exists (remove the AC load line first)
asked_replace = []
llt.ask_anyway = lambda **k: asked_replace.append(k) or True
llt.ask_numbers = lambda **k: [300.0, 2.0]
check(not rk_host.mode.menu_state().can_draw and rk_host.mode.menu_state().has_load_line, "Draw is off")
old_line = rk_host.doc.load_line
rk_host.mode.draw_resistor_load_line()
check(rk_host.doc.load_line is old_line and old_line.ac_load is not None and not asked_replace, "nothing replaced")
rk_host.mode.remove_ac_load_line()
check(not rk_host.mode.menu_state().can_draw, "still off: the DC load line is there")

check.finish()
