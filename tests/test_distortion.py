#
#  test_distortion.py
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

"""Tests of the distortion estimate (pcg/calc/distortion.py): the fit of the transfer curve through the grid voltage
tangents, the harmonics of a sine wave through it (against hand-calculated values), the levels (input or output, peak
or RMS, none set, too large), and a straight (ideal) triode that has none. No Qt.

The made-up curve: the plate voltage 150 V + y for the input voltage -4 V + x, with y = a1 x + a2 x^2 + a3 x^3 + a4 x^4.
For a sine wave x = A sin(t): the fundamental is a1 A + 3/4 a3 A^3, H2 is |a2 A^2 + a4 A^4| / 2, H3 is |a3 A^3| / 4 and
H4 is |a4 A^4| / 8."""
import json
import math
import types

from helpers import patched, Checks, offered
from qt_stubs import FakeImage

import pcg.ui.tools.load_line_tool as llt
from pcg.core.aliases import ImagePoint, ViewportPoint
from pcg import strings as STR
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.core.file_validation import validate_document
from pcg.core.filekinds import GRAPH_FILE
from pcg.core.graph_type import GraphType
from pcg.core.mode_id import ModeId
from pcg.presentation import distortion_data
from pcg.presentation.idle_hint import idle_hint
from pcg.presentation.graph_data import distortion_estimate, distortion_possible, graph_data_groups, readout_info
from pcg.ui.level_dialog import LevelAnswer
from pcg.ui.tools.modes import mode_for
from pcg.calc import distortion
from pcg.calc.distortion import MAX_DEGREE, _analyze, estimate, _fundamental_V, _input_peak_for_output, possible, _transfer
from pcg.calc.swing_limits import DynamicLine, dynamic_line
from pcg.core.constants import DEFAULT_GRID_CURRENT_V
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.core.signal_level import LevelKind, LevelSide, SignalLevel

check = Checks()
ONSET = DEFAULT_GRID_CURRENT_V


def near(a, b, tolerance=1e-9):
    return a is not None and abs(a - b) <= tolerance * max(1.0, abs(b))


def made_up(xs, a1=-10.0, a2=0.5, a3=0.0, a4=0.0):
    """A line (current 300 - Eb... only the tangents matter) with a tangent at each input voltage -4 + x."""
    tangents = tuple(
            GridTangent(grid_V=-4.0 + x, plate_V=150.0 + a1 * x + a2 * x ** 2 + a3 * x ** 3 + a4 * x ** 4,
                        slope_mA_per_V=0.1)
            for x in xs)
    return DynamicLine(tangents=tangents, current_at=lambda plate_V: 1.0, end_V=None, rk_kohm=0.0)


level = 3.0

# ---- the readout: a line with the made-up tangents
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


def line_with(xs, **coefficients):
    """The Ra = 20 k, B+ = 300 V line, tangents as in `made_up`, the operating point at 150 V (where x = 0)."""
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    line.tangents.marked = list(made_up(xs, **coefficients).tangents)
    line.operating_point_plate_V = 150.0
    return line


def readout(doc):
    return {heading: dict(rows) for heading, rows in graph_data_groups(doc)}


TEST_LEVEL = SignalLevel(LevelSide.OUTPUT, LevelKind.PEAK, 5.0)


# ---- the command, with a fake host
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
    return h


####################################################################################################
##  CALCULATED RESULTS  >  Distortion: calculation
####################################################################################################
def test_three_points():
    # ---- three points: a parabola, H2 only
    dyn = made_up([4, 0, -4])
    curve = _transfer(dyn, 150.0)
    check(curve is not None and curve.degree == 2, "three points: degree 2")
    check(near(curve.coefficients[1], -10.0) and near(curve.coefficients[2], 0.5), f"coefficients {curve.coefficients}")
    result = _analyze(curve, 2.0)
    check(near(result.output_peak_V, 20.0) and near(result.gain, -10.0), f"gain {result.gain} out {result.output_peak_V}")
    check(len(result.harmonics) == 1 and near(result.harmonics[0], 0.05), f"H2 {result.harmonics}")
    check(near(result.thd, 0.05), "THD = H2")
    check(near(_analyze(curve, 4.0).harmonics[0], 0.1), "H2 grows with the level")


def test_five_points():
    # ---- five points: an exact fourth degree curve
    a1, a2, a3, a4 = -10.0, 0.5, 0.1, -0.02
    dyn = made_up([4, 2, 0, -2, -4], a1=a1, a2=a2, a3=a3, a4=a4)
    curve = _transfer(dyn, 150.0)
    check(curve.degree == 4 == MAX_DEGREE, "five points: degree 4")
    for got, want in zip(curve.coefficients[1:], (a1, a2, a3, a4)):
        check(near(got, want, 1e-7), f"coefficient {got} vs {want}")
    result = _analyze(curve, level)
    fundamental = abs(a1 * level + 0.75 * a3 * level ** 3)
    h2 = abs(a2 * level ** 2 + a4 * level ** 4) / 2
    h3 = abs(a3 * level ** 3) / 4
    h4 = abs(a4 * level ** 4) / 8
    check(near(result.output_peak_V, fundamental, 1e-7), f"fundamental {result.output_peak_V} vs {fundamental}")
    check(len(result.harmonics) == 3, "H2, H3, H4")
    for got, want in zip(result.harmonics, (h2, h3, h4)):
        check(near(got, want * 1 / fundamental, 1e-7), f"harmonic {got} vs {want / fundamental}")
    check(near(result.thd, math.hypot(h2, h3, h4) / fundamental, 1e-7), "THD from the three")
    check(result.gain < 0, "inverting")
    check(near(_fundamental_V(curve, level), fundamental, 1e-7), "fundamental_V")

    # ---- more than five points: fitted, and a curve of degree 4 is found exactly
    dyn = made_up([4, 3, 2, 1, 0, -1, -2, -3, -4], a1=a1, a2=a2, a3=a3, a4=a4)
    curve = _transfer(dyn, 150.0)
    check(curve.degree == 4 and all(near(g, w, 1e-6) for g, w in zip(curve.coefficients[1:], (a1, a2, a3, a4))),
          f"nine points: {curve.coefficients}")

    # ---- too few points: nothing
    check(_transfer(made_up([4, -4]), 150.0) is None, "two points: no estimate")
    check(_transfer(made_up([4, -4, -4.000001]), 150.0) is None, "points too close to fit: no estimate")

    # ---- the output level that gives an input peak, and back
    curve = _transfer(made_up([4, 2, 0, -2, -4], a1=a1, a2=a2, a3=a3, a4=a4), 150.0)
    found = _input_peak_for_output(curve, _fundamental_V(curve, 2.5), 4.0)
    check(near(found, 2.5, 1e-7), f"input for output {found}")
    check(_input_peak_for_output(curve, 1000.0, 4.0) is None, "an output that is too large")


def test_ideal_triode():
    # ---- an ideal triode (a straight transfer): no distortion; the levels
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    line.tangents.marked = [GridTangent(grid_V=g, plate_V=(300 - 40 * g) / 3, slope_mA_per_V=0.1)
                          for g in (0, -2, -4, -6, -8, -10, -15)]
    dyn = dynamic_line(line)
    plate = 200.0  # (grid voltage -7.5 V; 13.33 V of plate per volt)
    swing = estimate(dyn, plate, ONSET, SignalLevel(LevelSide.OUTPUT, LevelKind.PEAK, 10.0))
    check(swing is not None and not swing.too_large(), "an output level")
    check(possible(dyn, plate, ONSET) and not possible(dyn, 50.0, ONSET), "possible only inside the tangents")
    check(swing.distortion.thd < 1e-9, f"straight: THD {swing.distortion.thd}")
    check(near(swing.distortion.gain, -40 / 3, 1e-9), f"straight: gain {swing.distortion.gain}")
    check(near(swing.distortion.output_peak_V, swing.level.value, 1e-6), "the output level is the level")
    check(near(swing.input_peak_V * 40 / 3, swing.level.value, 1e-6), f"input level {swing.input_peak_V}")

    given = estimate(dyn, plate, ONSET, SignalLevel(LevelSide.INPUT, LevelKind.RMS, 1.0))
    check(near(given.input_peak_V, math.sqrt(2)), "input RMS 1 V = 1.414 V peak")
    check(near(given.distortion.output_peak_V, math.sqrt(2) * 40 / 3, 1e-6), "output = 13.33 x input")
    output = estimate(dyn, plate, ONSET, SignalLevel(LevelSide.OUTPUT, LevelKind.RMS, 5.0))
    check(near(output.distortion.output_peak_V, 5.0 * math.sqrt(2), 1e-6), "output RMS 5 V")
    check(near(output.input_peak_V, 5.0 * math.sqrt(2) * 3 / 40, 1e-6), "and the input it needs")

    big_input = estimate(dyn, plate, ONSET, SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 100.0))
    check(big_input.too_large() and near(big_input.input_peak_V, 100.0), "an input beyond the swing: too large")
    big_output = estimate(dyn, plate, ONSET, SignalLevel(LevelSide.OUTPUT, LevelKind.PEAK, 500.0))
    check(big_output.too_large() and big_output.input_peak_V is None, "an output beyond the swing: too large")
    at_limit = estimate(dyn, plate, ONSET, SignalLevel(LevelSide.INPUT, LevelKind.PEAK, big_input.limit_input_peak_V))
    check(not at_limit.too_large(), "exactly the limit is possible")

    # ---- nothing to estimate
    few = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    few.tangents.marked = line.tangents.marked[:2]
    check(estimate(dynamic_line(few), 110.0, ONSET, None) is None, "two tangents: nothing")
    check(estimate(dyn, 50.0, ONSET, None) is None, "the operating point outside the tangents: nothing")

    # ---- an unbypassed Rk: the input includes its voltage, so the gain is smaller
    with_rk = DynamicLine(tangents=dyn.tangents, current_at=lambda plate_V: (300 - plate_V) / 20.0, end_V=None, rk_kohm=1.0)
    without = DynamicLine(tangents=dyn.tangents, current_at=lambda plate_V: (300 - plate_V) / 20.0, end_V=None, rk_kohm=0.0)
    level_in = SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 0.5)
    gain_rk = abs(estimate(with_rk, plate, ONSET, level_in).distortion.gain)
    gain_plain = abs(estimate(without, plate, ONSET, level_in).distortion.gain)
    check(gain_rk < gain_plain, f"Rk lowers the gain ({gain_rk} < {gain_plain})")


def test_bad_fit_and_estimate():
    # RI#3: a fit through points with the same input voltage twice has no single answer
    check(distortion._fit([1.0, 1.0, 2.0], [0.0, 1.0, 2.0], 2) is None, "a singular fit gives no answer")


####################################################################################################
##  CALCULATED RESULTS  >  Distortion: texts
####################################################################################################
def test_readout_texts():
    a1, a2, a3, a4 = -10.0, 0.5, 0.1, -0.02

    # ---- the texts
    check(STR.percent(0.0052) == "0.52 %" and STR.percent(0.123) == "12 %" and STR.percent(0) == "0 %", "percent")
    check(STR.percent(0.00001) == "0.001 %" and STR.percent(0.5) == "50 %", "percent, small and large")
    check(len(distortion_data._HARMONIC_NAMES) == MAX_DEGREE - 1, "a name for every harmonic from the 2nd to the highest")
    check(distortion_data._peak_text(math.sqrt(2)) == "1.41 V pk (1 V rms)", "a level as peak and RMS")
    rms_level = SignalLevel(LevelSide.OUTPUT, LevelKind.RMS, 5.0)
    check(distortion_data.level_label(rms_level) == "Output 5 V rms (7.07 V pk)", distortion_data.level_label(rms_level))
    check(distortion_data.level_label(SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 1.0)) == "Input 1 V pk (707 mV rms)",
          "a peak level")
    five = Document(axes=cal, load_line=line_with([4, 2, 0, -2, -4], a1=a1, a2=a2, a3=a3, a4=a4))
    check(STR.READOUT_HEADING_DISTORTION not in readout(five), "no test level: no group")
    check(STR.READOUT_DIST_INPUT not in readout_info(five) and distortion_estimate(five) is None, "and no explanations")
    check(distortion_possible(five), "but it is possible")
    five.distortion_level = TEST_LEVEL
    rows = readout(five)[STR.READOUT_HEADING_DISTORTION]
    used = distortion_estimate(five)
    check(used is not None and used.level == TEST_LEVEL, "the level set")
    check(list(rows) == [STR.READOUT_DIST_INPUT, STR.READOUT_DIST_OUTPUT, STR.READOUT_DIST_GAIN, STR.READOUT_DIST_H2,
                         STR.READOUT_DIST_H3, STR.READOUT_DIST_H4, STR.READOUT_DIST_THD], f"five tangents: {list(rows)}")
    check(rows[STR.READOUT_DIST_THD] == STR.percent(used.distortion.thd), "THD")
    check(rows[STR.READOUT_DIST_OUTPUT] == distortion_data._peak_text(used.distortion.output_peak_V), "output level")
    check(rows[STR.READOUT_DIST_GAIN] == STR.gain(used.distortion.gain), "gain")
    check(near(used.distortion.output_peak_V, 5.0, 1e-6), "the output level is the level")
    info = readout_info(five)
    for name in rows:
        check(name in info, f"{name} has an explanation")
    check("Output 5 V pk" in info[STR.READOUT_DIST_INPUT], "it says the level was set")
    check(STR.READOUT_INFO_DIST_MORE.format(most=5) not in info[STR.READOUT_DIST_H2], "five tangents: nothing more to add")
    check("= " + STR.percent(used.distortion.harmonics[0]) in info[STR.READOUT_DIST_H2].split("\n")[-1], "H2 numbers")

    four = Document(axes=cal, load_line=line_with([4, 0, -2, -4], a1=a1, a2=a2, a3=a3, a4=a4),
                    distortion_level=TEST_LEVEL)
    check(list(readout(four)[STR.READOUT_HEADING_DISTORTION])[3:] == [
            STR.READOUT_DIST_H2,
            STR.READOUT_DIST_H3,
            STR.READOUT_DIST_THD], "four tangents: H2 and H3")
    check(STR.READOUT_INFO_DIST_MORE.format(most=5) in readout_info(four)[STR.READOUT_DIST_H2], "and says more would help")
    three = Document(axes=cal, load_line=line_with([4, 0, -4]), distortion_level=TEST_LEVEL)
    check(list(readout(three)[STR.READOUT_HEADING_DISTORTION])[3:] == [STR.READOUT_DIST_H2, STR.READOUT_DIST_THD],
          "three tangents: H2 only")
    two = Document(axes=cal, load_line=line_with([4, -4]), distortion_level=TEST_LEVEL)
    check(STR.READOUT_HEADING_DISTORTION not in readout(two) and not distortion_possible(two), "two tangents: no group")
    no_point = Document(axes=cal, load_line=line_with([4, 0, -4]), distortion_level=TEST_LEVEL)
    no_point.load_line.operating_point_plate_V = None
    check(STR.READOUT_HEADING_DISTORTION not in readout(no_point), "no operating point: no group")

    five.distortion_level = SignalLevel(LevelSide.INPUT, LevelKind.RMS, 1.0)
    rows = readout(five)[STR.READOUT_HEADING_DISTORTION]
    check(rows[STR.READOUT_DIST_INPUT] == distortion_data._peak_text(math.sqrt(2)), f"input RMS 1 V: {rows}")
    check("Input 1 V rms (1.41 V pk)" in readout_info(five)[STR.READOUT_DIST_INPUT], "the info says the level was set")
    five.distortion_level = SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 100.0)
    rows = readout(five)[STR.READOUT_HEADING_DISTORTION]
    check(rows == {STR.READOUT_DIST_LEVEL: STR.READOUT_DIST_TOO_LARGE}, f"too large: only the reason ({rows})")
    check(list(readout_info(five)) .count(STR.READOUT_DIST_LEVEL) == 1 and "100 V pk" in readout_info(five)[
            STR.READOUT_DIST_LEVEL], "and its explanation")
    boxes = distortion_data.level_boxes(distortion_estimate(five))
    check(boxes.warning.startswith(STR.DIST_TOO_LARGE_WARNING.split("{")[0]), "the popup warns (and allows it)")
    check(boxes.texts == ("100", "70.7", "", ""), f"an input beyond the limits: no output boxes {boxes.texts}")
    output_5 = distortion_estimate(five, level=SignalLevel(LevelSide.OUTPUT, LevelKind.PEAK, 5.0))
    boxes = distortion_data.level_boxes(output_5)
    check(not boxes.warning and boxes.texts[2:] == ("5", "3.54"), f"the entered output level stays: {boxes.texts}")
    check(boxes.texts[:2] == (STR.significant(output_5.distortion.input_peak_V),
                              STR.significant(output_5.distortion.input_peak_V / math.sqrt(2))),
          f"the input boxes show what it needs: {boxes.texts}")
    output_500 = distortion_estimate(five, level=SignalLevel(LevelSide.OUTPUT, LevelKind.RMS, 500.0))
    boxes = distortion_data.level_boxes(output_500)
    check(boxes.warning and boxes.texts == ("", "", "707", "500"), f"an output beyond the limits: no input {boxes.texts}")
    input_rms = distortion_estimate(five, level=SignalLevel(LevelSide.INPUT, LevelKind.RMS, 1.0))
    boxes = distortion_data.level_boxes(input_rms)
    check(not boxes.warning and boxes.texts[:2] == ("1.41", "1"), f"input RMS: {boxes.texts}")
    check(distortion_data.level_boxes(None) == distortion_data.LevelBoxes(texts=("", "", "", ""), warning=""), "nothing")
    for index in range(4):
        again = distortion_data.level_in_box(index, 2.0)
        check(again.value == 2.0, f"box {index} keeps the number")
    check(distortion_data.level_in_box(1, 2.0) == SignalLevel(LevelSide.INPUT, LevelKind.RMS, 2.0), "box 1: input RMS")
    check(distortion_data.level_in_box(2, 2.0) == SignalLevel(LevelSide.OUTPUT, LevelKind.PEAK, 2.0), "box 2: output peak")

    check(distortion_estimate(Document(axes=cal, load_line=line_with([]), distortion_level=TEST_LEVEL)) is None,
          "no tangents")


def test_hint_in_the_instructions():
    # the hint in the instructions
    hint_doc = Document(axes=cal, load_line=line_with([4, 0, -4]))
    check(idle_hint(hint_doc, image_open=True) == STR.HINT_DISTORTION_LEVEL, "no level yet: the hint asks for it")
    hint_doc.distortion_level = TEST_LEVEL
    check(idle_hint(hint_doc, image_open=True) == STR.HINT_LOAD_LINE, "once it is set: the usual hint")
    check(idle_hint(Document(axes=cal, load_line=line_with([4, -4])), image_open=True) == STR.HINT_LOAD_LINE,
          "two tangents: the usual hint")


####################################################################################################
##  CALCULATED RESULTS  >  Distortion: command and popup
####################################################################################################
def test_level_in_the_file():
    a1, a2, a3, a4 = -10.0, 0.5, 0.1, -0.02

    # ---- the file
    saved = Document(axes=cal, graph_type=GraphType.TRIODE, image_path="x.png", image_sha256="0" * 64)
    check("distortion_level" not in saved.to_dict(GRAPH_FILE), "not written unless set")
    saved.distortion_level = SignalLevel(LevelSide.OUTPUT, LevelKind.RMS, 3.5)
    data = json.loads(json.dumps(saved.to_dict(GRAPH_FILE)))
    check(data["distortion_level"] == {"side": "output", "kind": "rms", "value": 3.5}, f"written: {data}")
    check(validate_document(data, GRAPH_FILE) == [], "valid")
    check(Document.from_dict(data, GRAPH_FILE, "/tmp/a.pcg").distortion_level == saved.distortion_level, "read back")
    for bad in ("x", 5, {"side": "input", "kind": "peak"}, {"side": "in", "kind": "peak", "value": 1.0},
                {"side": "input", "kind": "mean", "value": 1.0}, {"side": "input", "kind": "peak", "value": 0},
                {"side": "input", "kind": "peak", "value": -1.0}, {"side": "input", "kind": "peak", "value": True},
                {"side": "input", "kind": "peak", "value": "1"}, {"side": "input", "kind": "peak", "value": float("inf")}):
        data["distortion_level"] = bad
        check(STR.FILE_DISTORTION_LEVEL in validate_document(data, GRAPH_FILE), f"{bad!r} is refused")
    data["distortion_level"] = None
    check(validate_document(data, GRAPH_FILE) == [], "null: none")
    check(Document.from_dict(data, GRAPH_FILE, "a").distortion_level is None, "and reads as none")
    del data["distortion_level"]
    check(validate_document(data, GRAPH_FILE) == [], "absent: none")

    asked = []
    reply = [None]
    with patched(llt, ask_signal_level=lambda **k: asked.append(k) or reply[0]):
        host = make_host(load_line=line_with([4, 0, -2, -4], a1=a1, a2=a2, a3=a3, a4=a4))
        check(offered(host.mode, STR.MENU_DISTORTION_LEVEL), "the command is enabled with three or more tangents")
        check(not offered(make_host(load_line=line_with([4, -4])).mode, STR.MENU_DISTORTION_LEVEL), "not with two")
        check(not offered(make_host(load_line=LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)).mode, STR.MENU_DISTORTION_LEVEL),
              "not without tangents")
        host.mode._set_distortion_level()
        check(len(asked) == 1 and host.doc.distortion_level is None and not host.status, "cancelled: nothing changes")
        check(asked[0]["start"] is None, "no level yet: the popup starts empty")
        boxes = asked[0]["describe"](SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 1.0))
        check(not boxes.warning and boxes.texts[:2] == ("1", "0.707"), f"the describe function: {boxes}")
        new_level = SignalLevel(LevelSide.INPUT, LevelKind.RMS, 1.0)
        reply[0] = LevelAnswer(level=new_level)
        host.mode._set_distortion_level()
        check(host.doc.distortion_level == new_level and host.doc.modified, "a level is set")
        check(host.status[-1] == STR.DIST_MSG_SET.format(level="Input 1 V rms (1.41 V pk)"), host.status[-1])
        host.status.clear()
        host.mode._set_distortion_level()
        check(asked[-1]["start"] == new_level, "the next time the popup starts from it")
        check(not host.status, "the same level again: no change message")
        reply[0] = LevelAnswer(level=None)
        host.mode._set_distortion_level()
        check(host.doc.distortion_level is None and host.status[-1] == STR.DIST_MSG_REMOVED, "the level removed")
        host.status.clear()
        host.mode._set_distortion_level()
        check(not host.status, "no level again: no change message")


test_three_points()
test_five_points()
test_ideal_triode()
test_bad_fit_and_estimate()
test_readout_texts()
test_hint_in_the_instructions()
test_level_in_the_file()
check.finish()
