#
#  test_geometry.py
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

"""Tests of the geometry helpers (no Qt): ticks, clipping, view animation, window and popup
placement. Also checks that the module does not import Qt."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg.core import geometry  # noqa: E402
from pcg.core.aliases import DataPoint, GlobalPoint, GlobalSize, ImagePoint, Rect, Segment, ViewportPoint  # noqa: E402


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


# entered numbers: at most 3 significant figures
from pcg.core.geometry import _significant_digits, entered_number_allowed  # noqa: E402


####################################################################################################
##  AXES  >  Calibration math and geometry
####################################################################################################
def test_geometry_helpers():
    # ---------------------------------------------------------------- geometry helpers
    assert geometry.tick_values(a=0, b=400) == [0, 50, 100, 150, 200, 250, 300, 350, 400]
    assert geometry.tick_values(a=5, b=5) == []
    assert geometry._nice_step(0.0) == 1.0 and geometry._nice_step(float("nan")) == 1.0  # (no span: no step of its own)
    square = Rect(top_left=ImagePoint(0, 0), bottom_right=ImagePoint(8, 8))
    clipped = geometry.clip_segment(segment=Segment(start=ImagePoint(-10, 5), end=ImagePoint(10, 5)), area=square)
    assert clipped == Segment(start=ImagePoint(0.0, 5.0), end=ImagePoint(8.0, 5.0)) and type(clipped.start) is ImagePoint
    assert geometry.clip_segment(segment=Segment(start=ImagePoint(-10, -5), end=ImagePoint(-1, -1)), area=square) is None
    data_clipped = geometry.clip_segment(
            segment=Segment(start=DataPoint(-10, 5), end=DataPoint(10, 5)),
            area=Rect(top_left=DataPoint(0, 0), bottom_right=DataPoint(8, 8)))
    assert data_clipped is not None and type(data_clipped.end) is DataPoint  # the result stays in its frame
    assert geometry.anchored_center(low=0, high=100, half=10, where="low") == 10
    assert geometry.anchored_center(low=0, high=100, half=10, where="high") == 90
    assert geometry.anchored_center(low=0, high=100, half=10, where=3) == 10  # kept inside the range
    assert geometry.anchored_center(low=0, high=100, half=60, where=3) == 50  # the view is larger: the middle
    s, center = geometry.blend_view(
            start_scale=1.0, end_scale=4.0, start_center=ImagePoint(0, 0), end_center=ImagePoint(100, 50), t=0.5)
    assert close(s, 2.0) and center == (50.0, 25.0)  # the zoom changes by equal factors in equal times
    w, h = geometry.default_window_size(available_width=1000, available_height=1000)
    assert (w, h) == (1000, 750), (w, h)  # 4:3, but no wider than the screen
    w, h = geometry.default_window_size(available_width=3000, available_height=1032)
    assert (w, h) == (1333, 1000), (w, h)
    w, h = geometry.default_window_size(available_width=3000, available_height=1032, side_width=340)
    assert (w, h) == (1333 + 340, 1000), (w, h)  # the graph area keeps its size: the window grows by the side panel
    w, h = geometry.default_window_size(available_width=1000, available_height=1000, side_width=340)
    assert (w, h) == (1000, 495), (w, h)  # no room for both: the graph gets narrower (660 wide, 4:3), the panel stays
    monitor = Rect(top_left=GlobalPoint(0, 0), bottom_right=GlobalPoint(1000, 1000))
    x, y = geometry.popup_position(point=GlobalPoint(500, 500), size=GlobalSize(100, 50), area=monitor, clearance=20)
    assert (x, y) == (520, 430)  # above and to the right
    x, y = geometry.popup_position(point=GlobalPoint(950, 20), size=GlobalSize(100, 50), area=monitor, clearance=20)
    assert (x, y) == (830, 40)  # no room to the right or above: left and below
    d = geometry.point_segment_distance
    assert close(d(point=ViewportPoint(5, 3), start=ViewportPoint(0, 0), end=ViewportPoint(10, 0)), 3)  # beside the segment
    assert close(d(point=ViewportPoint(-3, 4), start=ViewportPoint(0, 0), end=ViewportPoint(10, 0)), 5)  # beyond the start: distance to the start
    assert close(d(point=ViewportPoint(13, 4), start=ViewportPoint(0, 0), end=ViewportPoint(10, 0)), 5)  # beyond the end
    assert close(d(point=ViewportPoint(3, 4), start=ViewportPoint(0, 0), end=ViewportPoint(0, 0)), 5)  # a zero length segment is a point
    assert close(d(point=ViewportPoint(0, 10), start=ViewportPoint(0, 0), end=ViewportPoint(10, 10)), 10 / 2 ** 0.5)  # a sloping segment
    try:
        geometry.clip_segment(
                segment=Segment(start=DataPoint(0, 0), end=DataPoint(1, 1)),
                area=Rect(top_left=ImagePoint(0, 0), bottom_right=ImagePoint(1, 1)))
        raise SystemExit("a mix of frames was not refused")
    except AssertionError:
        pass
    print("geometry: ok")


####################################################################################################
##  APPLICATION SHELL  >  Real popups
####################################################################################################
def test_popup_position():
    assert [_significant_digits(t) for t in ("0.0123", "12.3", "123", "1230", "100.5", "-0.50", "0", "1200.0")] == \
        [3, 3, 3, 3, 4, 1, 0, 2]
    assert all(entered_number_allowed(t) for t in ("", "-", ".", "-.5", "12.5", "250", "1250", "0.0123", "+3", "100000"))
    assert not any(entered_number_allowed(t) for t in ("1235", "12.34", "1e3", "abc", "1.2.3", "--1", "0.01234", "12 5"))
    print("entered numbers: ok")


test_geometry_helpers()
test_popup_position()
assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
