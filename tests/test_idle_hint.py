#
#  test_idle_hint.py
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

"""Tests of the hint for what to do next (pcg/presentation/idle_hint.py): it follows what the document has, not a stage.
No Qt."""
from helpers import Checks, limits
from pcg import strings as STR
from pcg.core.aliases import ImagePoint
from pcg.core.ac_load_line import AcLoadLine
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.presentation.idle_hint import idle_hint
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine

check = Checks()
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)


####################################################################################################
##  CALCULATED RESULTS  >  Next-step hint
####################################################################################################
def test_next_step_hints():
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)

    check(idle_hint(Document(), image_open=False) == STR.HINT_NO_FILE, "nothing open")
    check(idle_hint(Document(), image_open=True) == STR.HINT_NO_AXES, "an image, no axes")
    check(idle_hint(Document(axes=cal), image_open=True) == STR.HINT_AXES, "axes, no load line")
    check(idle_hint(Document(axes=cal, electrical_limits=limits(power=12.5)), image_open=True) == STR.HINT_AXES_LIMITED,
          "axes and a limit, no load line: the limits are not suggested again")
    check("limits" not in STR.HINT_AXES_LIMITED and STR.HINT_AXES_LIMITED != STR.HINT_AXES, "its own hint")
    check(idle_hint(Document(axes=cal, load_line=line), image_open=True) == STR.HINT_LOAD_LINE, "a load line")
    line.operating_point_plate_V = 200.0
    check(idle_hint(Document(axes=cal, load_line=line), image_open=True) == STR.HINT_LOAD_LINE,
          "the grid tangents and the operating point come in either order: the hint does not change")
    # the requirement of the calculations: an operating point between two grid voltage tangents
    tangents = [
        GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.2),
        GridTangent(grid_V=-2.0, plate_V=250.0, slope_mA_per_V=0.2)]
    gridded = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    gridded.tangents.marked = list(tangents)
    check(idle_hint(Document(axes=cal, load_line=gridded), image_open=True) == STR.HINT_LOAD_LINE, "no operating point")
    gridded.operating_point_plate_V = 150.0
    check(idle_hint(Document(axes=cal, load_line=gridded), image_open=True) == STR.HINT_LOAD_LINE, "between")
    gridded.operating_point_plate_V = 300.0
    check(idle_hint(Document(axes=cal, load_line=gridded), image_open=True) == STR.GRID_REQUIREMENT, "outside: the warning")
    gridded.operating_point_plate_V = 150.0
    gridded.tangents.marked = tangents[:1]
    check(idle_hint(Document(axes=cal, load_line=gridded), image_open=True) == STR.GRID_REQUIREMENT, "only one tangent")
    check(len({STR.HINT_NO_FILE, STR.HINT_NO_AXES, STR.HINT_AXES, STR.HINT_LOAD_LINE}) == 4, "four different hints")

    rk_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=0.1)
    rk_doc = Document(axes=cal, load_line=rk_line)
    check(idle_hint(rk_doc, image_open=True) == STR.HINT_LOAD_LINE_RK_BAND, "no tangents: the whole line")
    rk_line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1)]
    check(idle_hint(rk_doc, image_open=True) == STR.HINT_LOAD_LINE_RK_BAND, "the band narrowed")
    rk_line.tangents.marked.append(GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1))
    check(idle_hint(rk_doc, image_open=True) == STR.HINT_LOAD_LINE_RK_DONE == "", "calculated: nothing more to do")
    rk_line.rk_kohm = 1e-6  # (a milliohm)
    rk_line.tangents.marked = [GridTangent(grid_V=0.5, plate_V=80.0, slope_mA_per_V=0.1),
                             GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.1)]
    check(idle_hint(rk_doc, image_open=True) == STR.HINT_LOAD_LINE_RK_SMALL, "Rk too small")
    check(len({STR.HINT_LOAD_LINE, STR.HINT_LOAD_LINE_RK_BAND, STR.HINT_LOAD_LINE_RK_SMALL}) == 3, "three different hints")
    check("limits" not in STR.HINT_LOAD_LINE and "limits" in STR.HINT_AXES, "limits only before a load line")

    # an AC load line: the swing limits come from its own tangents
    with_ac = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
    with_ac.tangents.marked = list(tangents)
    with_ac.operating_point_plate_V = 150.0
    with_ac.ac_load_line = AcLoadLine(rl_kohm=2.0)
    ac_doc = Document(axes=cal, load_line=with_ac)
    check(idle_hint(ac_doc, image_open=True) == STR.HINT_AC_TANGENTS, "an AC load line without tangents")
    with_ac.ac_load_line.tangents.marked = [
        GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.2),
        GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.2)]
    check(idle_hint(ac_doc, image_open=True) == STR.HINT_LOAD_LINE, "with them: back to the usual hint")
    with_ac.ac_load_line.tangents.marked[1] = GridTangent(grid_V=-0.5, plate_V=200.0, slope_mA_per_V=0.2)
    check(idle_hint(ac_doc, image_open=True) == STR.GRID_UNORDERED.format(lines=STR.LINE_AC), "AC tangents out of order")
    with_ac.tangents.marked = [GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.2),
                             GridTangent(grid_V=-0.5, plate_V=200.0, slope_mA_per_V=0.2)]
    check(idle_hint(ac_doc, image_open=True) == STR.GRID_UNORDERED.format(lines=STR.GRID_LINES_BOTH), "both lines")
    with_ac.ac_load_line.tangents.marked[1] = GridTangent(grid_V=-2.0, plate_V=200.0, slope_mA_per_V=0.2)
    check(idle_hint(ac_doc, image_open=True) == STR.GRID_UNORDERED.format(lines=STR.LINE_DC), "DC tangents out of order")
    with_ac.tangents.marked = []
    rk_ac = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=0.1)
    rk_ac.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1),
                           GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1)]
    rk_ac.ac_load_line = AcLoadLine(rl_kohm=2.0)
    check(idle_hint(Document(axes=cal, load_line=rk_ac), image_open=True) == STR.HINT_AC_TANGENTS,
          "a line with Rk and an AC line: the tangents are the next step")


test_next_step_hints()
check.finish()
