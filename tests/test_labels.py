#
#  test_labels.py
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

"""Tests of the label references (pcg/core/labels.py) and of finding the limit curve or line under a pointer
(pcg/calc/limit_geometry.py). No Qt."""
import sys
from dataclasses import replace

from helpers import limits, DC_LABEL_NAME
from pcg.core.aliases import DataPoint, ImagePoint, ViewportPoint
from pcg import strings as STR
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.display import Background, ElementDisplay, LabelDisplay, Placement, Visibility
from pcg.core.document import Document
from pcg.core.electrical_limits import CURRENT, POWER, VOLTAGE, DefinedLimit
from pcg.core.labels import (
    LOAD_LINE_LABEL, X_TITLE_LABEL, Y_TITLE_LABEL, LabelKind, LabelRef, can_hide, is_shown, limit_label,
    name, placement, set_background, set_placement, set_shown)
from pcg.calc.limit_geometry import limit_segments, nearest_limit, on_axes
from pcg.core.load_line_model import LoadLine

cal = AC(origin_x_px=10, origin_y_px=70, angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=0, x1_V=400, y1_mA=100)

# ---------------------------------------------------------------- names and what can be hidden
assert [name(limit_label(limit.key)) for limit in (POWER, VOLTAGE, CURRENT)] == [
    "Max plate dissipation curve label", "Max plate voltage line label", "Max plate current line label"]
assert [name(r) for r in (LOAD_LINE_LABEL, X_TITLE_LABEL, Y_TITLE_LABEL)] == [
    DC_LABEL_NAME, STR.LABEL_NAME_X_TITLE, STR.LABEL_NAME_Y_TITLE]
assert [can_hide(r) for r in (limit_label("power"), LOAD_LINE_LABEL)] == [True] * 2
assert not can_hide(X_TITLE_LABEL) and not can_hide(Y_TITLE_LABEL)
assert LabelRef(kind=LabelKind.LIMIT, key="power") == limit_label("power") != limit_label("current")

# ---------------------------------------------------------------- reading and changing a label's display data
doc = Document(axes=replace(cal), limits=limits(power=2.0), load_line=LoadLine.constant_current(current_mA=5.0))
assert all(is_shown(doc, r) for r in (limit_label("power"), LOAD_LINE_LABEL, X_TITLE_LABEL))
assert not is_shown(doc, limit_label("voltage"))  # not defined: no label
set_shown(doc, limit_label("power"), False)
assert doc.limits["power"].display.visibility is Visibility.LABEL_HIDDEN and not is_shown(doc, limit_label("power"))
set_shown(doc, limit_label("power"), True)
assert doc.limits["power"].display.visibility is Visibility.SHOWN
doc.limits["power"] = DefinedLimit(2.0, ElementDisplay(Visibility.HIDDEN))
set_shown(doc, limit_label("power"), True)  # the limit itself is hidden: its label stays hidden with it
assert doc.limits["power"].display.visibility is Visibility.HIDDEN and not is_shown(doc, limit_label("power"))
set_shown(doc, limit_label("voltage"), False)  # not defined: nothing happens
assert "voltage" not in doc.limits
set_shown(doc, LOAD_LINE_LABEL, False)
assert not is_shown(doc, LOAD_LINE_LABEL) and doc.load_line.label.visible is False
set_shown(doc, X_TITLE_LABEL, False)  # the axis titles are shown with the axes
assert is_shown(doc, X_TITLE_LABEL) and not is_shown(Document(axes=None), X_TITLE_LABEL)

moved = Placement(dx_px=3.0, dy_px=-2.0, background=Background.TRANSLUCENT)
for ref in (limit_label("current"), LOAD_LINE_LABEL, X_TITLE_LABEL, Y_TITLE_LABEL):
    doc = Document(axes=replace(cal), limits=limits(current=5.0), load_line=LoadLine.constant_current(current_mA=5.0))
    assert placement(doc, ref) == Placement()
    set_placement(doc, ref, moved)
    assert placement(doc, ref) == moved, ref
    set_background(doc, ref, Background.OPAQUE)
    assert placement(doc, ref) == Placement(3.0, -2.0, Background.OPAQUE), ref
doc = Document(axes=replace(cal), limits=limits(current=5.0), load_line=LoadLine.constant_current(current_mA=5.0))
set_placement(doc, X_TITLE_LABEL, moved)  # only that label changes
assert doc.axes.y_title == Placement() and doc.load_line.label == LabelDisplay()
nothing = Document()  # a label of something that isn't there: nothing happens
for ref in (limit_label("power"), LOAD_LINE_LABEL, X_TITLE_LABEL):
    set_placement(nothing, ref, moved)
    assert placement(nothing, ref) == Placement()
assert nothing.limits == {} and nothing.load_line is None and nothing.axes is None

# ---------------------------------------------------------------- where the limits are
x_lo, y_lo, x_hi, y_hi = (cal.data_rect().left, cal.data_rect().top, cal.data_rect().right,
                          cal.data_rect().bottom)
volts = limit_segments(VOLTAGE, 200.0, cal)
assert volts == [(cal.to_image(DataPoint(x=200.0, y=0.0)), cal.to_image(DataPoint(x=200.0, y=100.0)))]
assert limit_segments(VOLTAGE, 401.0, cal) == [] and limit_segments(VOLTAGE, -1.0, cal) == []
amps = limit_segments(CURRENT, 50.0, cal)
assert amps == [(cal.to_image(DataPoint(x=0.0, y=50.0)), cal.to_image(DataPoint(x=400.0, y=50.0)))]
assert limit_segments(CURRENT, 101.0, cal) == []
curve = limit_segments(POWER, 5.0, cal)  # I = 5000 / V: only where it is within 0 - 100 mA, so from 50 V on
assert curve and all(a[0] >= cal.to_image(DataPoint(x=49.0, y=0.0))[0] for a, b in curve)
for a, b in curve:  # every piece lies on the curve
    for x, y in (a, b):
        v, ma = cal.to_data(ImagePoint(x=x, y=y))
        assert abs(ma - 5000.0 / v) < 1e-6 * ma
# the pieces are clipped to the plot, so the curve reaches the top edge even where it leaves between two samples
edge = limit_segments(POWER, 12.3, cal)  # I = 12300 / V passes 100 mA at 123 V, which is not a sample
entry_v, entry_ma = cal.to_data(edge[0][0])
assert abs(entry_ma - 100.0) < 1e-9 and abs(entry_v - 123.0) < 0.1, (entry_v, entry_ma)
assert limit_segments(POWER, 1e6, cal) == []  # far above the plot
raised = AC(origin_x_px=10, origin_y_px=70, angle_deg=0, x_len_px=80, y_len_px=65, x0_V=0, y0_mA=20, x1_V=400,
        y1_mA=100)
assert limit_segments(POWER, 0.001, raised) == []  # below the plot (it starts at 20 mA)
inside = limit_segments(POWER, 4.01, raised)  # I = 4010 / V: 100 mA at 40.1 V, 20 mA at 200.5 V, neither a sample
top_v, top_ma = raised.to_data(inside[0][0])
low_v, low_ma = raised.to_data(inside[-1][1])
assert abs(top_ma - 100.0) < 1e-9 and abs(top_v - 40.1) < 0.1, (top_v, top_ma)
assert abs(low_ma - 20.0) < 1e-9 and abs(low_v - 200.5) < 0.1, (low_v, low_ma)

# ---------------------------------------------------------------- the limit under a pointer
identity = lambda point: ViewportPoint(*point)
doc = Document(axes=replace(cal), limits=limits(voltage=200.0, current=50.0, power=5.0))
v_x = cal.to_image(DataPoint(x=200.0, y=0.0))[0]
c_y = cal.to_image(DataPoint(x=0.0, y=50.0))[1]
assert nearest_limit(doc, identity, ViewportPoint(v_x + 2, 20.0), 5.0) is VOLTAGE
assert nearest_limit(doc, identity, ViewportPoint(v_x + 8, 20.0), 5.0) is None
assert nearest_limit(doc, identity, ViewportPoint(20.0, c_y - 2), 5.0) is CURRENT
px, py = cal.to_image(DataPoint(x=100.0, y=50.0))  # where the max power curve crosses the max current line
assert nearest_limit(doc, identity, ViewportPoint(px + 1, py + 1), 5.0) in (POWER, CURRENT)
on_curve = cal.to_image(DataPoint(x=250.0, y=20.0))  # the max power curve at 250 V
assert nearest_limit(doc, identity, ViewportPoint(on_curve[0], on_curve[1] + 1), 5.0) is POWER
assert nearest_limit(Document(axes=None), identity, ViewportPoint(0.0, 0.0), 5.0) is None
doc.limits["voltage"] = DefinedLimit(200.0, ElementDisplay(Visibility.HIDDEN))  # a hidden line can't be hit
assert nearest_limit(doc, identity, ViewportPoint(v_x, 20.0), 5.0) is None
doc.limits["voltage"] = DefinedLimit(200.0, ElementDisplay(Visibility.LABEL_HIDDEN))
assert nearest_limit(doc, identity, ViewportPoint(v_x, 20.0), 5.0) is VOLTAGE
zoomed = lambda point: ViewportPoint(x=2 * point.x, y=2 * point.y)  # the tolerance is in viewport pixels
assert nearest_limit(doc, zoomed, ViewportPoint(2 * v_x + 4, 40.0), 5.0) is VOLTAGE
assert nearest_limit(doc, zoomed, ViewportPoint(2 * v_x + 7, 40.0), 5.0) is None

# ---------------------------------------------------------------- the axes under a pointer
ox, oy = cal.origin_x_px, cal.origin_y_px
ex, ey = cal.x_end()
mid = (ox + ex) / 2
assert on_axes(doc, identity, (mid, oy + 3), 5.0)  # on the X axis line
assert on_axes(doc, identity, (ox - 2, oy - 30), 5.0)  # on the Y axis line
assert not on_axes(doc, identity, (mid, oy - 20), 5.0)  # inside the plot rectangle
assert on_axes(doc, identity, (mid, oy + 20), 5.0)  # below it (outside)
assert on_axes(doc, identity, (ox - 20, oy - 30), 5.0)  # to the left of it
assert not on_axes(doc, identity, (ex + 20, oy - 30), 5.0)  # beyond the end of the X axis: the axes run on
assert not on_axes(doc, identity, (mid, oy - 300), 5.0)  # beyond the end of the Y axis
assert not on_axes(doc, identity, (ex + 200, oy - 300), 5.0)  # beyond both ends
assert on_axes(doc, identity, (ex + 20, oy + 3), 5.0)  # on the X axis line, past its end
assert on_axes(doc, identity, (ox - 2, oy - 300), 5.0)  # on the Y axis line, past its end
assert on_axes(doc, identity, (ox - 20, oy + 20), 5.0)  # outside both axes
assert not on_axes(doc, identity, (mid, oy - 10), 2.0)  # inside, beyond the tolerance of the line
assert on_axes(doc, zoomed, (2 * mid, 2 * oy + 4), 5.0)  # the tolerance is in viewport pixels
assert not on_axes(Document(axes=None), identity, (ox, oy), 5.0)
hidden_lines = Document(axes=replace(cal, lines_visible=False, numbers_visible=False, titles_visible=False))
assert on_axes(hidden_lines, identity, (mid, oy + 3), 5.0)  # hidden axes are hit all the same
assert not on_axes(hidden_lines, identity, (mid, oy - 20), 5.0)
# turned and mirrored scans: the sides are those of the axes, not of the picture
for turned in (replace(cal, angle_deg=25), replace(cal, angle_deg=-170, y_len_px=-65)):
    turned_doc = Document(axes=turned)
    assert not on_axes(turned_doc, identity, turned.to_image(DataPoint(x=200.0, y=50.0)), 5.0)  # inside the plot
    assert not on_axes(turned_doc, identity, turned.to_image(DataPoint(x=900.0, y=50.0)), 5.0)  # beyond the X end
    assert not on_axes(turned_doc, identity, turned.to_image(DataPoint(x=200.0, y=400.0)), 5.0)  # beyond the Y end
    assert not on_axes(turned_doc, identity, turned.to_image(DataPoint(x=900.0, y=400.0)), 5.0)  # beyond both
    assert on_axes(turned_doc, identity, turned.to_image(DataPoint(x=-60.0, y=50.0)), 5.0)  # left of the Y axis
    assert on_axes(turned_doc, identity, turned.to_image(DataPoint(x=200.0, y=-20.0)), 5.0)  # below the X axis
    assert on_axes(turned_doc, identity, turned.to_image(DataPoint(x=900.0, y=0.0)), 5.0)  # on the X axis, past its end
    assert on_axes(turned_doc, identity, turned.to_image(DataPoint(x=0.0, y=400.0)), 5.0)  # on the Y axis, past its end

assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
