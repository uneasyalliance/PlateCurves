#
#  test_pentode.py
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

"""A pentode graph: no plate resistance, amplification factor or output impedance (not reliable); the unloaded gain is
the usual approximation -gm Ra and the loaded gain -gm R (with an Rk that is not bypassed: -gm R / (1 + gm Rk))."""

from dataclasses import replace

from helpers import Checks

from pcg import strings as STR
from pcg.core.aliases import ImagePoint
from pcg.core.ac_load_line import AcLoadLine
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.presentation.graph_data import graph_data_groups, readout_info
from pcg.core.graph_type import GraphType
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.calc.tube_calc import loaded_gain, small_signal

check = Checks()
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)
TANGENTS = [GridTangent(grid_V=-2.0, plate_V=380 / 3, slope_mA_per_V=0.1),
            GridTangent(grid_V=-4.0, plate_V=460 / 3, slope_mA_per_V=0.1)]


def near(a, b, tolerance=1e-9):
    return a is not None and abs(a - b) <= tolerance * max(1.0, abs(b))


def line_with(ac=None, rk=0.0):
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0, rk_kohm=rk)
    line.tangents.marked = list(TANGENTS)
    if not rk:
        line.operating_point_plate_V = 140.0
    line.ac_load_line = ac
    return line


def document(line, graph_type):
    return Document(axes=cal, load_line=line, graph_type=graph_type)


####################################################################################################
##  CALCULATED RESULTS  >  Small-signal values: pentode
####################################################################################################
def test_calculated_values():
    # ---- the values: gm as for a triode, the gain -gm Ra, nothing from rp
    pentode = small_signal(line_with(), 140.0, GraphType.PENTODE)
    triode = small_signal(line_with(), 140.0)
    check(pentode.plate_resistance_kohm is None and pentode.amplification_factor is None, "no rp, no mu")
    check(pentode.output_impedance_kohm is None, "no Zout")
    check(near(pentode.transconductance_mA_per_V, 2.0) and near(pentode.swing_gain, triode.swing_gain), "gm, swing gain")
    check(near(pentode.small_signal_gain, -40.0), "A = -gm Ra = -2 x 20")
    check(triode.plate_resistance_kohm is not None and near(triode.small_signal_gain, -40.0 / 3), "a triode as before")
    const = LoadLine.constant_current(current_mA=5.0)
    const.tangents.marked = list(TANGENTS)
    check(small_signal(const, 140.0, GraphType.PENTODE).small_signal_gain is None, "constant current: no Ra, no gain")

    # ---- the loaded gain
    check(loaded_gain(pentode, line_with()) is None, "no AC load line: none")
    ac = AcLoadLine(rl_kohm=20.0)
    check(near(loaded_gain(pentode, line_with(ac)), -20.0), "-gm (Ra || RL) = -2 x 10")
    rk_line = line_with(AcLoadLine(rl_kohm=20.0, rk_bypassed=False), rk=0.5)
    point = rk_line.operating_V()
    rk_values = small_signal(rk_line, point, GraphType.PENTODE)
    gm = rk_values.transconductance_mA_per_V
    check(near(loaded_gain(rk_values, rk_line), -gm * 10.0 / (1.0 + gm * 0.5)), "unbypassed Rk: -gm R / (1 + gm Rk)")
    rk_line.ac_load_line = AcLoadLine(rl_kohm=20.0)
    check(near(loaded_gain(rk_values, rk_line), -gm * 10.0), "bypassed Rk: no effect")
    const.operating_point_plate_V = 140.0
    const.ac_load_line = AcLoadLine(rl_kohm=10.0)
    const_values = small_signal(const, 140.0, GraphType.PENTODE)
    const_gm = const_values.transconductance_mA_per_V
    check(near(loaded_gain(const_values, const), -const_gm * 10.0), "constant current: -gm RL")

    # ---- the readout
    rows = dict(dict(graph_data_groups(document(line_with(ac), GraphType.PENTODE)))[STR.READOUT_HEADING_SMALL_SIGNAL])
    check(not {STR.READOUT_rp, STR.READOUT_mu, STR.READOUT_Zout} & set(rows), f"no rows for rp, mu, Zout: {list(rows)}")
    check({STR.READOUT_gm, STR.READOUT_SMALL_SIGNAL_GAIN, STR.READOUT_SWING_GAIN} <= set(rows), "gm and the gains stay")
    check(rows[STR.READOUT_SMALL_SIGNAL_GAIN] == STR.gain(-40.0), "the unloaded gain")
    groups = dict(graph_data_groups(document(line_with(ac), GraphType.PENTODE)))
    check(dict(groups[STR.READOUT_HEADING_AC_LOAD_LINE])[STR.READOUT_AC_GAIN] == STR.gain(-20.0), "the loaded gain")
    triode_groups = dict(graph_data_groups(document(line_with(ac), GraphType.TRIODE)))
    triode_rows = dict(triode_groups[STR.READOUT_HEADING_SMALL_SIGNAL])
    check({STR.READOUT_rp, STR.READOUT_mu, STR.READOUT_Zout} <= set(triode_rows), "a triode keeps them")

    # ---- the explanations: for what is shown, and not for what is not
    for kind, extra in ((GraphType.PENTODE, False), (GraphType.TRIODE, True)):
        doc = document(line_with(ac), kind)
        info = readout_info(doc)
        shown = [name for _heading, group in graph_data_groups(doc) for name, _value in group]
        check(all(name in info for name in shown if name in (STR.READOUT_gm, STR.READOUT_SMALL_SIGNAL_GAIN)),
              f"explained: {kind}")
        explained = {STR.READOUT_rp in info, STR.READOUT_mu in info, STR.READOUT_Zout in info}
        check(explained == {extra}, f"rp, mu, Zout explained only for a triode: {kind}")

    pentode_info = readout_info(document(line_with(ac), GraphType.PENTODE))
    check(pentode_info[STR.READOUT_SMALL_SIGNAL_GAIN].endswith("A = -2 × 20 = -40 (32.0 dB)")
          or "-gm" in pentode_info[STR.READOUT_SMALL_SIGNAL_GAIN], "its formula")
    check("1 + gm" in readout_info(document(line_with(AcLoadLine(rl_kohm=20.0, rk_bypassed=False), rk=0.5),
                                            GraphType.PENTODE))[STR.READOUT_AC_GAIN], "the unbypassed formula")
    check("-gm × R" in pentode_info[STR.READOUT_AC_GAIN], "the loaded formula")

    # ---- the graph type's group in the readout: a pentode's screen grid voltage (Ec2)
    pentode_doc = replace(document(line_with(ac), GraphType.PENTODE), screen_grid_V=250.0)
    first = graph_data_groups(pentode_doc)[0]
    check(first.heading == "Pentode Plate Curves" and first.rows == [(STR.READOUT_Ec2, STR.scaled(250.0, STR.UNIT_VOLT))],
          f"first group: {first}")
    check(STR.READOUT_Ec2 in readout_info(pentode_doc), "with an info icon")
    triode_doc = document(line_with(ac), GraphType.TRIODE)
    check(graph_data_groups(triode_doc)[0].heading == "Triode Plate Curves" and not graph_data_groups(triode_doc)[0].rows,
          "a triode: the heading alone")
    check(STR.READOUT_Ec2 not in readout_info(triode_doc), "and no Ec2")
    untyped = [g.heading for g in graph_data_groups(Document(axes=cal, load_line=line_with(ac)))]
    check(not {"Pentode Plate Curves", "Triode Plate Curves"} & set(untyped), "no type, no type group")


test_calculated_values()
check.finish()
