#
#  test_graph_data.py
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

"""Tests of the data of the side panel's readout (pcg/presentation/graph_data.py): the groups, their rows, their order,
and when there is nothing to show. No Qt."""
from helpers import Checks, limits
from pcg import strings as STR
from pcg.core.aliases import ImagePoint
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.presentation.graph_data import graph_data_groups
from pcg.core.load_line_model import LoadLine

check = Checks()
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)

# a line with a cathode resistor: Rk in the Load Line group, and no calculated Rk row (there is only one Rk)
from pcg.presentation.graph_data import readout_info
from pcg.core.grid_tangent import GridTangent


####################################################################################################
##  CALCULATED RESULTS  >  Readout
####################################################################################################
def test_readout_groups():
    power = ("Max plate dissipation", STR.watts(12.5))
    voltage = ("Max plate voltage", STR.volts(250))
    current = ("Max plate current", STR.milliamps(60))
    all_limits = (STR.READOUT_HEADING_LIMITS, [power, voltage, current])
    resistor = (STR.READOUT_HEADING_DC_LOAD_LINE, [
            (STR.READOUT_Ra, STR.kilohms(2)),
            (STR.READOUT_B_PLUS, STR.volts(300))])

    check(graph_data_groups(Document()) == [], "nothing defined: nothing to show")
    check(graph_data_groups(Document(axes=cal)) == [], "axes alone have no values to show")

    # the limits, in the order power, voltage, current, whichever are defined (hidden ones too)
    check(graph_data_groups(Document(axes=cal, electrical_limits=limits(power=12.5))) == [(STR.READOUT_HEADING_LIMITS, [power])],
          "one limit")
    check(graph_data_groups(Document(axes=cal, electrical_limits=limits(current=60.0, voltage=250.0, power=12.5))) == [all_limits],
          "all three, always in the same order")
    check(graph_data_groups(Document(axes=cal, electrical_limits=limits(voltage=250.0, hidden=("voltage",))))
          == [(STR.READOUT_HEADING_LIMITS, [voltage])], "a hidden limit is still defined")

    # the load line after the limits; a constant current line has its own row
    resistor_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    check(graph_data_groups(Document(axes=cal, load_line=resistor_line)) == [resistor], "resistor line")
    check(graph_data_groups(Document(axes=cal, load_line=LoadLine.constant_current(current_mA=5.0)))
          == [(STR.READOUT_HEADING_DC_LOAD_LINE, [(STR.READOUT_CONSTANT_CURRENT, STR.milliamps(5))])],
          "constant current line")
    check(graph_data_groups(Document(axes=cal, electrical_limits=limits(power=12.5), load_line=resistor_line))
          == [(STR.READOUT_HEADING_LIMITS, [power]), resistor], "limits, then the load line")

    # the operating point last, or the preview while it is being chosen
    resistor_line.operating_point_plate_V = 200.0
    rows = resistor_line.readout_rows(200.0)
    check(len(rows) == 2 and rows[0][0] == STR.READOUT_Eb and rows[1][0] == STR.READOUT_Ib, "two rows, Vp and Ip")
    doc = Document(axes=cal, electrical_limits=limits(power=12.5, voltage=250.0, current=60.0), load_line=resistor_line)
    check(graph_data_groups(doc) == [all_limits, resistor, (STR.READOUT_HEADING_OPERATING, rows)],
          "all groups in the defining order")
    preview = resistor_line.readout_rows(150.0)
    check(graph_data_groups(doc, operating_preview=150.0)
          == [all_limits, resistor, (STR.READOUT_HEADING_OPERATING, preview)], "the preview replaces the operating point")
    resistor_line.operating_point_plate_V = None
    check(graph_data_groups(doc, operating_preview=150.0)
          == [all_limits, resistor, (STR.READOUT_HEADING_OPERATING, preview)], "the preview shows with no operating point")
    check(graph_data_groups(doc) == [all_limits, resistor], "and goes away")
    check(graph_data_groups(Document(load_line=resistor_line)) == [resistor], "no axes: the operating point can't be read")

    grid_points = [GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.2),
                   GridTangent(grid_V=-2.0, plate_V=250.0, slope_mA_per_V=0.2)]
    with_rk = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=0.05)
    check(graph_data_groups(Document(axes=cal, load_line=with_rk)) == [(STR.READOUT_HEADING_DC_LOAD_LINE, [
            (STR.READOUT_Ra, STR.kilohms(2)), (STR.READOUT_Rk, STR.kilohms(0.05)), (STR.READOUT_B_PLUS, STR.volts(300))])],
          "Rk after Ra; no tangents, no operating point")
    with_rk.tangents.points = list(grid_points)
    rk_doc = Document(axes=cal, load_line=with_rk)
    rk_groups = dict(graph_data_groups(rk_doc))
    check(STR.READOUT_HEADING_OPERATING in rk_groups, "the operating point is calculated from the tangents")
    check(STR.READOUT_Rk not in [name for name, _ in rk_groups[STR.READOUT_HEADING_SMALL_SIGNAL]],
          "no second Rk in the small-signal group")
    check([name for name, _ in rk_groups[STR.READOUT_HEADING_DC_LOAD_LINE]].count(STR.READOUT_Rk) == 1, "Rk once")
    rk_info = readout_info(rk_doc)
    check(rk_info[STR.READOUT_Rk] == STR.READOUT_INFO_Rk_LINE and "(Ra + Rk)" in rk_info[STR.READOUT_Ib], "info")
    plain_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    plain_line.tangents.points = list(grid_points)
    plain_line.operating_point_plate_V = 150.0
    plain_groups = dict(graph_data_groups(Document(axes=cal, load_line=plain_line)))
    check(STR.READOUT_Rk in [name for name, _ in plain_groups[STR.READOUT_HEADING_SMALL_SIGNAL]],
          "without Rk on the line, the calculated Rk is shown")
    check(STR.READOUT_Rk not in [name for name, _ in plain_groups[STR.READOUT_HEADING_DC_LOAD_LINE]], "and not in the line")


test_readout_groups()
check.finish()
