#
#  test_tube_calc.py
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

"""Tests of the small-signal values (pcg/calc/tube_calc.py), their wording (STR.gain and friends) and their rows in the
readout. No Qt.

The curves are an ideal triode with mu = 20 and rp = 10 kilohms: Ib = (Eb + 20 Ec) / 10 milliamps, so every curve has
the slope 0.1 mA/V, and gm = 2 mA/V. The load lines cross the Ec = -2 and Ec = -4 curves (the tangents)."""
import math

from helpers import Checks
from pcg import strings as STR
from pcg.core.aliases import ImagePoint
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.presentation.graph_data import graph_data_groups, readout_info
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.calc.tube_calc import _bracketing, small_signal

check = Checks()
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)

SWING_NAMES = {
    STR.READOUT_SWING_UP,
    STR.READOUT_SWING_DOWN,
    STR.READOUT_SWING_MAX,
    STR.READOUT_SWING_INPUT,
    STR.READOUT_SWING_LIMITED_BY}  # (the swing limits have their own tests: tests/test_swing_limits.py)


def groups_of(doc, **kw):
    """The readout's groups without the swing limits (which these tests leave alone)."""
    return [group for group in graph_data_groups(doc, **kw) if group[0] != STR.READOUT_HEADING_SWING]


def info_of(doc, **kw):
    return {name: text for name, text in readout_info(doc, **kw).items() if name not in SWING_NAMES}


def near(a, b, tolerance=1e-9):
    return a is not None and abs(a - b) <= tolerance * max(1.0, abs(b))


from pcg.core.electrical_limits import DefinedLimit

# Tangents on the AC load line only (Ra = 20 k, RL = 20 k: Rac = 10 k; the point at 140 V, 8 mA; the AC line's current
# is 8 - (V - 140) / 10): the same values are found along that line
from dataclasses import replace  # noqa: E402
from pcg.core.ac_load_line import AcLoadLine  # noqa: E402
from pcg.core.graph_type import GraphType  # noqa: E402
from pcg.core.line_with_tangents import LoadLineKind  # noqa: E402


####################################################################################################
##  CALCULATED RESULTS  >  Small-signal values: values
####################################################################################################
def test_values_on_a_20_kilohm_line():
    # Ra = 20 k, B+ = 300 V: the curves cross at 126.67 V (Ec = -2) and 153.33 V (Ec = -4)
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    line.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.1)]
    values = small_signal(line, 140.0)
    check(values is not None, "between the tangents")
    check(near(values.grid_bias_V, -3.0) and tuple(c.grid_V for c in values.curves) == (-2.0, -4.0), "Ec")
    check(near(values.plate_resistance_kohm, 10.0), "rp")
    check(near(values.transconductance_mA_per_V, 2.0), "gm")
    check(near(values.amplification_factor, 20.0), "mu")
    check(near(values.output_impedance_kohm, 20 / 3), "Zout = rp in parallel with Ra")
    check(near(values.small_signal_gain, -20 * 20 / 30), "small-signal gain = -mu Ra / (rp + Ra)")
    check(near(values.swing_gain, -20 * 20 / 30), "the crossings alone give the same gain")
    check(small_signal(line, 380 / 3) is not None and small_signal(line, 460 / 3) is not None, "on a tangent counts")
    check(small_signal(line, 120.0) is None and small_signal(line, 200.0) is None, "outside: nothing (no extrapolation)")
    check(small_signal(LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0), 140.0) is None, "no tangents")
    one = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    one.tangents.marked = line.tangents.marked[:1]
    check(small_signal(one, 126.0) is None, "one tangent is not enough")

    # a constant current line: no Ra, so rp is the output impedance and the gain is -mu
    flat = LoadLine.constant_current(current_mA=8.0)
    flat.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=120.0, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=160.0, slope_mA_per_V=0.1)]
    values = small_signal(flat, 140.0)
    check(near(values.output_impedance_kohm, 10.0) and near(values.small_signal_gain, -20.0), "constant current")
    check(near(values.swing_gain, -20.0) and near(values.grid_bias_V, -3.0), "and the crossings agree")

    # more than two tangents: only the pair around the operating point is used (the others may be anything)
    many = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    many.tangents.marked = [
        GridTangent(grid_V=0.0, plate_V=100.0, slope_mA_per_V=0.5),
        *line.tangents.marked,
        GridTangent(grid_V=-8.0, plate_V=250.0, slope_mA_per_V=0.01)]
    pair = _bracketing(many.tangents.marked, 140.0)
    check(pair is not None and (pair[0].grid_V, pair[1].grid_V) == (-2.0, -4.0), "the neighbors on either side")
    check(near(small_signal(many, 140.0).transconductance_mA_per_V, 2.0), "the same values")
    check(_bracketing(many.tangents.marked, 99.0) is None and _bracketing(many.tangents.marked, 251.0) is None, "none outside")
    check(_bracketing(many.tangents.marked, 250.0)[1].grid_V == -8.0, "the last tangent ends the last pair")


def test_slope_that_is_not_positive():
    # a slope that is not positive: no plate resistance, so nothing that needs it
    flat_curve = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    flat_curve.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.0),
        GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.0)]
    values = small_signal(flat_curve, 140.0)
    check(values.plate_resistance_kohm is None and values.amplification_factor is None, "no rp, no mu")
    check(values.output_impedance_kohm is None and values.small_signal_gain is None, "no Zout, no gain")
    check(near(values.swing_gain, -20 * 20 / 30) and near(values.grid_bias_V, -3.0), "the rest is there")


def test_number_wording():
    # the wording
    check(STR.significant(62537.0) == "62500" and STR.significant(0.012345) == "0.0123", "three significant figures")
    check(STR.significant(-32.456) == "-32.5" and STR.significant(-0.0) == "0", "negative; no minus zero")
    check(STR.significant(1234567.0) == "1230000", "no exponent")
    check(STR.gain(-32.5) == f"-32.5 ({STR.significant(20 * math.log10(32.5))} dB)", STR.gain(-32.5))
    check(STR.gain(-32.5) == "-32.5 (30.2 dB)" and STR.gain(0.5) == "0.5 (-6.02 dB)", "both on one line")
    check(STR.gain(0.0) == "0", "no decibels for no gain")
    check(STR.curves_between(-4.0, -6.0) == "-4 V, -6 V", "the curves")


####################################################################################################
##  CALCULATED RESULTS  >  Small-signal values: rows and explanations
####################################################################################################
def test_readout_group():
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    line.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.1)]
    flat_curve = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    flat_curve.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.0),
        GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.0)]

    # the readout: the group after the operating point, only when the operating point is between two tangents
    line.operating_point_plate_V = 140.0
    groups = groups_of(Document(axes=cal, load_line=line))
    check([heading for heading, _ in groups][-2:] == [STR.READOUT_HEADING_OPERATING, STR.READOUT_HEADING_SMALL_SIGNAL],
          "after the operating point")
    rows = dict(groups[-1][1])
    check(rows == {
        STR.READOUT_INTERPOLATED: "-2 V, -4 V",
        STR.READOUT_Ec: "-3 V",
        STR.READOUT_Rk: "375 Ω",
        STR.READOUT_rp: "10 kΩ",
        STR.READOUT_gm: "2 mA/V",
        STR.READOUT_mu: "20",
        STR.READOUT_Zout: "6.67 kΩ",
        STR.READOUT_SMALL_SIGNAL_GAIN: "-13.3 (22.5 dB)",
        STR.READOUT_SWING_GAIN: "-13.3 (22.5 dB)"}, rows)
    check([name for name, _ in groups[-1][1]][0] == STR.READOUT_INTERPOLATED, "the basis comes first")
    line.operating_point_plate_V = 300.0  # outside the tangents
    check(STR.READOUT_HEADING_SMALL_SIGNAL not in [heading for heading, _ in groups_of(
            Document(axes=cal, load_line=line))], "outside: no group")
    line.operating_point_plate_V = None
    check(STR.READOUT_HEADING_SMALL_SIGNAL not in [heading for heading, _ in groups_of(
            Document(axes=cal, load_line=line))], "no operating point: no group")
    shown = groups_of(Document(axes=cal, load_line=line), operating_preview=140.0)
    check(shown[-1][0] == STR.READOUT_HEADING_SMALL_SIGNAL, "the values follow the preview while choosing the point")
    flat_rows = dict(next(
            group for group in groups_of(Document(axes=cal, load_line=flat_curve), operating_preview=140.0)
            if group[0] == STR.READOUT_HEADING_SMALL_SIGNAL)[1])
    check(flat_rows[STR.READOUT_rp] == STR.READOUT_UNAVAILABLE and flat_rows[STR.READOUT_mu] == STR.READOUT_UNAVAILABLE,
          "a value that can't be calculated is a dash")


def test_values_for_explanations():
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    line.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.1)]
    flat = LoadLine.constant_current(current_mA=8.0)
    flat.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=120.0, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=160.0, slope_mA_per_V=0.1)]

    # the values the explanations and the interpolated tangent use
    values = small_signal(line, 140.0)
    check(near(values.slope_mA_per_V, 0.1) and near(values.fraction, 0.5) and near(values.plate_V, 140.0), "slope, t, Eb")
    check(near(values.curves[0].current_mA, 10.0) and near(values.curves[1].current_mA, 6.0), "each curve's current at Eb")
    check(near(values.curves[0].plate_V, 380 / 3) and near(values.curves[1].plate_V, 460 / 3) and near(values.ra_kohm, 20.0),
          "the crossings, and Ra")
    check(small_signal(flat, 140.0).ra_kohm is None, "no Ra for a constant current line")
    check(STR.operand(-3.0) == "(-3)" and STR.operand(2.5) == "2.5" and STR.operand(0.0) == "0", "negatives in brackets")


def test_info_icon_explanations():
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    line.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.1)]
    flat = LoadLine.constant_current(current_mA=8.0)
    flat.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=120.0, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=160.0, slope_mA_per_V=0.1)]
    flat_curve = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    flat_curve.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.0),
        GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.0)]

    # the explanations behind the info icons: only for calculated rows, with this graph's numbers
    line.operating_point_plate_V = 140.0
    info = info_of(Document(axes=cal, load_line=line))
    check(set(info) == {
        STR.READOUT_Ra,
        STR.READOUT_B_PLUS,
        STR.READOUT_Eb,
        STR.READOUT_Ib,
        STR.READOUT_INTERPOLATED,
        STR.READOUT_Ec,
        STR.READOUT_Rk,
        STR.READOUT_rp,
        STR.READOUT_gm,
        STR.READOUT_mu,
        STR.READOUT_Zout,
        STR.READOUT_SMALL_SIGNAL_GAIN,
        STR.READOUT_SWING_GAIN}, sorted(info))
    check(info[STR.READOUT_Ib] == STR.READOUT_INFO_Ib + "\n" + STR.READOUT_INFO_Ib_NUMBERS.format(
            b_plus="300 V",
            eb="140 V",
            ra="20 kΩ",
            ib="8 mA"), info[STR.READOUT_Ib])
    check(info[STR.READOUT_INTERPOLATED] == STR.READOUT_INFO_INTERPOLATED.format(line=STR.LINE_DC), "names the DC line")
    check(info[STR.READOUT_Ec].endswith(STR.READOUT_INFO_Ec_NUMBERS.format(
            eb="140",
            eb_first="127",
            eb_second="153",
            ec_first="-2",
            ec_first_after="(-2)",
            ec_second="-4",
            t="0.5",
            ec="-3 V")), info[STR.READOUT_Ec])
    check("Ec = -2 + 0.5 × (-4 - (-2)) = -3 V\nwhere:\n    t = (140 - 127) / (153 - 127) = 0.5" in info[STR.READOUT_Ec],
          "no brackets on a negative number that starts a group, brackets after an operator, the Ec layout")
    check(info[STR.READOUT_rp].endswith(STR.READOUT_INFO_rp_NUMBERS.format(slope="0.1 mA/V", rp="10 kΩ")), "rp")
    check(info[STR.READOUT_gm].endswith(STR.READOUT_INFO_gm_NUMBERS.format(
            i_first="10",
            i_second_after="6",
            ec_first="-2",
            ec_second_after="(-4)",
            gm="2 mA/V")), info[STR.READOUT_gm])
    check(info[STR.READOUT_mu].endswith(STR.READOUT_INFO_mu_NUMBERS.format(gm="2", rp="10", mu="20")), "mu")
    check(info[STR.READOUT_Zout].endswith(STR.READOUT_INFO_Zout_NUMBERS.format(rp="10", ra="20", zout="6.67 kΩ")), "Zout")
    check(info[STR.READOUT_SMALL_SIGNAL_GAIN].endswith(STR.READOUT_INFO_SMALL_SIGNAL_GAIN_NUMBERS.format(
            gm_after="2",
            zout="6.67",
            gain="-13.3 (22.5 dB)")), info[STR.READOUT_SMALL_SIGNAL_GAIN])
    check(info[STR.READOUT_SWING_GAIN].endswith(STR.READOUT_INFO_SWING_GAIN_NUMBERS.format(
            eb_first="127",
            eb_second="153",
            ec_first_after="(-2)",
            ec_second="-4",
            gain="-13.3 (22.5 dB)")), info[STR.READOUT_SWING_GAIN])
    shown_info = info_of(Document(axes=cal, load_line=line), operating_preview=300.0)
    check(set(shown_info) == {STR.READOUT_Ra, STR.READOUT_B_PLUS, STR.READOUT_Eb, STR.READOUT_Ib},
          "outside the tangents: no small-signal values")
    check(info[STR.READOUT_Eb] == STR.READOUT_INFO_Eb and info[STR.READOUT_Ra] == STR.READOUT_INFO_Ra, "picked, entered")
    line.operating_point_plate_V = None
    check(set(info_of(Document(axes=cal, load_line=line))) == {STR.READOUT_Ra, STR.READOUT_B_PLUS},
          "no operating point: the load line's values only")
    check(set(info_of(Document(load_line=line), operating_preview=140.0)) == {STR.READOUT_Ra, STR.READOUT_B_PLUS},
          "no axes: the same")
    check(info_of(Document(axes=cal)) == {}, "no load line: none")
    limited = Document(axes=cal, electrical_limits={"power": DefinedLimit(value=12.5), "current": DefinedLimit(value=60.0)})
    check(info_of(limited) == {
        "Max plate dissipation": STR.READOUT_INFO_LIMIT.format(name="max plate dissipation", noun="curve"),
        "Max plate current": STR.READOUT_INFO_LIMIT.format(name="max plate current", noun="line")}, "the limits")
    flat.operating_point_plate_V = 140.0
    flat_info = info_of(Document(axes=cal, load_line=flat))
    check(flat_info[STR.READOUT_Ib] == STR.READOUT_INFO_Ib_CONSTANT, "a constant current line")
    check(flat_info[STR.READOUT_CONSTANT_CURRENT] == STR.READOUT_INFO_CONSTANT_CURRENT and STR.READOUT_Ra not in flat_info,
          "and its own entered value")
    check(flat_info[STR.READOUT_Zout] == STR.READOUT_INFO_Zout_CONSTANT, "Zout is rp alone")
    flat_curve.operating_point_plate_V = 140.0
    dash_info = info_of(Document(axes=cal, load_line=flat_curve))
    check(dash_info[STR.READOUT_rp] == STR.READOUT_INFO_rp, "a value that can't be calculated has no numbers")
    check(dash_info[STR.READOUT_Ec] != STR.READOUT_INFO_Ec, "but the others do")

    only_ac = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    only_ac.operating_point_plate_V = 140.0
    only_ac.ac_load_line = AcLoadLine(rl_kohm=20.0)
    check(small_signal(only_ac, 140.0) is None, "an AC line without tangents: nothing")
    only_ac.ac_load_line.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=120.0, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=160.0, slope_mA_per_V=0.1)]
    from_ac = small_signal(only_ac, 140.0)
    check(from_ac is not None and from_ac.source is LoadLineKind.AC, "calculated from the AC tangents")
    check(near(from_ac.grid_bias_V, -3.0) and near(from_ac.cathode_resistance_kohm, 0.375), "Ec and Rk = 3 V / 8 mA")
    check(near(from_ac.plate_resistance_kohm, 10.0) and near(from_ac.transconductance_mA_per_V, 4.0), "rp and gm")
    check(near(from_ac.amplification_factor, 40.0) and near(from_ac.small_signal_gain, -4 * 20 / 3), "mu and the gain")
    check(small_signal(only_ac, 100.0) is None and small_signal(only_ac, 170.0) is None, "still no extrapolation")
    check(small_signal(only_ac, 140.0).source is LoadLineKind.AC and small_signal(line, 140.0).source is LoadLineKind.DC, "source")
    only_ac.tangents.marked = list(line.tangents.marked)
    check(small_signal(only_ac, 140.0).source is LoadLineKind.DC, "the DC tangents come first when they can be used")
    only_ac.tangents.marked = [GridTangent(grid_V=-4.0, plate_V=380 / 3, slope_mA_per_V=0.1),
                             GridTangent(grid_V=-2.0, plate_V=460 / 3, slope_mA_per_V=0.1)]
    check(small_signal(only_ac, 140.0).source is LoadLineKind.AC, "DC tangents out of order: the AC ones")
    only_ac.tangents.marked = []
    good_ac = list(only_ac.ac_load_line.tangents.marked)
    only_ac.ac_load_line.tangents.marked = [replace(good_ac[0], grid_V=-4.0), replace(good_ac[1], grid_V=-2.0)]
    check(small_signal(only_ac, 140.0) is None, "AC tangents out of order too: nothing")
    only_ac.ac_load_line.tangents.marked = good_ac
    shown = info_of(Document(axes=cal, load_line=only_ac))
    check(shown[STR.READOUT_INTERPOLATED] == STR.READOUT_INFO_INTERPOLATED.format(line=STR.LINE_AC)
          + STR.READOUT_INFO_INTERPOLATED_AC, "the explanation names the AC line and why")
    check(STR.READOUT_Rk in shown and STR.READOUT_gm in shown, "the readout has the small-signal rows")
    check(shown[STR.READOUT_SWING_GAIN].startswith(STR.READOUT_INFO_SWING_GAIN_AC),
          "the swing gain is read along the AC line, so it is checked against the loaded gain")
    dc_line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    dc_line.tangents.marked = list(line.tangents.marked)
    dc_line.operating_point_plate_V = 140.0
    dc_shown = info_of(Document(axes=cal, load_line=dc_line))
    check(dc_shown[STR.READOUT_SWING_GAIN].startswith(STR.READOUT_INFO_SWING_GAIN),
          "the DC tangents: checked against the small-signal gain")


def test_constant_current_line_has_no_ra():
    flat = LoadLine.constant_current(current_mA=8.0)
    flat.tangents.marked = [
        GridTangent(grid_V=-2.0, plate_V=120.0, slope_mA_per_V=0.1),
        GridTangent(grid_V=-4.0, plate_V=160.0, slope_mA_per_V=0.1)]

    # ---- a constant current load line has no Ra, so the loaded gain's explanation can't name one
    with_load = LoadLine.constant_current(current_mA=8.0)
    with_load.tangents.marked = list(flat.tangents.marked)
    with_load.operating_point_plate_V = 140.0
    with_load.ac_load_line = AcLoadLine(rl_kohm=20.0)
    current_info = info_of(Document(axes=cal, load_line=with_load))
    check(current_info[STR.READOUT_AC_GAIN].startswith(STR.READOUT_INFO_AC_GAIN_CURRENT),
          f"it names RL alone {current_info[STR.READOUT_AC_GAIN]!r}")
    check(STR.READOUT_Ra not in current_info and STR.READOUT_AC_RAC in current_info, "(and there is no Ra row)")
    pentode_info = info_of(Document(axes=cal, load_line=with_load, graph_type=GraphType.PENTODE))
    check(pentode_info[STR.READOUT_AC_GAIN].startswith(STR.READOUT_INFO_AC_GAIN_PENTODE_CURRENT), "a pentode too")


test_values_on_a_20_kilohm_line()
test_slope_that_is_not_positive()
test_number_wording()
test_readout_group()
test_values_for_explanations()
test_info_icon_explanations()
test_constant_current_line_has_no_ra()
check.finish()
