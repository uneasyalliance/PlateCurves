"""Tests of the label references (pcg/labels.py) and of finding the limit curve or line under a pointer
(pcg/limit_geometry.py). No Qt."""
import sys
from dataclasses import replace

from helpers import limits
from pcg import text
from pcg.axis_calibration import AxisCalibration as AC
from pcg.display import Background, ElementDisplay, LabelDisplay, Placement, Visibility
from pcg.document import Document
from pcg.electrical_limits import CURRENT, POWER, VOLTAGE, DefinedLimit
from pcg.labels import (
    DATA_LABEL, LOAD_LINE_LABEL, X_TITLE_LABEL, Y_TITLE_LABEL, LabelKind, LabelRef, can_hide, is_shown, limit_label,
    name, placement, set_background, set_placement, set_shown)
from pcg.limit_geometry import limit_segments, nearest_limit
from pcg.load_line_model import LoadLine

cal = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=0, x1=400, y1=100)

# ---------------------------------------------------------------- names and what can be hidden
assert [name(limit_label(limit.key)) for limit in (POWER, VOLTAGE, CURRENT)] == [
    "Max power curve label", "Max voltage line label", "Max current line label"]
assert [name(r) for r in (LOAD_LINE_LABEL, DATA_LABEL, X_TITLE_LABEL, Y_TITLE_LABEL)] == [
    text.LABEL_NAME_LOAD_LINE, text.LABEL_NAME_DATA, text.LABEL_NAME_X_TITLE, text.LABEL_NAME_Y_TITLE]
assert [can_hide(r) for r in (limit_label("power"), LOAD_LINE_LABEL, DATA_LABEL)] == [True] * 3
assert not can_hide(X_TITLE_LABEL) and not can_hide(Y_TITLE_LABEL)
assert LabelRef(kind=LabelKind.LIMIT, key="power") == limit_label("power") != limit_label("current")

# ---------------------------------------------------------------- reading and changing a label's display data
doc = Document(axes=replace(cal), limits=limits(power=2.0), load_line=LoadLine.constant_current(current_ma=5.0))
assert all(is_shown(doc, r) for r in (limit_label("power"), LOAD_LINE_LABEL, DATA_LABEL, X_TITLE_LABEL))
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
set_shown(doc, DATA_LABEL, False)
assert not is_shown(doc, LOAD_LINE_LABEL) and doc.load_line.label.shown is False and doc.data_label.shown is False
set_shown(doc, X_TITLE_LABEL, False)  # the axis titles are shown with the axes
assert is_shown(doc, X_TITLE_LABEL) and not is_shown(Document(axes=None), X_TITLE_LABEL)

moved = Placement(dx=3.0, dy=-2.0, background=Background.TRANSLUCENT)
for ref in (limit_label("current"), LOAD_LINE_LABEL, DATA_LABEL, X_TITLE_LABEL, Y_TITLE_LABEL):
    doc = Document(axes=replace(cal), limits=limits(current=5.0), load_line=LoadLine.constant_current(current_ma=5.0))
    assert placement(doc, ref) == Placement()
    set_placement(doc, ref, moved)
    assert placement(doc, ref) == moved, ref
    set_background(doc, ref, Background.OPAQUE)
    assert placement(doc, ref) == Placement(3.0, -2.0, Background.OPAQUE), ref
doc = Document(axes=replace(cal), limits=limits(current=5.0), load_line=LoadLine.constant_current(current_ma=5.0))
set_placement(doc, X_TITLE_LABEL, moved)  # only that label changes
assert doc.axes.y_title == Placement() and doc.data_label == LabelDisplay() and doc.load_line.label == LabelDisplay()
nothing = Document()  # a label of something that isn't there: nothing happens
for ref in (limit_label("power"), LOAD_LINE_LABEL, X_TITLE_LABEL):
    set_placement(nothing, ref, moved)
    assert placement(nothing, ref) == Placement()
assert nothing.limits == {} and nothing.load_line is None and nothing.axes is None

# ---------------------------------------------------------------- where the limits are
x_lo, y_lo, x_hi, y_hi = cal.data_range()
volts = limit_segments(VOLTAGE, 200.0, cal)
assert volts == [(cal.to_image(volts=200.0, ma=0.0), cal.to_image(volts=200.0, ma=100.0))]
assert limit_segments(VOLTAGE, 401.0, cal) == [] and limit_segments(VOLTAGE, -1.0, cal) == []
amps = limit_segments(CURRENT, 50.0, cal)
assert amps == [(cal.to_image(volts=0.0, ma=50.0), cal.to_image(volts=400.0, ma=50.0))]
assert limit_segments(CURRENT, 101.0, cal) == []
curve = limit_segments(POWER, 5.0, cal)  # I = 5000 / V: only where it is within 0 - 100 mA, so from 50 V on
assert curve and all(a[0] >= cal.to_image(volts=49.0, ma=0.0)[0] for a, b in curve)
for a, b in curve:  # every piece lies on the curve
    for x, y in (a, b):
        v, ma = cal.to_data(px=x, py=y)
        assert abs(ma - 5000.0 / v) < 1e-6 * ma
assert limit_segments(POWER, 1e6, cal) == []  # far above the plot
raised = AC(ox=10, oy=70, angle=0, x_len=80, y_len=65, x0=0, y0=20, x1=400, y1=100)
assert limit_segments(POWER, 0.001, raised) == []  # below the plot (it starts at 20 mA)

# ---------------------------------------------------------------- the limit under a pointer
identity = lambda x, y: (x, y)
doc = Document(axes=replace(cal), limits=limits(voltage=200.0, current=50.0, power=5.0))
v_x = cal.to_image(volts=200.0, ma=0.0)[0]
c_y = cal.to_image(volts=0.0, ma=50.0)[1]
assert nearest_limit(doc, identity, (v_x + 2, 20.0), 5.0) is VOLTAGE
assert nearest_limit(doc, identity, (v_x + 8, 20.0), 5.0) is None
assert nearest_limit(doc, identity, (20.0, c_y - 2), 5.0) is CURRENT
px, py = cal.to_image(volts=100.0, ma=50.0)  # where the max power curve crosses the max current line
assert nearest_limit(doc, identity, (px + 1, py + 1), 5.0) in (POWER, CURRENT)
on_curve = cal.to_image(volts=250.0, ma=20.0)  # the max power curve at 250 V
assert nearest_limit(doc, identity, (on_curve[0], on_curve[1] + 1), 5.0) is POWER
assert nearest_limit(Document(axes=None), identity, (0.0, 0.0), 5.0) is None
doc.limits["voltage"] = DefinedLimit(200.0, ElementDisplay(Visibility.HIDDEN))  # a hidden line can't be hit
assert nearest_limit(doc, identity, (v_x, 20.0), 5.0) is None
doc.limits["voltage"] = DefinedLimit(200.0, ElementDisplay(Visibility.LABEL_HIDDEN))
assert nearest_limit(doc, identity, (v_x, 20.0), 5.0) is VOLTAGE
zoomed = lambda x, y: (2 * x, 2 * y)  # the tolerance is in viewport pixels
assert nearest_limit(doc, zoomed, (2 * v_x + 4, 40.0), 5.0) is VOLTAGE
assert nearest_limit(doc, zoomed, (2 * v_x + 7, 40.0), 5.0) is None

assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
