#
#  test_swing_limits.py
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

"""Tests of the swing limits (pcg/calc/swing_limits.py): the limits on each side, the largest symmetric swing and input
swing, the line they are measured on (DC, AC, a cathode resistor not bypassed), their rows and explanations in the
readout, the "No load" AC line, the grid current onset in the file, and the maximum swing operating point. No Qt.

The curves are an ideal triode, Ib = (Eb + 20 Ec) / 10 milliamps (every curve has the slope 0.1 mA/V). The load line
Ra = 20 k, B+ = 300 V crosses the curve of Ec at Eb = (300 - 40 Ec) / 3: 100 V for Ec = 0, 126.67 V for -2, 153.33 V for
-4, ..., 300 V (0 mA) for the cutoff curve Ec = -15. An AC line through Eb = 150 V with Rac = 10 k crosses it at
Eb = 112.5 - 10 Ec."""
import json
import types

from helpers import patched, Checks, offered
from qt_stubs import FakeImage

import pcg.ui.tools.load_line_tool as llt
from pcg.core.aliases import ViewportPoint
from pcg import strings as STR
from pcg.calc.swing_limits import Limit, _bounds, dynamic_line, _grid_at, maximum_swing_plate_V, swing_limits
from pcg.core.ac_load_line import AcLoadLine, plate_load_kohm, rac_kohm
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.constants import DEFAULT_GRID_CURRENT_V
from pcg.core.document import Document
from pcg.core.file_validation import validate_document
from pcg.core.filekinds import GRAPH_FILE
from pcg.core.graph_type import GraphType
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.core.mode_id import ModeId
from pcg.presentation.graph_data import graph_data_groups, readout_info
from pcg.ui.dialogs import NumbersAnswer
from pcg.ui.tools.modes import mode_for

check = Checks()
cal = AC(origin_x_px=10, origin_y_px=70, angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)
ONSET = DEFAULT_GRID_CURRENT_V


def near(a, b, tolerance=1e-9):
    return a is not None and abs(a - b) <= tolerance * max(1.0, abs(b))


def dc_line(grids, plate_V=None, rk=0.0):
    """The Ra = 20 k, B+ = 300 V line with tangents at these grid voltages (the ideal triode's crossings)."""
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0, rk_kohm=rk)
    line.tangents.points = [GridTangent(grid_V=g, plate_V=(300 - 40 * g) / 3, slope_mA_per_V=0.1) for g in grids]
    if plate_V is not None and not rk:
        line.operating_point_plate_V = plate_V
    return line


def ac_line(grids, rl=20.0, bypassed=True, plate_V=150.0):
    """The same line with an AC line through Eb = 150 V, and tangents on it at these grid voltages."""
    line = dc_line([], plate_V=plate_V)
    line.ac_load_line = AcLoadLine(rl_kohm=rl, rk_bypassed=bypassed)
    line.ac_load_line.tangents.points = [
        GridTangent(grid_V=g, plate_V=112.5 - 10 * g, slope_mA_per_V=0.1) for g in grids]
    return line


# ---- an Rk that is not bypassed: swings are relative to ground (the next stage's circuit ground)
# On the ideal triode (mu = 20, rp = 10 k) with Ra = 20 k and Rk = 2 k every gain is the degenerated one,
# -mu Ra / (rp + Ra + (mu + 1) Rk) = -400 / 72, and the swing at the output is the plate swing times Ra / (Ra + Rk).
from pcg.calc.distortion import estimate  # noqa: E402
from pcg.calc.swing_limits import output_at  # noqa: E402
from pcg.calc.tube_calc import loaded_gain, small_signal  # noqa: E402
from pcg.core.signal_level import LevelKind, LevelSide, SignalLevel  # noqa: E402

DEGENERATED = -400.0 / 72.0


# ---- the commands, with a fake host


def make_host(**doc_kw):
    h = types.SimpleNamespace(doc=Document(axes=cal, **doc_kw), status=[], scene=None, redraws=0)
    h.view = types.SimpleNamespace(set_picking=lambda on, small_cursor=False: None, viewport_point=lambda point: ViewportPoint(*point),
                                   focus_view=lambda: None)
    h._overlay = types.SimpleNamespace(label_at=lambda pt: None)
    h.show_status_message = h.status.append
    h.show_prompt = lambda text: None
    h.clear_prompt = lambda: None
    h.update_menus = lambda: None
    h.redraw_overlays = lambda: None
    h.image = FakeImage(450, 450)
    h.save = lambda: None
    h._set_modified = lambda m: setattr(h.doc, "modified", m)

    def commit(message=None):
        h.doc.modified = True
        h.status.append(message)

    h.commit = commit
    h.mode = mode_for(ModeId.GRAPH, h)
    h.mode._axis_tool = types.SimpleNamespace(
        picking=False, near_point=None, update_near=lambda pt: None, set_near=lambda which: None,
        cancel=lambda message: None, handle_escape=lambda: False, axis_point_near=lambda pos: None,
        on_click=lambda pt: None)
    return h


####################################################################################################
##  CALCULATED RESULTS  >  Swing limits: calculation
####################################################################################################
def test_grid_voltage_along_the_line():
    # ---- the grid voltage along the line, between the tangents
    line = dc_line([0, -2, -4, -6, -8, -10, -15])
    dyn = dynamic_line(line)
    check(dyn is not None and len(dyn.tangents) == 7, "a dynamic line from the DC line")
    check(near(_grid_at(dyn, 166.0 + 2 / 3), -5.0), "interpolated between -4 and -6")
    check(_grid_at(dyn, 50.0) == 0 and _grid_at(dyn, 400.0) == -15, "the nearest tangent's outside them")

    # ---- the two ends of the swing
    ends = _bounds(dyn, ONSET)
    check(near(ends.down_V, 340 / 3) and ends.down_limit is Limit.GRID_CURRENT, f"down: Ec = -1 at 113.33 V: {ends}")
    check(near(ends.up_V, 300.0) and ends.up_limit is Limit.CUTOFF, "up: the last tangent is the cutoff curve")
    check(near(_bounds(dyn, 0.0).down_V, 100.0), "an onset of 0 V: at the first tangent")
    check(near(_bounds(dyn, -5.0).down_V, 500 / 3), "an onset of -5: at 166.67 V")

    # ---- the swing around an operating point at 166.67 V (Ec = -5, Ib = 6.67 mA)
    values = swing_limits(dyn, 500 / 3, ONSET)
    check(values is not None and near(values.grid_V, -5.0), "the grid voltage there")
    check(near(values.down_V, 160 / 3) and near(values.up_V, 400 / 3), "swing down 53.3 V, up 133 V")
    check(values.limited_by is Limit.GRID_CURRENT and near(values.peak_V, 160 / 3), "limited by grid current, 53.3 V")
    check(near(values.input_down_V, 4.0) and near(values.input_up_V, 10.0) and near(values.input_peak_V, 4.0),
          "the input can rise 4 V (to -1 V) and fall 10 V (to -15 V)")
    check(swing_limits(dyn, 90.0, ONSET) is None and swing_limits(dyn, 301.0, ONSET) is None,
          "nothing outside the tangents")
    at_cutoff_side = swing_limits(dyn, 233 + 1 / 3, ONSET)
    check(at_cutoff_side.limited_by is Limit.CUTOFF and near(at_cutoff_side.peak_V, 200 / 3), "near cutoff: cutoff limits")

    # ---- the tangents end before a limit: they limit it
    short = dynamic_line(dc_line([0, -2, -4, -6]))  # to 180 V, 6 mA: not near cutoff
    ends = _bounds(short, ONSET)
    check(ends.up_limit is Limit.TANGENTS and near(ends.up_V, 180.0), "up: the last tangent, before cutoff")
    values = swing_limits(short, 500 / 3, ONSET)
    check(values.limited_by is Limit.TANGENTS and near(values.peak_V, 40 / 3), "limited by the tangents")
    first_low = dynamic_line(dc_line([-2, -4, -6, -8]))  # the first tangent is already past the onset of -1 V
    ends = _bounds(first_low, ONSET)
    check(ends.down_limit is Limit.TANGENTS and near(ends.down_V, 380 / 3), "down: the first tangent, past the onset")
    all_above = dynamic_line(dc_line([0, -0.5]))
    check(_bounds(all_above, ONSET).down_limit is Limit.GRID_CURRENT, "every tangent in the grid current region")
    check(near(swing_limits(all_above, 103.0, ONSET).peak_V, 0.0), "no swing there")

    # ---- what the tangents have to be
    check(dynamic_line(dc_line([-2])) is None, "one tangent is not enough")
    backwards = dc_line([])
    backwards.tangents.points = [GridTangent(grid_V=-4.0, plate_V=100.0, slope_mA_per_V=0.1),
                               GridTangent(grid_V=-2.0, plate_V=150.0, slope_mA_per_V=0.1)]
    check(dynamic_line(backwards) is None, "the grid voltages must be in order")
    check(dynamic_line(None) is None and dynamic_line(LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)) is None, "none")
    const = LoadLine.constant_current(current_mA=5.0)
    const.tangents.points = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1),
                           GridTangent(grid_V=-4.0, plate_V=150.0, slope_mA_per_V=0.1)]
    ends = _bounds(dynamic_line(const), ONSET)
    check(ends.up_limit is Limit.TANGENTS and near(ends.up_V, 150.0), "a constant current line has no cutoff")

    # ---- an unbypassed cathode resistor: the input is the grid voltage plus the voltage across Rk
    rk_line = dc_line([0, -2, -4, -8], rk=2.0)
    rk_dyn = dynamic_line(rk_line)
    check(rk_dyn.rk_kohm == 2.0, "the DC line with Rk counts as not bypassed")
    with_rk = swing_limits(rk_dyn, 150.0, ONSET)
    up = _bounds(rk_dyn, ONSET).up_V  # (the last tangent: Ec = -8 at 206.67 V)
    here = _grid_at(rk_dyn, 150.0) + 2.0 * rk_line.current_at(150.0)
    fall = here - (_grid_at(rk_dyn, up) + 2.0 * rk_line.current_at(up))
    grid_only = _grid_at(rk_dyn, 150.0) - _grid_at(rk_dyn, up)
    check(near(with_rk.input_up_V, fall) and fall > grid_only, "the feedback widens the input swing")

    # ---- the AC line: its own tangents, its own cutoff
    ac = ac_line([0, -2, -4, -6, -8, -11.25])
    ac_dyn = dynamic_line(ac)
    check(ac_dyn is not None and near(ac_dyn.end_V, 225.0), "the AC line ends at Eb + Ib Rac")
    ends = _bounds(ac_dyn, ONSET)
    check(near(ends.down_V, 122.5) and ends.down_limit is Limit.GRID_CURRENT, "down at Ec = -1")
    check(near(ends.up_V, 225.0) and ends.up_limit is Limit.CUTOFF, "up at cutoff")
    values = swing_limits(ac_dyn, 150.0, ONSET)
    check(near(values.grid_V, -3.75) and near(values.down_V, 27.5) and near(values.up_V, 75.0), "the AC swing")
    check(near(values.input_down_V, 2.75) and near(values.input_up_V, 7.5) and near(values.input_peak_V, 2.75), "input")
    check(dynamic_line(ac_line([])) is None, "an AC line without tangents has no swing")
    no_load_dyn = dynamic_line(ac_line([0, -2], rl=None))
    check(no_load_dyn is not None and near(no_load_dyn.end_V, 300.0), "no load: as steep as Ra alone (Eb + Ib Ra = 300 V)")
    dc_with_ac_but_no_ac_tangents = dc_line([0, -2, -4, -6], plate_V=150.0)
    dc_with_ac_but_no_ac_tangents.ac_load_line = AcLoadLine(rl_kohm=20.0)
    check(dynamic_line(dc_with_ac_but_no_ac_tangents) is None, "with an AC line only its tangents count")

    # ---- the maximum swing: halfway between the ends
    check(near(maximum_swing_plate_V(dyn, ONSET), (340 / 3 + 300.0) / 2), "halfway between 113.3 V and 300 V")
    check(near(maximum_swing_plate_V(short, ONSET), (340 / 3 + 180.0) / 2), "or between where the tangents end")
    check(maximum_swing_plate_V(all_above, ONSET) is None, "no swing: the ends meet")
    swing_there = swing_limits(dyn, maximum_swing_plate_V(dyn, ONSET), ONSET)
    check(near(swing_there.up_V, swing_there.down_V), "equal swing both ways")
    rk_line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=180.0, rk_kohm=2.0)
    rk_line.tangents.points = [
        GridTangent(grid_V=g, plate_V=180 - 22 * (180 + 20 * g) / 32, slope_mA_per_V=0.1) for g in (-2, -4, -6, -8)]
    rk_dyn = dynamic_line(rk_line)
    check(rk_dyn is not None and rk_dyn.rk_kohm == 2.0, "the dynamic line has the Rk")
    rk_plate_V = 125.0  # B+ = 180 V puts the point where -Ec = Rk Ib on the curve of Ec = -5 (Ib = 2.5 mA)
    rk_values = swing_limits(rk_dyn, rk_plate_V, ONSET)
    rk_ends = _bounds(rk_dyn, ONSET)
    check(near(rk_values.output_V, rk_plate_V + 2.0 * rk_line.current_at(rk_plate_V)), "the output voltage from ground")
    check(near(rk_values.up_V, (rk_ends.up_V - rk_plate_V) * 20 / 22), "swing up at the output: Eb swing x Ra / (Ra + Rk)")
    check(near(rk_values.down_V, (rk_plate_V - rk_ends.down_V) * 20 / 22), "swing down at the output")
    check(near(rk_values.up_end_V, output_at(rk_dyn, rk_ends.up_V)), "the end is given at the output too")
    rk_small = small_signal(rk_line, rk_plate_V)
    check(rk_small is not None and near(rk_small.swing_gain, DEGENERATED, 1e-6), f"swing gain {rk_small.swing_gain}")
    rk_estimate = estimate(rk_dyn, rk_plate_V, ONSET, SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 0.5))
    rk_distortion = rk_estimate.distortion if rk_estimate is not None else None
    check(rk_distortion is not None and near(abs(rk_distortion.gain), abs(DEGENERATED), 1e-6),
          "the large-signal gain is the degenerated gain on a linear tube")
    check(rk_estimate is not None and near(rk_estimate.limit_output_peak_V, rk_values.peak_V), "its output limit is the swing")
    rk_ac_line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=180.0, rk_kohm=2.0)
    rk_ac_line.ac_load_line = AcLoadLine(rl_kohm=20.0, rk_bypassed=False)
    rk_ac_line.tangents.points = list(rk_line.tangents.points)
    rk_ac_line.ac_load_line.tangents.points = [  # (the curves meet the AC line, Rac = 12 k through (125 V, 2.5 mA), here)
        GridTangent(grid_V=g, plate_V=(2.5 + 125 / 12 - 2 * g) / (1 / 10 + 1 / 12), slope_mA_per_V=0.1)
        for g in (-3, -4, -5, -6, -7)]
    ac_dyn = dynamic_line(rk_ac_line)
    ac_degenerated = -20.0 * 10.0 / (10.0 + 10.0 + 21.0 * 2.0)
    ac_values = swing_limits(ac_dyn, rk_plate_V, ONSET)
    ac_ends = _bounds(ac_dyn, ONSET)
    check(near(ac_values.up_V, (ac_ends.up_V - rk_plate_V) * 10 / 12), "AC swing up at the output: x (Ra || RL) / Rac")
    ac_estimate = estimate(ac_dyn, rk_plate_V, ONSET, SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 0.5))
    check(ac_estimate is not None and ac_estimate.distortion is not None
          and near(ac_estimate.distortion.gain, ac_degenerated, 1e-6), "the AC large-signal gain is the loaded gain")
    rk_ac_small = small_signal(rk_ac_line, rk_plate_V)
    check(rk_ac_small is not None and near(loaded_gain(rk_ac_small, rk_ac_line), ac_degenerated, 1e-6), "the loaded gain")
    ac_swing = rk_ac_line.ac_swing()
    rac = rk_ac_line.ac_rac_kohm()
    check(ac_swing is not None and near(ac_swing.peak_V, ac_swing.peak_mA * (rac - 2.0)), "the AC peak is at the output")
    check(ac_swing is not None and ac_swing.peak_V < ac_swing.peak_eb_V, "less than the swing at the plate")


####################################################################################################
##  CALCULATED RESULTS  >  Swing limits: texts
####################################################################################################
def test_readout_group():
    # ---- the readout
    doc = Document(axes=cal, load_line=dc_line([0, -2, -4, -6, -8, -10, -15], plate_V=500 / 3))
    groups = {heading: dict(rows) for heading, rows in graph_data_groups(doc)}
    swing_rows = groups[STR.READOUT_HEADING_SWING]
    check(swing_rows == {
        STR.READOUT_SWING_UP: "133 V",
        STR.READOUT_SWING_DOWN: "53.3 V",
        STR.READOUT_SWING_MAX: "53.3 V pk (37.7 V rms)",
        STR.READOUT_SWING_INPUT: "4 V pk (2.83 V rms)",
        STR.READOUT_SWING_LIMITED_BY: STR.READOUT_LIMIT_GRID_CURRENT}, swing_rows)
    check(list(groups)[-1] == STR.READOUT_HEADING_SWING,
          "the last group (no test level: no distortion group)")
    info = readout_info(doc)
    for name in swing_rows:
        check(name in info, f"{name} has an explanation")
    check("= 53.3 V" in info[STR.READOUT_SWING_DOWN].split("\n")[-1], "its numbers")
    check(STR.volts(ONSET) in info[STR.READOUT_SWING_LIMITED_BY], "it says where grid current starts")
    doc.grid_current_V = -0.5
    rows_after = {heading: dict(rows) for heading, rows in graph_data_groups(doc)}
    check(rows_after[STR.READOUT_HEADING_LIMITS] == {STR.READOUT_GRID_CURRENT: "-500 mV"}, "an entered onset: a limit row")
    check(STR.READOUT_GRID_CURRENT in readout_info(doc), "with its explanation")
    check(rows_after[STR.READOUT_HEADING_SWING][STR.READOUT_SWING_DOWN] == "60 V", "and it moves the swing")
    doc.grid_current_V = None
    short_doc = Document(axes=cal, load_line=dc_line([0, -2, -4, -6], plate_V=500 / 3))
    short_info = readout_info(short_doc)[STR.READOUT_SWING_LIMITED_BY]
    check(short_info == STR.READOUT_INFO_LIMITED_TANGENTS_UP, "the tangents end before cutoff: it says so")
    check(STR.READOUT_HEADING_SWING not in {h for h, _ in graph_data_groups(Document(axes=cal, load_line=dc_line([-2])))},
          "no group without two tangents")
    preview = {h: dict(r) for h, r in graph_data_groups(doc, operating_preview=140.0)}
    preview_down = float(preview[STR.READOUT_HEADING_SWING][STR.READOUT_SWING_DOWN].split()[0])
    check(near(preview_down, 26.7, 1e-2), "it follows the preview")


def test_readout_with_an_ac_line():
    # with an AC line the group follows the AC tangents; the Peak swing row of the AC group goes when they give it
    ac_doc = Document(axes=cal, load_line=ac_line([0, -2, -4, -6, -8, -11.25]))
    ac_groups = {h: dict(r) for h, r in graph_data_groups(ac_doc)}
    check(ac_groups[STR.READOUT_HEADING_SWING][STR.READOUT_SWING_DOWN] == "27.5 V", f"AC: {ac_groups}")
    check(STR.READOUT_AC_PEAK not in ac_groups[STR.READOUT_HEADING_AC_LOAD_LINE], "the AC peak swing is replaced")
    check(STR.READOUT_AC_PEAK not in readout_info(ac_doc), "with its explanation")
    no_tangents = Document(axes=cal, load_line=ac_line([]))
    plain_groups = {h: dict(r) for h, r in graph_data_groups(no_tangents)}
    check(STR.READOUT_HEADING_SWING not in plain_groups, "without AC tangents: no swing group")
    check(STR.READOUT_AC_PEAK in plain_groups[STR.READOUT_HEADING_AC_LOAD_LINE], "the AC peak swing stays")
    check(STR.READOUT_AC_PEAK in readout_info(no_tangents), "with its explanation")
    dc_only = ac_line([])
    dc_only.tangents.points = list(dc_line([0, -2, -4, -6]).tangents.points)
    check(STR.READOUT_HEADING_SWING not in {h for h, _ in graph_data_groups(Document(axes=cal, load_line=dc_only))},
          "with an AC line the DC tangents don't give a swing")


def test_no_load():
    # ---- no load
    check(near(plate_load_kohm(20.0, None), 20.0) and near(rac_kohm(20.0, 0.0, AcLoadLine(rl_kohm=None)), 20.0), "Ra alone")
    check(near(rac_kohm(20.0, 1.5, AcLoadLine(rl_kohm=None, rk_bypassed=False)), 21.5), "plus an unbypassed Rk")
    no_load = AcLoadLine(rl_kohm=None)
    check("rl_kohm" not in no_load.to_dict() and AcLoadLine.from_dict(no_load.to_dict()) == no_load, "not saved, read back")
    check(AcLoadLine.from_dict({"rl_kohm": None}) == no_load and AcLoadLine.from_dict({"rl_kohm": 33.0}).rl_kohm == 33.0, "null")
    nl_doc = Document(axes=cal, load_line=ac_line([], rl=None))
    nl_rows = {h: dict(r) for h, r in graph_data_groups(nl_doc)}[STR.READOUT_HEADING_AC_LOAD_LINE]
    check(nl_rows[STR.READOUT_AC_RL] == STR.READOUT_AC_NO_LOAD and nl_rows[STR.READOUT_AC_RAC] == "20 kΩ", nl_rows)
    check(readout_info(nl_doc)[STR.READOUT_AC_RL] == STR.READOUT_INFO_AC_NO_LOAD, "its explanation")
    check("Ra" in readout_info(nl_doc)[STR.READOUT_AC_RAC].split("\n")[-2], "Rac = Ra")


####################################################################################################
##  CALCULATED RESULTS  >  Swing limits: commands and file
####################################################################################################
def test_saved_in_the_file():
    # ---- the files: the grid current onset, and no load
    saved = Document(axes=cal, graph_type=GraphType.TRIODE, image_path="x.png", image_sha256="0" * 64)
    check("grid_current_V" not in saved.to_dict(GRAPH_FILE), "not written unless entered")
    saved.grid_current_V = -0.5
    data = json.loads(json.dumps(saved.to_dict(GRAPH_FILE)))
    check(data["grid_current_V"] == -0.5 and validate_document(data, GRAPH_FILE) == [], "written")
    check(Document.from_dict(data, GRAPH_FILE, "/tmp/a.pcg").grid_current_V == -0.5, "and read back")
    for bad in (0.5, "x", True, float("inf")):
        data["grid_current_V"] = bad
        check(STR.FILE_GRID_CURRENT in validate_document(data, GRAPH_FILE), f"{bad!r} is refused")
    data["grid_current_V"] = 0
    check(validate_document(data, GRAPH_FILE) == [], "zero is allowed")
    data["grid_current_V"] = None
    check(validate_document(data, GRAPH_FILE) == [] and Document.from_dict(data, GRAPH_FILE, "a").grid_current_V is None,
          "null: the default")
    check(Document().grid_current_onset_V() == ONSET == -1.0, "the default is -1 V")

    with_ac = Document(axes=cal, graph_type=GraphType.TRIODE, image_path="x.png", image_sha256="0" * 64,
                       load_line=ac_line([], rl=None))
    data = json.loads(json.dumps(with_ac.to_dict(GRAPH_FILE)))
    check("rl_kohm" not in data["load_line"]["ac_load_line"] and validate_document(data, GRAPH_FILE) == [], "no load")
    check(Document.from_dict(data, GRAPH_FILE, "a").load_line.ac_load_line.rl_kohm is None, "read back")
    data["load_line"]["ac_load_line"]["rl_kohm"] = None
    check(validate_document(data, GRAPH_FILE) == [], "a null RL is no load too")
    const_ac = LoadLine.constant_current(current_mA=5.0)
    const_ac.operating_point_plate_V = 100.0
    const_ac.ac_load_line = AcLoadLine(rl_kohm=None)
    data = json.loads(json.dumps(Document(
        axes=cal, graph_type=GraphType.TRIODE, image_path="x.png", image_sha256="0" * 64,
        load_line=const_ac).to_dict(GRAPH_FILE)))
    check(validate_document(data, GRAPH_FILE) == [STR.FILE_AC_NO_LOAD_CURRENT], "a constant current line needs RL")


def test_ac_dialog():
    # the AC dialog: No load
    asked = []
    with patched(llt, ask_numbers_or_extra=lambda **k: asked.append(k) or NumbersAnswer(numbers=[0.0], used_extra=False, toggled=True)):
        h = make_host(load_line=dc_line([], plate_V=150.0))
        h.mode._set_ac_load_line()
        check(h.doc.load_line.ac_load_line == AcLoadLine(rl_kohm=None), "No load ticked: no RL")
        check(h.status[-1] == STR.AC_LOAD_LINE_MSG_SET.format(rac=STR.kilohms(20.0)), "Rac is Ra")
        asked_before = len(asked)
        h.mode._set_ac_load_line()  # one AC load line: nothing is asked while it is there
        check(len(asked) == asked_before, "no second AC load line")
        llt.ask_numbers_or_extra = lambda **k: asked.append(k) or NumbersAnswer(numbers=[33.0], used_extra=False)
        h.doc.load_line.ac_load_line = None
        h.mode._set_ac_load_line()
        check(h.doc.load_line.ac_load_line == AcLoadLine(rl_kohm=33.0), "a load")
        const_host = make_host(load_line=LoadLine.constant_current(current_mA=5.0))
        const_host.doc.load_line.operating_point_plate_V = 100.0
        const_host.mode._set_ac_load_line()
        check(asked[-1]["toggle"] is None, "a constant current line has no No load")


def test_maximum_swing_operating_point():
    # the maximum swing operating point
    mh = make_host(load_line=dc_line([0, -2, -4, -6, -8, -10, -15]))
    tool = mh.mode._load_lines
    check(near(tool.maximum_swing_V(), (340 / 3 + 300.0) / 2), "the plate voltage of the maximum swing")
    check(offered(mh.mode, STR.MENU_OPERATING_MAX_SWING), "the menu item is on")
    mh.mode._set_operating_point_for_maximum_swing()
    check(near(mh.doc.load_line.operating_point_plate_V, (340 / 3 + 300.0) / 2), "the operating point is there")
    check(mh.status[-1].startswith("Operating point set for maximum swing: "), mh.status[-1])
    mh.doc.load_line.ac_load_line = AcLoadLine(rl_kohm=20.0)
    check(tool.maximum_swing_V() is None and not offered(mh.mode, STR.MENU_OPERATING_MAX_SWING), "locked by an AC line")
    mh.doc.load_line.ac_load_line = None
    check(make_host(load_line=dc_line([-2])).mode._load_lines.maximum_swing_V() is None, "one tangent: none")
    rk_host = make_host(load_line=dc_line([0, -2, -4, -6], rk=2.0))
    check(rk_host.mode._load_lines.maximum_swing_V() is None, "a line with Rk has a calculated point")
    refusing = make_host(load_line=dc_line([0, -2, -4, -6, -8, -10, -15]))
    refusing.mode._set_operating_point_for_maximum_swing()
    check(refusing.doc.load_line.operating_point_plate_V is not None, "set")


test_grid_voltage_along_the_line()
test_readout_group()
test_readout_with_an_ac_line()
test_no_load()
test_saved_in_the_file()
test_ac_dialog()
test_maximum_swing_operating_point()
check.finish()
