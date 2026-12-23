#
#  test_operating_params.py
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

"""Finding the operating point from Rk, Ib or Ec (operating_params)."""
import math

from helpers import Checks
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.core.operating_params import Parameter, may_be_defined, plate_V_for, possible_plate_V_span, rk_too_small, value_range
from pcg.calc.tube_calc import small_signal

check = Checks()

# a grid voltage that is not negative is refused: the tangents run up to 0 V
from pcg.core.operating_params import _first_allowed_V, allowed_plate_V, plate_V_too_low, _zero_grid_V  # noqa: E402


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  Operating point: finding it from Rk, Ib or Ec
####################################################################################################
def test_solving_for_the_operating_point():
    Rk, Ib, Ec = Parameter.CATHODE_RESISTOR, Parameter.PLATE_CURRENT, Parameter.GRID_VOLTAGE

    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)  # Ib = (300 - Eb) / 20
    check(not may_be_defined(line) and value_range(line, Ec) is None, "no tangents")
    line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=126.0, slope_mA_per_V=0.1)]
    check(not may_be_defined(line), "one tangent")
    line.tangents.marked.append(GridTangent(grid_V=-4.0, plate_V=154.0, slope_mA_per_V=0.1))
    check(may_be_defined(line), "two tangents")

    check(value_range(line, Ec) == (-4.0, -2.0), value_range(line, Ec))
    check(value_range(line, Ib) == (7.3, 8.7), value_range(line, Ib))
    rk_low, rk_high = value_range(line, Rk)
    check(math.isclose(rk_low, 2 / 8.7) and math.isclose(rk_high, 4 / 7.3), (rk_low, rk_high))

    check(plate_V_for(line, Ec, -3.0) == 140.0, "Ec halfway")
    check(plate_V_for(line, Ec, -2.0) == 126.0 and plate_V_for(line, Ec, -4.0) == 154.0, "the ends are in")
    check(plate_V_for(line, Ec, -1.9) is None and plate_V_for(line, Ec, -4.1) is None, "outside the tangents")
    check(math.isclose(plate_V_for(line, Ib, 8.0), 140.0), "Ib 8 mA")
    check(plate_V_for(line, Ib, 9.0) is None and plate_V_for(line, Ib, 7.0) is None, "Ib outside")

    # Rk: the plate voltage found has -Ec / Ib equal to the Rk asked for
    for rk in (0.3, 0.4, 0.5, 0.54):
        volts = plate_V_for(line, Rk, rk)
        check(volts is not None and math.isclose(small_signal(line, volts).cathode_resistance_kohm, rk), (rk, volts))

    check(plate_V_for(line, Rk, 0.1) is None and plate_V_for(line, Rk, 0.6) is None, "Rk outside")

    # three tangents: the segment is found
    line.tangents.marked.append(GridTangent(grid_V=-8.0, plate_V=200.0, slope_mA_per_V=0.1))
    check(value_range(line, Ec) == (-8.0, -2.0), "outermost tangents")
    check(math.isclose(plate_V_for(line, Ec, -6.0), 177.0), plate_V_for(line, Ec, -6.0))
    volts = plate_V_for(line, Rk, 0.8)
    check(volts is not None and 154.0 <= volts <= 200.0 and math.isclose(
        small_signal(line, volts).cathode_resistance_kohm, 0.8), volts)

    # a constant current line: no plate current to set; Rk and Ec work
    level = LoadLine.constant_current(current_mA=5.0)
    level.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1),
                           GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1)]
    check(value_range(level, Ib) is None and plate_V_for(level, Ib, 5.0) is None, "no current box")
    check(plate_V_for(level, Ec, -4.0) == 180.0 and math.isclose(plate_V_for(level, Rk, 0.8), 180.0), "level line")

    zero = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    zero.tangents.marked = [GridTangent(grid_V=1.0, plate_V=100.0, slope_mA_per_V=0.1),
                          GridTangent(grid_V=-3.0, plate_V=180.0, slope_mA_per_V=0.1)]
    # (Ec = 1 - 4 (Eb - 100) / 80 = 0 at 120 V)
    check(_zero_grid_V(zero) == 120.0 and abs(_first_allowed_V(zero) - 120.1) < 1e-9, _zero_grid_V(zero))
    check(plate_V_too_low(zero, 100.0) and plate_V_too_low(zero, 120.0) and plate_V_too_low(zero, 120.05) and not plate_V_too_low(zero, 121.0),
          "refused up to 120.1 V")
    check(abs(allowed_plate_V(zero, 90.0) - 120.1) < 1e-9 and allowed_plate_V(zero, 150.0) == 150.0, "nearest allowed")
    check(math.isclose(value_range(zero, Ec)[1], -0.005) and value_range(zero, Ec)[0] == -3.0, value_range(zero, Ec))
    check(plate_V_for(zero, Ec, 0.0) is None and plate_V_for(zero, Ec, 0.5) is None, "Ec at and above zero")
    check(math.isclose(plate_V_for(zero, Ec, -1.0), 140.0), "Ec -1 V")
    check(value_range(zero, Rk)[0] > 0 and plate_V_for(zero, Rk, 0.0) is None, "Rk over zero")
    check(plate_V_for(zero, Ib, 9.0) is None and plate_V_for(zero, Ib, 8.5) is not None, "Ib below 9 mA is far enough")
    check(_zero_grid_V(line) is None and not plate_V_too_low(line, 10.0), "tangents that don't reach 0 V refuse nothing")
    allpos = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    allpos.tangents.marked = [GridTangent(grid_V=2.0, plate_V=100.0, slope_mA_per_V=0.1),
                            GridTangent(grid_V=1.0, plate_V=180.0, slope_mA_per_V=0.1)]
    check(not may_be_defined(allpos) and _zero_grid_V(allpos) is None, "no negative grid voltage at all")


def test_span_with_a_cathode_resistor():
    # the span an operating point with a cathode resistor must be in while it can't be calculated
    # (Ra 2 k, Rk 0.1 k, B+ 300 V:
    # Ib = (300 - Eb) / 2.1 mA)
    rk_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=0.1)
    span = possible_plate_V_span(rk_line)
    check(span is not None and span.low == 0.0 and span.high == 300.0, "no tangents: the whole line")
    rk_line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1)]  # r = 2 / 95.2 mA: below Rk
    span = possible_plate_V_span(rk_line)
    check(span is not None and span.low == 100.0 and math.isclose(span.high, 300 - 20 * 2.1), span)  # to Ib = 2 / 0.1 mA
    rk_line.tangents.marked = [GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1)]  # r = 6 / 19 mA: above Rk
    span = possible_plate_V_span(rk_line)
    check(span is not None and span.high == 260.0 and math.isclose(span.low, 300 - 60 * 2.1), span)  # from Ib = 6 / 0.1
    rk_line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1),
                             GridTangent(grid_V=-3.0, plate_V=140.0, slope_mA_per_V=0.1)]
    span = possible_plate_V_span(rk_line)
    check(rk_line.operating_V() is None and span is not None, "two tangents, both left of the solution: no point yet")
    check(span.low == 140.0 and math.isclose(span.high, 300 - 30 * 2.1), "each tangent narrows the span: " + str(span))
    rk_line.tangents.marked.append(GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1))
    check(rk_line.operating_V() is not None and possible_plate_V_span(rk_line) is None, "calculated: the point replaces the span")
    solved = rk_line.operating_V()
    rk_line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1)]
    span = possible_plate_V_span(rk_line)
    check(span.low <= solved <= span.high, "the span contains the solution")
    rk_line.tangents.marked = [GridTangent(grid_V=-1.0, plate_V=250.0, slope_mA_per_V=0.1),
                             GridTangent(grid_V=-8.0, plate_V=150.0, slope_mA_per_V=0.1)]
    check(possible_plate_V_span(rk_line) is None, "tangents that contradict each other: no span")
    rk_line.tangents.marked = [GridTangent(grid_V=1.0, plate_V=100.0, slope_mA_per_V=0.1)]  # a grid above zero: to the right
    span = possible_plate_V_span(rk_line)
    check(span is not None and span.low == 100.0 and span.high == 300.0, span)
    rk_line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=300.0, slope_mA_per_V=0.1)]  # no plate current: unusable
    span = possible_plate_V_span(rk_line)
    check(span is not None and span.low == 0.0 and span.high == 300.0, "a tangent at B+ says nothing: the whole line")
    plain = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    plain.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1)]
    constant = LoadLine.constant_current(current_mA=5.0)
    check(possible_plate_V_span(plain) is None and possible_plate_V_span(constant) is None, "no Rk, no span")

    # Rk too small: the tangents run up to 0 V and the solution would have a grid voltage too near it
    zero_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=1e-6)  # (1 milliohm)
    zero_line.tangents.marked = [GridTangent(grid_V=0.5, plate_V=80.0, slope_mA_per_V=0.1),
                               GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.1)]
    check(zero_line.operating_V() is None and rk_too_small(zero_line) and possible_plate_V_span(zero_line) is None,
          "Rk 1 milliohm: too small, no point and no span")
    zero_line.rk_kohm = 0.001
    check(not rk_too_small(zero_line) and zero_line.operating_V() is not None, "Rk 1 ohm: fine, Ec -0.09 V")
    zero_line.tangents.marked = [GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.1),
                               GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.1)]
    zero_line.rk_kohm = 1e-6
    check(not rk_too_small(zero_line), "tangents that don't reach 0 V: marking more may help")
    check(not rk_too_small(plain), "no Rk: never")


test_solving_for_the_operating_point()
test_span_with_a_cathode_resistor()
check.finish()
