#
#  test_limit_warnings.py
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

"""Tests of the warnings for what is outside a limit (graph_data.readout_warnings): they never stop a setting. The
operating point past the onset of grid current, outside the grid voltage tangents, and a distortion test level beyond
the swing limits; which readout row they go with, the added explanation, and the text for the status bar. No Qt."""
from helpers import Checks
from qt_stubs import FakeImage  # noqa: F401  (loads the Qt stubs the presentation modules need)

from pcg import strings as STR
from pcg.core.aliases import ImagePoint
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.document import Document
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.core.signal_level import LevelKind, LevelSide, SignalLevel
from pcg.presentation.graph_data import (
    LimitWarning,
    graph_data_groups,
    readout_info,
    readout_warnings,
    warning_summary)

check = Checks()
cal = AC(origin=ImagePoint(x=10, y=70), angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)
ONSET_TEXT = STR.volts(-1.0)  # (the default onset)
BIG_LEVEL = SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 100.0)
SMALL_LEVEL = SignalLevel(LevelSide.INPUT, LevelKind.PEAK, 0.5)


def document(grids, plate_V, level=None, onset=None):
    """An ideal triode on a 20 k line from 300 V (13.33 V of plate voltage per volt of grid), tangents at these grid
    voltages, the operating point at `plate_V`."""
    line = LoadLine.resistor(ra_kohm=20.0, b_plus_V=300.0)
    line.tangents.points = [GridTangent(grid_V=g, plate_V=(300 - 40 * g) / 3, slope_mA_per_V=0.1) for g in grids]
    line.operating_point_plate_V = plate_V
    return Document(axes=cal, load_line=line, distortion_level=level, grid_current_V=onset)


def rows(doc):
    return {name: value for _, group_rows in graph_data_groups(doc) for name, value in group_rows}


GRIDS = (0, -2, -4, -6, -8, -10, -15)


####################################################################################################
##  CALCULATED RESULTS  >  Warnings
####################################################################################################
def test_nothing_is_wrong():
    # ---- nothing is wrong
    fine = document(GRIDS, 200.0, level=SMALL_LEVEL)
    check(readout_warnings(fine) == [], "an operating point in the middle, a small level: no warning")
    check(warning_summary([]) == "", "and no text")
    check(readout_warnings(Document(axes=cal)) == [], "no load line: no warning")


def test_operating_point_past_grid_current_onset():
    # ---- the operating point past the onset of grid current (-0.5 V here, the onset is -1 V): allowed, and warned about
    past = document(GRIDS, 106.0)
    warnings = readout_warnings(past)
    check(len(warnings) == 1 and warnings[0].text == STR.WARN_PAST_ONSET.format(onset=ONSET_TEXT),
          f"past the onset {warnings}")
    check(warnings[0].row == STR.READOUT_Ec, "the grid voltage row is the one that is red")
    check(STR.READOUT_Ec in rows(past), "and it is there (the point was allowed)")
    explained = readout_info(past)[STR.READOUT_Ec]
    check(explained.endswith(STR.READOUT_INFO_WARN_PAST_ONSET.format(onset=ONSET_TEXT)), "its explanation says why")
    check(explained.startswith(STR.READOUT_INFO_Ec.split("{")[0]), "after the usual one")
    check(warning_summary(warnings) == warnings[0].text, "one warning: its text")


def test_datasheet_onset_is_used():
    # the datasheet's onset decides
    check(readout_warnings(document(GRIDS, 106.0, onset=-0.2)) == [], "an onset of -0.2 V: -0.5 V is not past it")
    past_more = readout_warnings(document(GRIDS, 100.6, onset=-0.1))  # (grid voltage -0.045 V)
    check(len(past_more) == 1 and STR.volts(-0.1) in past_more[0].text, "the warning names the onset in use")
    check(readout_warnings(document(GRIDS, 126.67 + 1.0)) == [], "-2 V and below: fine")


def test_operating_point_outside_the_tangents():
    # ---- the operating point outside the grid voltage tangents: allowed, the rows that need the tangents go
    outside = document((-2, -4, -6), 200.0)
    warnings = readout_warnings(outside)
    check(warnings == [LimitWarning(text=STR.WARN_OUTSIDE_TANGENTS, row=None, explanation="")], f"outside {warnings}")
    check(STR.READOUT_Ec not in rows(outside) and STR.READOUT_SWING_MAX not in rows(outside), "nothing is calculated there")
    below = document((-2, -4, -6), 100.0)
    check([w.text for w in readout_warnings(below)] == [STR.WARN_OUTSIDE_TANGENTS], "outside on the other side too")
    check(readout_warnings(document((-2,), 200.0)) == [], "one tangent: not a line to judge by (the hint says so)")
    check(readout_warnings(document((), 200.0)) == [], "no tangents: nothing")


def test_test_level_beyond_the_swing_limits():
    # ---- a distortion test level beyond the swing limits: allowed, warned about
    large = document(GRIDS, 200.0, level=BIG_LEVEL)
    warnings = readout_warnings(large)
    check(len(warnings) == 1 and warnings[0].row == STR.READOUT_DIST_LEVEL, f"too large {warnings}")
    check(warnings[0].text == STR.WARN_LEVEL_TOO_LARGE, "its text")
    check(rows(large)[STR.READOUT_DIST_LEVEL] == STR.READOUT_DIST_TOO_LARGE, "the row says so")
    check("100 V pk" in readout_info(large)[STR.READOUT_DIST_LEVEL], "the usual explanation stays")
    check(STR.READOUT_INFO_WARN_PAST_ONSET.format(onset=ONSET_TEXT) not in readout_info(large)[STR.READOUT_DIST_LEVEL],
          "and gets nothing added")
    large.distortion_level = None
    check(readout_warnings(large) == [], "no level, no warning")


def test_no_distortion_past_the_onset():
    # ---- past the onset there is no swing, so no distortion estimate to warn about (the group is gone, the level stays)
    both = document(GRIDS, 106.0, level=BIG_LEVEL)
    check([w.text for w in readout_warnings(both)] == [STR.WARN_PAST_ONSET.format(onset=ONSET_TEXT)], "just the onset")
    check(STR.READOUT_HEADING_DISTORTION not in {heading for heading, _ in graph_data_groups(both)}, "no distortion group")
    check(both.distortion_level == BIG_LEVEL, "and the level is kept")


def test_several_warnings():
    # ---- several warnings: the first in the status bar, the others counted
    several = [LimitWarning(text="first", row=None, explanation=""), LimitWarning(text="second", row=None, explanation=""),
               LimitWarning(text="third", row=None, explanation="")]
    check(warning_summary(several) == STR.WARN_MORE.format(first="first", count=2), warning_summary(several))
    check(warning_summary(several[:2]) == STR.WARN_MORE.format(first="first", count=1), "one more")


test_nothing_is_wrong()
test_operating_point_past_grid_current_onset()
test_datasheet_onset_is_used()
test_operating_point_outside_the_tangents()
test_test_level_beyond_the_swing_limits()
test_no_distortion_past_the_onset()
test_several_warnings()
check.finish()
