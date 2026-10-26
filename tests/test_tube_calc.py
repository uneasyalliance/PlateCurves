"""Tests of the small-signal values (pcg/tube_calc.py), their wording (STR.gain and friends) and their rows in the
readout. No Qt.

The curves are an ideal triode with mu = 20 and rp = 10 kilohms: Ib = (Eb + 20 Ec) / 10 milliamps, so every curve has
the slope 0.1 mA/V, and gm = 2 mA/V. The load lines cross the Ec = -2 and Ec = -4 curves (the tangents)."""
import math

from helpers import Checks
from pcg import STR
from pcg.axis_calibration import AxisCalibration as AC
from pcg.document import Document
from pcg.graph_data import graph_data_groups
from pcg.load_line_model import GridTangent, LoadLine
from pcg.tube_calc import bracketing, small_signal

check = Checks()
cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)


def near(a, b, tolerance=1e-9):
    return a is not None and abs(a - b) <= tolerance * max(1.0, abs(b))


# Ra = 20 k, B+ = 300 V: the curves cross at 126.67 V (Ec = -2) and 153.33 V (Ec = -4)
line = LoadLine.resistor(ra_kohm=20.0, b_plus_v=300.0)
line.grid_tangents = [
    GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.1),
    GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.1)]
values = small_signal(line, 140.0)
check(values is not None, "between the tangents")
check(near(values.grid_bias_V, -3.0) and (values.grid_V_first, values.grid_V_second) == (-2.0, -4.0), "Ec")
check(near(values.plate_resistance_kohm, 10.0), "rp")
check(near(values.transconductance_mA_per_V, 2.0), "gm")
check(near(values.amplification_factor, 20.0), "mu")
check(near(values.output_impedance_kohm, 20 / 3), "Zout = rp in parallel with Ra")
check(near(values.unloaded_gain, -20 * 20 / 30), "unloaded gain = -mu Ra / (rp + Ra)")
check(near(values.gain_from_curves, -20 * 20 / 30), "the crossings alone give the same gain")
check(small_signal(line, 380 / 3) is not None and small_signal(line, 460 / 3) is not None, "on a tangent counts")
check(small_signal(line, 120.0) is None and small_signal(line, 200.0) is None, "outside: nothing (no extrapolation)")
check(small_signal(LoadLine.resistor(ra_kohm=20.0, b_plus_v=300.0), 140.0) is None, "no tangents")
one = LoadLine.resistor(ra_kohm=20.0, b_plus_v=300.0)
one.grid_tangents = line.grid_tangents[:1]
check(small_signal(one, 126.0) is None, "one tangent is not enough")

# a constant current line: no Ra, so rp is the output impedance and the gain is -mu
flat = LoadLine.constant_current(current_ma=8.0)
flat.grid_tangents = [
    GridTangent(grid_V=-2.0, plate_V=120.0, slope_mA_per_V=0.1),
    GridTangent(grid_V=-4.0, plate_V=160.0, slope_mA_per_V=0.1)]
values = small_signal(flat, 140.0)
check(near(values.output_impedance_kohm, 10.0) and near(values.unloaded_gain, -20.0), "constant current")
check(near(values.gain_from_curves, -20.0) and near(values.grid_bias_V, -3.0), "and the crossings agree")

# more than two tangents: only the pair around the operating point is used (the others may be anything)
many = LoadLine.resistor(ra_kohm=20.0, b_plus_v=300.0)
many.grid_tangents = [
    GridTangent(grid_V=0.0, plate_V=100.0, slope_mA_per_V=0.5),
    *line.grid_tangents,
    GridTangent(grid_V=-8.0, plate_V=250.0, slope_mA_per_V=0.01)]
pair = bracketing(many.grid_tangents, 140.0)
check(pair is not None and (pair[0].grid_V, pair[1].grid_V) == (-2.0, -4.0), "the neighbors on either side")
check(near(small_signal(many, 140.0).transconductance_mA_per_V, 2.0), "the same values")
check(bracketing(many.grid_tangents, 99.0) is None and bracketing(many.grid_tangents, 251.0) is None, "none outside")
check(bracketing(many.grid_tangents, 250.0)[1].grid_V == -8.0, "the last tangent ends the last pair")

# a slope that is not positive: no plate resistance, so nothing that needs it
flat_curve = LoadLine.resistor(ra_kohm=20.0, b_plus_v=300.0)
flat_curve.grid_tangents = [
    GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.0),
    GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.0)]
values = small_signal(flat_curve, 140.0)
check(values.plate_resistance_kohm is None and values.amplification_factor is None, "no rp, no mu")
check(values.output_impedance_kohm is None and values.unloaded_gain is None, "no Zout, no gain")
check(near(values.gain_from_curves, -20 * 20 / 30) and near(values.grid_bias_V, -3.0), "the rest is there")

# the wording
check(STR.significant(62537.0) == "62500" and STR.significant(0.012345) == "0.0123", "three significant figures")
check(STR.significant(-32.456) == "-32.5" and STR.significant(-0.0) == "0", "negative; no minus zero")
check(STR.significant(1234567.0) == "1230000", "no exponent")
check(STR.gain(-32.5) == f"-32.5 ({STR.significant(20 * math.log10(32.5))} dB)", STR.gain(-32.5))
check(STR.gain(-32.5) == "-32.5 (30.2 dB)" and STR.gain(0.5) == "0.5 (-6.02 dB)", "both on one line")
check(STR.gain(0.0) == "0", "no decibels for no gain")
check(STR.curves_between(-4.0, -6.0) == "-4 V, -6 V", "the curves")

# the readout: the group after the operating point, only when the operating point is between two tangents
line.operating_point_plate_V = 140.0
groups = graph_data_groups(Document(axes=cal, load_line=line))
check([heading for heading, _ in groups][-2:] == [STR.READOUT_HEADING_OPERATING, STR.READOUT_HEADING_SMALL_SIGNAL],
      "after the operating point")
rows = dict(groups[-1][1])
check(rows == {
    STR.READOUT_CURVES: "-2 V, -4 V",
    STR.READOUT_EC: "-3 V",
    STR.READOUT_RP: "10 kΩ",
    STR.READOUT_GM: "2 mA/V",
    STR.READOUT_MU: "20",
    STR.READOUT_ZOUT: "6.67 kΩ",
    STR.READOUT_UNLOADED_GAIN: "-13.3 (22.5 dB)",
    STR.READOUT_CURVE_GAIN: "-13.3 (22.5 dB)"}, rows)
check([name for name, _ in groups[-1][1]][0] == STR.READOUT_CURVES, "the basis comes first")
line.operating_point_plate_V = 300.0  # outside the tangents
check(STR.READOUT_HEADING_SMALL_SIGNAL not in [heading for heading, _ in graph_data_groups(
        Document(axes=cal, load_line=line))], "outside: no group")
line.operating_point_plate_V = None
check(STR.READOUT_HEADING_SMALL_SIGNAL not in [heading for heading, _ in graph_data_groups(
        Document(axes=cal, load_line=line))], "no operating point: no group")
shown = graph_data_groups(Document(axes=cal, load_line=line), operating_preview=140.0)
check(shown[-1][0] == STR.READOUT_HEADING_SMALL_SIGNAL, "the values follow the preview while choosing the point")
flat_rows = dict(small_signal_rows := graph_data_groups(
        Document(axes=cal, load_line=flat_curve), operating_preview=140.0)[-1][1])
check(flat_rows[STR.READOUT_RP] == STR.READOUT_UNAVAILABLE and flat_rows[STR.READOUT_MU] == STR.READOUT_UNAVAILABLE,
      "a value that can't be calculated is a dash")

check.finish()
