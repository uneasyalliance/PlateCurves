#
#  test_units.py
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

"""The units a value is shown in (STR.scaled and friends): 1 to 1000 of the best unit. No Qt."""
from helpers import Checks
from pcg import strings as STR
from pcg.core.aliases import ImagePoint
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.presentation.graph_data import graph_data_groups, readout_info
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine

check = Checks()

# in the readout
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


####################################################################################################
##  PROJECT CONVENTIONS  >  Units
####################################################################################################
def test_numbers_with_units():
    V, MA, KOHM, W, GM = STR.UNIT_VOLT, STR.UNIT_MILLIAMP, STR.UNIT_KILOHM, STR.UNIT_WATT, STR.UNIT_mA_PER_V

    # calculated numbers: three significant figures, the unit follows the size
    check(STR.scaled(0.375, KOHM) == "375 Ω", STR.scaled(0.375, KOHM))
    check(STR.scaled(1500, KOHM) == "1.5 MΩ" and STR.scaled(62.5, KOHM) == "62.5 kΩ", "kilohms")
    check(STR.scaled(0.0123, V) == "12.3 mV" and STR.scaled(-0.5, V) == "-500 mV" and STR.scaled(-3, V) == "-3 V", "volts")
    check(STR.scaled(1234, V) == "1.23 kV" and STR.scaled(999.6, V) == "1 kV", "rounding up into the next unit")
    check(STR.scaled(0.25, MA) == "250 µA" and STR.scaled(40, MA) == "40 mA", "milliamps")
    check(STR.scaled(0.4, GM) == "400 µA/V" and STR.scaled(2, GM) == "2 mA/V", "transconductance")
    check(STR.scaled(0.000123, V) == "123 \u00b5V" and STR.scaled(0.0004, KOHM) == "400 m\u03a9", "the small units")
    check(STR.scaled(1e-8, V) == "0.01 \u00b5V", "(nothing below the micro)")
    check(STR.scaled(999.6, KOHM) == "1 M\u03a9" and STR.scaled(1000, MA) == "1 A", "1000 is 1 of the next unit up")
    check(STR.scaled(1e6, V) == "1000 kV", "(except at the top of the ladder)")
    check(STR.scaled(0, V) == "0 V" and STR.scaled(0.5, "dB") == "0.5 dB", "zero, and a unit with no others")
    check(STR.scaled(0.3 * 3, KOHM) == "900 Ω", "noise digits")

    # one rule for everything: 3 significant figures, entered values and the graph's ranges too
    check(STR.scaled(2.256, KOHM) == "2.26 k\u03a9" and STR.scaled(243.5, V) == "244 V", "rounded")
    check(STR.scaled(0.125, W) == "125 mW" and STR.scaled(2000, KOHM) == "2 M\u03a9", "watts, megohms")
    check(STR.scaled(1500, MA) == "1.5 A" and STR.scaled(0.4, STR.UNIT_AMP) == "0.4 A", "amps")
    check(STR.scaled(2500, GM) == "2.5 A/V", "A/V")
    check(STR.volts(200.0) == "200 V" and STR.milliamps(46.26) == "46.3 mA", "the helpers")

    # the result of a formula in the unit it was calculated in, and the better unit beside it
    check(STR.both_units(0.375, KOHM) == "0.375 kΩ (375 Ω)" and STR.both_units(8, MA) == "8 mA", "both")
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=126.0, slope_mA_per_V=0.1),
                          GridTangent(grid_V=-4.0, plate_V=154.0, slope_mA_per_V=0.1)]
    line.operating_point_plate_V = 140.0
    doc = Document(axes=cal, load_line=line)
    rows = {name: value for _, group in graph_data_groups(doc) for name, value in group}
    check(rows[STR.READOUT_Ra] == "20 kΩ" and rows[STR.READOUT_Rk] == "375 Ω", rows)
    check(rows[STR.READOUT_Eb] == "140 V" and rows[STR.READOUT_Ib] == "8 mA", rows)
    check("= 0.375 kΩ (375 Ω)" in readout_info(doc)[STR.READOUT_Rk], readout_info(doc)[STR.READOUT_Rk])


test_numbers_with_units()
check.finish()
