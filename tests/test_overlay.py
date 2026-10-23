"""Tests of the overlay renderer (pcg/overlay.py) with fake graphics items: what gets drawn for the
axes, the max power curve and the load line, on level, tilted, rotated and mirrored scans."""

from qt_stubs import FakeItem, FakeImage, FakeScene, PF, close

import pcg.overlay as ov
from pcg.axis_calibration import AxisCalibration as AC
from pcg.constants import X_UNITS, Y_UNITS
from pcg.document import Document
from pcg.load_line_model import BiasPoint, LoadLine


class BR:
    def width(self): return 20.0
    def height(self): return 10.0
    def center(self): return PF(10.0, 5.0)


class Text(FakeItem):
    def __init__(self, text):
        super().__init__(text)
        self.text = text

    def setRotation(self, r): self.rot = r
    def setTransformOriginPoint(self, p): pass
    def setFont(self, f): pass
    def boundingRect(self): return BR()
    def setPos(self, x, y): self.pos = (round(x, 2), round(y, 2))


class Path:
    def __init__(self): self.pts = []
    def moveTo(self, x, y): self.pts.append(("m", x, y))
    def lineTo(self, x, y): self.pts.append(("l", x, y))


class Anything:
    def __getattr__(self, name): return Anything()
    def __call__(self, *a, **k): return Anything()


for name, obj in dict(
    QPointF=PF, QLineF=lambda *a: tuple(a), QPolygonF=lambda pts: list(pts), QPainterPath=Path,
    QGraphicsPolygonItem=type("GPoly", (FakeItem,), {}), QGraphicsLineItem=type("GLine", (FakeItem,), {}),
    QGraphicsPathItem=type("GPath", (FakeItem,), {}), QGraphicsSimpleTextItem=Text,
    QBrush=lambda *a: None, QPen=lambda *a: None, QGraphicsItem=Anything(), Qt=Anything(),
    QColor=lambda *a: a, QFont=lambda: Anything(), cosmetic_pen=lambda color, width: ("pen", width)).items():
    setattr(ov, name, obj)

level = AC(ox=50, oy=400, angle=0, x_len=300, y_len=350, x0=0, y0=0, x1=300, y1=50)
tilted = AC(ox=50, oy=400, angle=3.8, x_len=300.67, y_len=337.9, x0=0, y0=0, x1=300, y1=100)
rotated = AC(ox=200, oy=100, angle=-171.5, x_len=250, y_len=-180, x0=10, y0=-5, x1=-40, y1=25)
mirrored = AC(ox=50, oy=40, angle=2.0, x_len=300, y_len=-350, x0=0, y0=0, x1=300, y1=50)

scene = FakeScene()
r = ov.OverlayRenderer(scene)
r.image = FakeImage(450, 450)


def drawn(method, doc, *args):
    r.doc = doc
    r._items.clear()
    scene.log.clear()
    method(*args)
    return list(scene.log)


for label, cal in [("level", level), ("tilted", tilted), ("rotated", rotated), ("mirrored", mirrored)]:
    doc = Document(axes=cal)
    log = drawn(r._draw_axes, doc)
    lines = [e[1] for e in log if e[0] == "line"]
    texts = [i for i in r._items if isinstance(i, Text)]
    ex, ey = cal.x_end()
    fx, fy = cal.y_end()
    assert (round(cal.ox, 2), round(cal.oy, 2), round(ex, 2), round(ey, 2)) in lines, label
    assert (round(cal.ox, 2), round(cal.oy, 2), round(fx, 2), round(fy, 2)) in lines, label
    titles = {t.text: t for t in texts}
    assert X_UNITS in titles and Y_UNITS in titles, label
    assert close(titles[X_UNITS].rot, -cal.angle), (label, titles[X_UNITS].rot)  # both titles follow the tilt
    assert close(titles[Y_UNITS].rot, -(90 + cal.angle)), (label, titles[Y_UNITS].rot)
    doc.power_watts = 5.0
    assert any(e[:2] == ("item", "GPoly") for e in drawn(r._draw_power_curve, doc, 5.0)), label
    for ll in (LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0), LoadLine.constant_current(current_ma=5.0)):
        doc.load_line = ll
        assert any(e[:2] == ("item", "GPoly") for e in drawn(r._draw_load_line, doc)), (label, ll)
print("drawing: ok")

# on a level scan the ticks are where the old axis-aligned code put them
lines = [e[1] for e in drawn(r._draw_axes, Document(axes=level)) if e[0] == "line"]
assert (150.0, 400.0, 150.0, 404.5) in lines, lines  # X tick at 100 V, pointing down
# Y ticks go left
assert any(abs(l[0] - 50.0) < 1e-9 and abs(l[2] - 45.5) < 1e-9 and abs(l[1] - l[3]) < 1e-9 for l in lines), lines
print("ticks on a level scan: ok")

# the power curve label sits at the last visible point
labels = []
r._overlay_label = lambda text, color, position: labels.append((text, position(BR())))
drawn(r._draw_power_curve, Document(axes=level, power_watts=5.0), 5.0)
assert labels and labels[0][0] == "5 W max", labels
del r._overlay_label

# while the pointer is on the load line a glow of translucent lines is drawn under it
pens = []
real_pen = ov.cosmetic_pen
ov.cosmetic_pen = lambda color, width: pens.append((color, width)) or real_pen(color=color, width=width)
doc = Document(axes=level, load_line=LoadLine.constant_current(current_ma=5.0))
r._load_line_highlighted = False
drawn(r._draw_load_line, doc)
assert pens == [(ov.LOAD_LINE_COLOR, 2)], pens  # only the line
pens.clear()
r._load_line_highlighted = True
log = drawn(r._draw_load_line, doc)
assert [w for c, w in pens[:-1]] == list(ov.LOAD_LINE_GLOW_WIDTHS)
assert all(c is ov.LOAD_LINE_GLOW_COLOR for c, w in pens[:-1])
assert pens[-1] == (ov.LOAD_LINE_COLOR, 2) and len(log) >= 9  # the glow first, then the line on top
assert ov.LOAD_LINE_GLOW_WIDTHS[0] == 2 + 2 * 4  # 4 pixels beyond each edge of the 2 pixel line
assert ov.LOAD_LINE_GLOW_WIDTHS == tuple(sorted(ov.LOAD_LINE_GLOW_WIDTHS, reverse=True))  # widest first
r._load_line_highlighted = False
pens.clear()
r.redraw(doc=doc, image=r.image, axes_forced=False, load_line_highlighted=True)
assert r._load_line_highlighted is True and sum(1 for c, w in pens if c is ov.LOAD_LINE_GLOW_COLOR) == 8
pens.clear()
r.redraw(doc=doc, image=r.image, axes_forced=False)
assert r._load_line_highlighted is False and not any(c is ov.LOAD_LINE_GLOW_COLOR for c, w in pens)
ov.cosmetic_pen = real_pen
print("load line highlight: ok")


# the bias point: one dot, at the preview while one is given (instead of at the bias point)
def dots(doc, preview=None):
    scene.log.clear()
    r.redraw(doc=doc, image=r.image, axes_forced=False, bias_preview=preview)
    return [e for e in scene.log if e[:2] == ("item", "QGraphicsEllipseItem")]


line = LoadLine.resistor(ra_kohm=2.0, b_plus_v=250.0)
doc = Document(axes=level, load_line=line)
assert dots(doc) == []  # no bias point, no dot
assert len(dots(doc, BiasPoint(plate_V=200.0, plate_mA=25.0))) == 1  # the preview
line.bias_point = BiasPoint(plate_V=200.0, plate_mA=25.0)
assert len(dots(doc)) == 1
assert len(dots(doc, BiasPoint(plate_V=180.0, plate_mA=35.0))) == 1  # the preview instead, not both
assert dots(Document(axes=level)) == []  # no load line

# the dot has a white ring while the load line is highlighted (the glow is its color), otherwise no outline
pens = []
real_pen = ov.cosmetic_pen
ov.cosmetic_pen = lambda color, width: pens.append((color, width)) or real_pen(color=color, width=width)
bias = BiasPoint(plate_V=200.0, plate_mA=25.0)
r._load_line_highlighted = False
drawn(r._draw_bias_point, doc, bias)
assert pens == []
r._load_line_highlighted = True
drawn(r._draw_bias_point, doc, bias)
assert pens == [(ov.BIAS_DOT_RING_COLOR, ov.BIAS_DOT_RING_WIDTH)], pens
ov.cosmetic_pen = real_pen
r._load_line_highlighted = False
print("bias point dot: ok")

# the max voltage and max current lines: drawn clipped to the plot, labeled, and skipped when off the plot
for label, cal in [("level", level), ("tilted", tilted), ("rotated", rotated), ("mirrored", mirrored)]:
    x_lo, y_lo, x_hi, y_hi = cal.data_range()
    mid_v, mid_ma = (x_lo + x_hi) / 2, (y_lo + y_hi) / 2
    labels.clear()
    r._overlay_label = lambda text, color, position: labels.append(text)
    assert any(e[:2] == ("item", "GPoly") for e in drawn(r._draw_voltage_line, Document(axes=cal), mid_v)), label
    assert any(e[:2] == ("item", "GPoly") for e in drawn(r._draw_current_line, Document(axes=cal), mid_ma)), label
    assert labels == [f"{mid_v:g} V max", f"{mid_ma:g} mA max"], (label, labels)
    labels.clear()
    assert drawn(r._draw_voltage_line, Document(axes=cal), x_hi + 1) == []  # axes changed after it was set
    assert drawn(r._draw_current_line, Document(axes=cal), y_lo - 1) == [] and labels == []
    del r._overlay_label
print("limit lines: ok")


# ---------------------------------------------------------------- redraw: what is drawn when
def count_axes(doc, forced):
    scene.log.clear()
    r.redraw(doc=doc, image=r.image, axes_forced=forced)
    return sum(1 for e in scene.log if e[0] == "line")


assert count_axes(Document(), False) == 0  # no axes: nothing
assert count_axes(Document(axes=level), False) > 2  # axes visible: axis lines and ticks
assert count_axes(Document(axes=level, axes_visible=False), False) == 0  # hidden
assert count_axes(Document(axes=level, axes_visible=False), True) > 2  # hidden, but the pointer is near a point
scene.log.clear()
r.redraw(doc=Document(axes=level, axes_visible=False, power_watts=5.0), image=r.image, axes_forced=False)
assert any(e[:2] == ("item", "GPoly") for e in scene.log) and not any(e[0] == "line" for e in scene.log)
polys = []
for doc in (Document(axes=level, axes_visible=False), Document(axes=level, axes_visible=False, max_voltage=100.0),
            Document(axes=level, axes_visible=False, max_voltage=100.0, max_current=20.0),
            Document(axes=level, axes_visible=False, max_voltage=100.0, max_current=20.0, power_watts=5.0),
            Document(axes=level, axes_visible=False, max_voltage=100.0, current_visible=False, max_current=20.0)):
    scene.log.clear()
    r.redraw(doc=doc, image=r.image, axes_forced=False)
    polys.append(sum(1 for e in scene.log if e[:2] == ("item", "GPoly")))
assert polys == [0, 1, 2, 3, 1], polys  # each defined and visible limit is drawn; the hidden one is not
scene.log.clear()
n = len(r._items)
r.redraw(doc=Document(axes=level), image=r.image, axes_forced=False)  # the old items are taken out first
assert sum(1 for e in scene.log if e[0] == "removed") == n and n > 0
scene.log.clear()
r.redraw(doc=Document(axes=level, power_watts=1.0, power_visible=False), image=None, axes_forced=False)
assert sum(1 for e in scene.log if e[0] == "line") == 0  # no image: nothing is drawn
r.forget()
assert r._items == []
print("redraw: ok")
print("ALL OK")
