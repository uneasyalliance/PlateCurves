#
#  test_overlay.py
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

"""Tests of the overlay renderer (pcg/ui/overlay.py) with fake graphics items: what gets drawn for the
axes, the max power curve and the load line, on level, tilted, rotated and mirrored scans."""

import contextlib

from qt_stubs import FakeItem, FakeImage, FakeScene, PF, close

import math
from dataclasses import replace

from helpers import patched, limits

import pcg.ui.graph_labels as gl
import pcg.ui.overlay as ov
from pcg.ui.graph_labels import GraphLabels
from pcg.core.aliases import DataPoint, ImagePoint, ImageVector
from pcg.core.ac_load_line import AcLoadLine
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg import strings as STR
from pcg.core.document import Document
from pcg.core.electrical_limits import DefinedLimit
from pcg.core.graph_type import GraphType
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.core.line_with_tangents import LoadLineKind


def tag_v(volts):
    return STR.LIMIT_TAG_VOLTAGE.format(volts=STR.volts(volts))


def tag_ma(ma):
    return STR.LIMIT_TAG_CURRENT.format(ma=STR.milliamps(ma))


def tag_w(watts):
    return STR.LIMIT_TAG_POWER.format(watts=STR.watts(watts))


class BR:
    def width(self): return 20.0
    def height(self): return 10.0
    def center(self): return PF(10.0, 5.0)
    def adjusted(self, *a): return self
    def contains(self, p): return 0 <= p.x() <= 20 and 0 <= p.y() <= 10


class Text(FakeItem):
    def __init__(self, text):
        super().__init__(text)
        self.text = text

    def setRotation(self, r): self.rot = r
    def setTransformOriginPoint(self, p): pass
    def setFont(self, f): pass
    def boundingRect(self): return BR()
    def mapFromScene(self, p): return PF(p.x() - self.pos[0], p.y() - self.pos[1])

    def setPos(self, x, y=None):
        x, y = (x.x(), x.y()) if y is None else (x, y)
        self.pos = (round(x, 2), round(y, 2))

    def setTransform(self, t): self.transform = t


class Transform:
    """A QTransform that remembers the calls made on it."""

    def __init__(self): self.calls = []

    def translate(self, x, y):
        self.calls.append(("translate", round(x, 3), round(y, 3)))
        return self

    def rotate(self, degrees):
        self.calls.append(("rotate", round(degrees, 3)))
        return self


class Path:
    def __init__(self): self.pts = []
    def moveTo(self, x, y): self.pts.append(("m", x, y))
    def lineTo(self, x, y): self.pts.append(("l", x, y))


class Anything:
    def __getattr__(self, name): return Anything()
    def __call__(self, *a, **k): return Anything()


FAKE_QT = dict(
    QPointF=PF, qpointf=lambda point: PF(point[0], point[1]), QLineF=lambda *a: tuple(a), QPolygonF=lambda pts: list(pts), QPainterPath=Path,
    QGraphicsPolygonItem=type("GPoly", (FakeItem,), {}), QGraphicsLineItem=type("GLine", (FakeItem,), {}),
    QGraphicsPathItem=type("GPath", (FakeItem,), {}), QGraphicsSimpleTextItem=Text,
    
    QBrush=lambda *a: None, QPen=lambda *a: None, QGraphicsItem=Anything(), Qt=Anything(),
    QColor=lambda *a: a, QTransform=lambda: Transform(), QFont=lambda: Anything(),
    cosmetic_pen=lambda color, width: ("pen", width),
    dashed_cosmetic_pen=lambda color, width, dash=None: ("dashed pen", width, dash))

level = AC(origin=ImagePoint(x=50, y=400), angle_deg=0, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)
tilted = AC(origin=ImagePoint(x=50, y=400), angle_deg=3.8, x_len_px=300.67, y_len_px=337.9, x0_V=0, y0_mA=0,
        x1_V=300, y1_mA=100)
rotated = AC(origin=ImagePoint(x=200, y=100), angle_deg=-171.5, x_len_px=250, y_len_px=-180, x0_V=10, y0_mA=-5,
        x1_V=-40, y1_mA=25)
mirrored = AC(origin=ImagePoint(x=50, y=40), angle_deg=2.0, x_len_px=300, y_len_px=-350, x0_V=0, y0_mA=0, x1_V=300,
        y1_mA=50)


@contextlib.contextmanager
def drawing():
    """An overlay renderer on a fake scene, with the Qt names it and the labels draw with replaced by fakes. Gives the
    renderer, the scene and the list the background rectangles are recorded in."""
    backgrounds = []  # the background rectangles made (rect, parent)
    fakes = dict(FAKE_QT, QGraphicsRectItem=lambda *a: backgrounds.append(a) or FakeItem())
    scene = FakeScene()
    with patched(ov, **fakes), patched(gl, **{name: obj for name, obj in fakes.items() if hasattr(gl, name)}):
        r = ov.OverlayRenderer(scene=scene, graph_labels=GraphLabels(scene=scene, host=None))  # (no commands here)
        r._image = FakeImage(450, 450)
        yield r, scene, backgrounds


def items(r):
    """Everything the overlay has in the scene: its own items and the labels' texts."""
    return r._items + [drawn_one.item for drawn_one in r._graph_labels._drawn]


def drawn(r, method, doc, *args):
    r._doc = doc
    r._items.clear()
    r._graph_labels.clear(r._image)
    r._scene.log.clear()
    method(*args)
    return list(r._scene.log)


from pcg.calc.gauge_geometry import Gauge
from pcg.calc.grid_geometry import tangent_direction, tangent_length

LENGTH = tangent_length(450)  # (8% of the image height, in image pixels)


def ticks_and_labels(r, doc, **kw):
    r._scene.log.clear()
    r.redraw(doc=doc, image=r._image, axes_forced=False, **kw)
    grid_ticks = [i for i in r._items if getattr(i, "z", None) == ov.Z_GRID_TICK]
    texts = [i for i in r._items if isinstance(i, Text) and hasattr(i, "transform") and i.z == ov.Z_TEXT]
    return grid_ticks, texts


# the lines (with the tick marks), the numbers and the titles are drawn separately; the layout does not change
def axis_parts(r, lines, numbers, titles):
    log = drawn(r, r._draw_axes, Document(axes=level), lines, numbers, titles)
    texts = [i for i in items(r) if isinstance(i, Text)]
    return [e for e in log if e[0] == "line"], texts


# the operating point: one dot, at the preview while one is given (instead of at the operating point)
def dots(r, doc, preview=None):
    r._scene.log.clear()
    r.redraw(doc=doc, image=r._image, axes_forced=False, operating_preview=preview)
    return [e for e in r._scene.log if e[:2] == ("item", "QGraphicsEllipseItem")]


# ---------------------------------------------------------------- redraw: what is drawn when
def count_axes(r, doc, forced):
    r._scene.log.clear()
    r.redraw(doc=doc, image=r._image, axes_forced=forced)
    return sum(1 for e in r._scene.log if e[0] == "line")


# ---------------------------------------------------------------- labels: offsets, backgrounds, visibility
from pcg.core.display import Background, LabelSettings, LabeledElementVisibility


def texts_drawn(r, backgrounds, doc, preview=None, fit=1.0):
    """(text, position) of every text item drawn by a full redraw, and the backgrounds made."""
    r._scene.log.clear()
    backgrounds.clear()
    made = []
    text_item = lambda text: made.append(Text(text)) or made[-1]
    with patched(ov, QGraphicsSimpleTextItem=text_item), patched(gl, QGraphicsSimpleTextItem=text_item):
        r.redraw(doc=doc, image=FakeImage(450, 450), axes_forced=False, operating_preview=preview, fit_scale=fit)
    return {t.text: t.pos for t in made}


# the user's own labels: drawn where they were put (moved by their offset), found by the pointer
from pcg.core.free_label import FreeLabel  # noqa: E402


# grid voltage tangents and labels, and the operating dot (drawn while they are marked too)


def halos(r):
    """(the pale layers under the tangents, the pale outlines behind the labels) from the last redraw."""
    layers = [i for i in r._items if getattr(i, "z", None) == ov.Z_GRID_HALO]
    outlines = [i for i in r._items if isinstance(i, Text) and getattr(i, "z", None) == ov.Z_GRID_LABEL_HALO]
    return layers, outlines


####################################################################################################
##  AXES  >  Drawing axes and ticks
####################################################################################################
def test_drawing_axes_and_ticks():
    with drawing() as (r, _scene, _backgrounds):
        for label, cal in [("level", level), ("tilted", tilted), ("rotated", rotated), ("mirrored", mirrored)]:
            doc = Document(axes=cal)
            log = drawn(r, r._draw_axes, doc, True, True, True)
            lines = [e[1] for e in log if e[0] == "line"]
            texts = [i for i in items(r) if isinstance(i, Text)]
            ex, ey = cal.x_end()
            fx, fy = cal.y_end()
            assert (round(cal.origin.x, 2), round(cal.origin.y, 2), round(ex, 2), round(ey, 2)) in lines, label
            assert (round(cal.origin.x, 2), round(cal.origin.y, 2), round(fx, 2), round(fy, 2)) in lines, label
            titles = {t.text: t for t in texts}
            assert STR.AXIS_X_UNITS in titles and STR.AXIS_Y_UNITS in titles, label
            x_title = titles[STR.AXIS_X_UNITS]
            assert close(x_title.rot, -cal.angle_deg), (label, x_title.rot)  # both titles follow the tilt
            assert close(titles[STR.AXIS_Y_UNITS].rot, -(90 + cal.angle_deg)), (label, titles[STR.AXIS_Y_UNITS].rot)
            doc.electrical_limits = limits(power=5.0)
            assert any(e[:2] == ("item", "GPoly") for e in drawn(r, r._draw_power_curve, doc, DefinedLimit(value=5.0))), label
            for ll in (LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0), LoadLine.constant_current(current_mA=5.0)):
                doc.load_line = ll
                assert any(e[:2] == ("item", "GPoly") for e in drawn(r, r._draw_dc_load_line, doc)), (label, ll)
        print("drawing: ok")


def test_ticks_on_a_level_scan():
    with drawing() as (r, _scene, _backgrounds):
        # on a level scan the ticks are where the old axis-aligned code put them
        lines = [e[1] for e in drawn(r, r._draw_axes, Document(axes=level), True, True, True) if e[0] == "line"]
        assert (150.0, 400.0, 150.0, 404.5) in lines, lines  # X tick at 100 V, pointing down
        # Y ticks go left
        assert any(abs(l[0] - 50.0) < 1e-9 and abs(l[2] - 45.5) < 1e-9 and abs(l[1] - l[3]) < 1e-9 for l in lines), lines
        print("ticks on a level scan: ok")

        all_lines, all_texts = axis_parts(r, True, True, True)
        title_texts = {STR.AXIS_X_UNITS, STR.AXIS_Y_UNITS}
        numbers_at = {t.text: t.pos for t in all_texts if t.text not in title_texts}
        titles_at = {t.text: t.pos for t in all_texts if t.text in title_texts}
        assert all_lines and numbers_at and set(titles_at) == title_texts

        no_lines, texts = axis_parts(r, False, True, True)
        assert no_lines == [] and {t.text: t.pos for t in texts if t.text not in title_texts} == numbers_at
        assert all(t.visible for t in texts) and {t.text: t.pos for t in texts if t.text in title_texts} == titles_at

        lines_only, texts = axis_parts(r, True, False, False)
        assert lines_only == all_lines and not any(t.text in title_texts for t in texts)
        assert texts and not any(t.visible for t in texts), "the numbers are not shown"

        _, texts = axis_parts(r, True, False, True)
        assert {t.text: t.pos for t in texts if t.text in title_texts} == titles_at, "the titles stay where they were"
        assert [t.visible for t in texts if t.text in title_texts] == [True, True]
        assert not any(t.visible for t in texts if t.text not in title_texts)

        _, texts = axis_parts(r, True, True, False)
        assert not any(t.text in title_texts for t in texts) and all(t.visible for t in texts)


def test_axis_parts_drawn_separately():
    with drawing() as (r, _scene, _backgrounds):
        # redraw: which of the three is drawn, and what forces them; the titles are near black like the free labels
        drew = []
        r._draw_axes = lambda lines, numbers, titles: drew.append((lines, numbers, titles))
        for flags, forced, expected in [
                ((True, True, True), False, (True, True, True)),
                ((False, True, False), False, (False, True, False)),
                ((False, False, True), False, (False, False, True)),
                ((False, False, False), False, None),
                ((False, False, False), True, (True, True, True))]:
            drew.clear()
            r.redraw(doc=Document(axes=replace(level, lines_visible=flags[0], numbers_visible=flags[1],
                    titles_visible=flags[2])),
                     image=r._image, axes_forced=forced)
            assert drew == ([] if expected is None else [expected]), (flags, forced, drew)
        del r._draw_axes
        drawn(r, r._draw_axes, Document(axes=level), True, True, True)
        colors = {drawn_one.spec.text: drawn_one.spec.color for drawn_one in r._graph_labels._drawn}
        assert colors[STR.AXIS_X_UNITS] is ov.TEXT_LABEL_COLOR and colors[STR.AXIS_Y_UNITS] is ov.TEXT_LABEL_COLOR, colors
        assert colors["100"] is ov.AXIS_COLOR if "100" in colors else True
        print("axis lines, numbers and titles separately: ok")


####################################################################################################
##  ELECTRICAL LIMITS  >  Drawing
####################################################################################################
def test_power_curve_label():
    with drawing() as (r, _scene, _backgrounds):
        # the power curve label sits at the last visible point
        labels = []
        dashes = []
        real_dashed = ov.dashed_cosmetic_pen
        with patched(ov, dashed_cosmetic_pen=lambda color, width, dash=None: dashes.append((color, width, dash)) or real_dashed(
                color=color, width=width, dash=dash)):
            r._graph_labels.draw = lambda label, angle=None: labels.append((label.text, label.place(BR()), label.color))
            drawn(r, r._draw_power_curve, Document(axes=level, electrical_limits=limits(power=5.0)), DefinedLimit(value=5.0))
            assert labels and labels[0][0] == "5 W max", labels
            # the limits are thin dashed light brown lines, and their tags the same color, two thirds of the usual text height
            halo_width = ov.LIMIT_WIDTH + ov.LIMIT_HALO_EXTRA
            halo_dash = (ov.EVEN_DASH[0] * ov.LIMIT_WIDTH / halo_width, ov.EVEN_DASH[1] * ov.LIMIT_WIDTH / halo_width)
            stroke = [(ov.LIMIT_HALO_COLOR, halo_width, halo_dash), (ov.LIMIT_COLOR, ov.LIMIT_WIDTH, ov.EVEN_DASH)]
            assert dashes == stroke and ov.LIMIT_WIDTH < 2, dashes  # (a pale halo of the same dashes under them)
            assert abs(halo_dash[0] * halo_width - ov.EVEN_DASH[0] * ov.LIMIT_WIDTH) < 1e-9, "the same lengths in pixels"
            assert ov.EVEN_DASH[0] == ov.EVEN_DASH[1], "the dash and the gap are equal"
            assert labels[0][2] is ov.LIMIT_COLOR
            # every label has the one size: LABEL_SIZE_FRACTION of the image's smaller side, at least LABEL_SIZE_LEAST
            side = min(r._image.width(), r._image.height())
            assert r._font_px() == max(gl.LABEL_SIZE_LEAST, int(side * gl.LABEL_SIZE_FRACTION * gl.LABEL_SIZE_SCALE)), r._font_px()
            assert not hasattr(r, "_limit_font_px") and not hasattr(r, "_font")
            del r._graph_labels.draw
            dashes.clear()
            drawn(r, r._draw_voltage_line, Document(axes=level, electrical_limits=limits(voltage=100.0)), DefinedLimit(value=100.0))
            drawn(r, r._draw_current_line, Document(axes=level, electrical_limits=limits(current=5.0)), DefinedLimit(value=5.0))
            assert dashes == stroke * 2, dashes
            ov.dashed_cosmetic_pen = real_dashed

            # the max voltage and max current lines: drawn clipped to the plot, labeled, and skipped when off the plot
            for label, cal in [("level", level), ("tilted", tilted), ("rotated", rotated), ("mirrored", mirrored)]:
                x_lo, y_lo, x_hi, y_hi = (cal.data_rect().left, cal.data_rect().top, cal.data_rect().right,
                                          cal.data_rect().bottom)
                mid_v, mid_ma = (x_lo + x_hi) / 2, (y_lo + y_hi) / 2
                labels.clear()
                r._graph_labels.draw = lambda label, angle=None: labels.append(label.text)
                assert any(e[:2] == ("item", "GPoly") for e in drawn(r, r._draw_voltage_line, Document(axes=cal), DefinedLimit(value=mid_v))), label
                assert any(e[:2] == ("item", "GPoly") for e in drawn(r, r._draw_current_line, Document(axes=cal), DefinedLimit(value=mid_ma))), label
                assert labels == [tag_v(mid_v), tag_ma(mid_ma)], (label, labels)
                labels.clear()
                assert drawn(r, r._draw_voltage_line, Document(axes=cal), DefinedLimit(value=x_hi + 1)) == []  # axes changed after it was set
                assert drawn(r, r._draw_current_line, Document(axes=cal), DefinedLimit(value=y_lo - 1)) == [] and labels == []
                del r._graph_labels.draw
            print("limit lines: ok")


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  DC load line: drawing and glow
####################################################################################################
def test_load_line_glow():
    with drawing() as (r, _scene, _backgrounds):
        # while the pointer is on the load line a glow of translucent lines is drawn under it
        pens = []
        real_pen = ov.cosmetic_pen
        with patched(ov, cosmetic_pen=lambda color, width: pens.append((color, width)) or real_pen(color=color, width=width)):
            real_flat = ov.flat_cosmetic_pen
            with patched(ov, flat_cosmetic_pen=lambda color, width: pens.append((color, width)) or real_flat(color=color, width=width)):
                doc = Document(axes=level, load_line=LoadLine.constant_current(current_mA=5.0))
                r._highlighted_lines = ()
                drawn(r, r._draw_dc_load_line, doc)
                assert pens == [(ov.DC_LOAD_LINE_COLOR, 2)], pens  # only the line
                pens.clear()
                r._highlighted_lines = (LoadLineKind.DC,)
                log = drawn(r, r._draw_dc_load_line, doc)
                assert [w for c, w in pens[:-1]] == list(ov.LOAD_LINE_GLOW_WIDTHS)
                assert all(c is ov.DC_LOAD_LINE_GLOW_COLOR for c, w in pens[:-1])
                assert pens[-1] == (ov.DC_LOAD_LINE_COLOR, 2) and len(log) >= 9  # the glow first, then the line on top
                assert ov.LOAD_LINE_GLOW_WIDTHS[0] == 2 + 2 * 4  # 4 pixels beyond each edge of the 2 pixel line
                assert ov.LOAD_LINE_GLOW_WIDTHS == tuple(sorted(ov.LOAD_LINE_GLOW_WIDTHS, reverse=True))  # widest first
                r._highlighted_lines = ()
                pens.clear()
                r.redraw(doc=doc, image=r._image, axes_forced=False, highlighted_lines=(LoadLineKind.DC,))
                assert r._highlighted_lines == (LoadLineKind.DC,) and sum(1 for c, w in pens if c is ov.DC_LOAD_LINE_GLOW_COLOR) == 8
                pens.clear()
                r.redraw(doc=doc, image=r._image, axes_forced=False)
                assert r._highlighted_lines == () and not any(c is ov.DC_LOAD_LINE_GLOW_COLOR for c, w in pens)
                # the AC load line has its own glow (its green), drawn when the pointer is on it
                ac_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0)
                ac_line.operating_point_plate_V = 150.0
                ac_line.ac_load_line = AcLoadLine(rl_kohm=20.0)
                ac_doc = Document(axes=level, load_line=ac_line)
                for ac_on in (False, True):
                    r._highlighted_lines = (LoadLineKind.AC,) if ac_on else ()
                    pens.clear()
                    drawn(r, r._draw_ac_load_line, ac_doc, 150.0)
                    glow = [w for c, w in pens if c is ov.AC_LOAD_LINE_GLOW_COLOR]
                    assert glow == (list(ov.LOAD_LINE_GLOW_WIDTHS) if ac_on else []), (ac_on, pens)
                r._highlighted_lines = ()
                # the band the operating point of a line with a cathode resistor must be in, under the line, only while it is unknown
                band_line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=300.0, rk_kohm=0.1)
                band_doc = Document(axes=level, load_line=band_line)
                halo = (ov.OPERATING_BAND_HALO_COLOR, ov.OPERATING_BAND_WIDTH + ov.OPERATING_BAND_HALO_EXTRA)
                band = (ov.OPERATING_BAND_COLOR, ov.OPERATING_BAND_WIDTH)
                r._highlighted_lines = ()
                pens.clear()
                drawn(r, r._draw_dc_load_line, band_doc)
                assert pens == [(ov.DC_LOAD_LINE_COLOR, 2), halo, band], "no tangents: the whole line is the band"
                band_line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1)]
                pens.clear()
                log = drawn(r, r._draw_dc_load_line, band_doc)
                assert pens == [(ov.DC_LOAD_LINE_COLOR, 2), halo, band], pens  # the line, then under it the pale halo and band
                band_line.tangents.marked = [GridTangent(grid_V=-2.0, plate_V=100.0, slope_mA_per_V=0.1),
                                           GridTangent(grid_V=-6.0, plate_V=260.0, slope_mA_per_V=0.1)]
                pens.clear()
                drawn(r, r._draw_dc_load_line, band_doc)
                assert pens == [(ov.DC_LOAD_LINE_COLOR, 2)], "the point can be calculated: no band"
                ov.flat_cosmetic_pen = real_flat
                ov.cosmetic_pen = real_pen
                print("load line highlight: ok")


def test_load_line_parts_shown():
    with drawing() as (r, scene, _backgrounds):
        _, texts = axis_parts(r, True, True, False)

        # what of the load line is drawn (the visibility dialog): a label only with the item it belongs to
        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
        line.tangents.marked = [
            GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.5),
            GridTangent(grid_V=-3.0, plate_V=200.0, slope_mA_per_V=0.1)]
        line.operating_point_plate_V = 150.0
        doc = Document(axes=replace(level, lines_visible=False, numbers_visible=False, titles_visible=False), load_line=line)
        tag = "Ra = 2 k\u03a9"

        def parts(r, **kw):
            """(the line, the dots, the tangent ticks incl. the interpolated one, the grid labels, the Ra tag drawn?)."""
            grid_ticks, texts = ticks_and_labels(r, doc, **kw)
            drawn_line = [e for e in scene.log if e[:2] == ("item", "GPoly")]
            dots = [e for e in scene.log if e[:2] == ("item", "QGraphicsEllipseItem")]
            r.redraw(doc=doc, image=r._image, axes_forced=False, **kw)
            return (len(drawn_line), len(dots), len(grid_ticks), [t.text for t in texts],
                    tag in {i.text for i in items(r) if isinstance(i, Text)})

        assert parts(r) == (1, 1, 3, ["-1", "-3", "-2"], True), parts(r)
        line.visibility = LabeledElementVisibility.HIDDEN
        assert parts(r) == (0, 1, 3, ["-1", "-3", "-2"], False), parts(r)  # no line, no label; the rest stays
        line.visibility, line.operating_point_visible = LabeledElementVisibility.SHOWN, False
        assert parts(r) == (1, 0, 3, ["-1", "-3", "-2"], True), parts(r)
        line.operating_point_visible, line.tangents.visible = True, False
        assert parts(r) == (1, 1, 1, ["-2"], True), parts(r)  # only the interpolated tangent and its label
        line.tangents.visible, line.interpolated_tangent_visible = True, False
        assert parts(r) == (1, 1, 2, ["-1", "-3"], True), parts(r)
        line.tangents.visible = False
        assert parts(r) == (1, 1, 0, [], True), parts(r)  # neither: no grid labels, though they are on
        assert line.tangents.labels_visible
        line.visibility, line.operating_point_visible = LabeledElementVisibility.HIDDEN, False
        assert parts(r) == (0, 0, 0, [], False), parts(r)  # everything hidden
        assert parts(r, load_line_forced=True) == (1, 1, 3, ["-1", "-3", "-2"], True), "a tool at work shows it all"
        print("load line parts: ok")


####################################################################################################
##  DC LOAD LINE AND OPERATING POINT  >  Operating point: drag, drawing, file
####################################################################################################
def test_operating_point_dot():
    with drawing() as (r, _scene, _backgrounds):
        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
        doc = Document(axes=level, load_line=line)
        assert dots(r, doc) == []  # no operating point, no dot
        assert len(dots(r, doc, 200.0)) == 1  # the preview
        line.operating_point_plate_V = 200.0
        assert len(dots(r, doc)) == 1
        assert len(dots(r, doc, 180.0)) == 1  # the preview instead, not both
        assert dots(r, Document(axes=level)) == []  # no load line

        # the dot has a white ring while the load line is highlighted (the glow is its color), otherwise no outline
        pens = []
        real_pen = ov.cosmetic_pen
        with patched(ov, cosmetic_pen=lambda color, width: pens.append((color, width)) or real_pen(color=color, width=width)):
            real_flat = ov.flat_cosmetic_pen
            with patched(ov, flat_cosmetic_pen=lambda color, width: pens.append((color, width)) or real_flat(color=color, width=width)):
                operating = 200.0
                r._highlighted_lines = ()
                drawn(r, r._draw_operating_point, doc, operating)
                assert pens == []
                r._highlighted_lines = (LoadLineKind.DC,)
                drawn(r, r._draw_operating_point, doc, operating)
                assert pens == [(ov.OPERATING_DOT_RING_COLOR, ov.OPERATING_DOT_RING_WIDTH)], pens  # orange dot, ringed
                pens.clear()
                drawn(r, r._draw_operating_point, doc, operating, True)  # while marking grid tangents: blue, ringed too
                assert pens == [(ov.OPERATING_DOT_RING_COLOR, ov.OPERATING_DOT_RING_WIDTH)], pens
                ov.cosmetic_pen = real_pen
                r._highlighted_lines = ()
                print("operating point dot: ok")


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Visibility: model, file, redraw
####################################################################################################
def test_what_redraw_draws():
    with drawing() as (r, scene, _backgrounds):
        hid = replace(level, lines_visible=False)
        assert count_axes(r, Document(), False) == 0  # no axes: nothing
        assert count_axes(r, Document(axes=level), False) > 2  # axes visible: axis lines and ticks
        assert count_axes(r, Document(axes=hid), False) == 0  # hidden
        assert count_axes(r, Document(axes=hid), True) > 2  # hidden, but the pointer is near a point
        scene.log.clear()
        r.redraw(doc=Document(axes=hid, electrical_limits=limits(power=5.0)), image=r._image, axes_forced=False)
        assert any(e[:2] == ("item", "GPoly") for e in scene.log) and not any(e[0] == "line" for e in scene.log)
        polys = []
        for doc in (Document(axes=hid), Document(axes=hid, electrical_limits=limits(voltage=100.0)),
                    Document(axes=hid, electrical_limits=limits(voltage=100.0, current=20.0)),
                    Document(axes=hid, electrical_limits=limits(power=5.0, voltage=100.0, current=20.0)),
                    Document(axes=hid, electrical_limits=limits(voltage=100.0, current=20.0, hidden=("current",)))):
            r._scene.log.clear()
            r.redraw(doc=doc, image=r._image, axes_forced=False)
            polys.append(sum(1 for e in scene.log if e[:2] == ("item", "GPoly")))
        assert polys == [0, 2, 4, 6, 2], polys  # each shown limit: a halo and its dashes; the hidden one is not drawn
        scene.log.clear()
        n = len(items(r))
        r.redraw(doc=Document(axes=level), image=r._image, axes_forced=False)  # the old items are taken out first
        assert sum(1 for e in scene.log if e[0] == "removed") == n and n > 0
        scene.log.clear()
        r.redraw(doc=Document(axes=level, electrical_limits=limits(power=1.0, hidden=("power",))), image=None, axes_forced=False)
        assert sum(1 for e in scene.log if e[0] == "line") == 0  # no image: nothing is drawn
        r.clear()
        assert r._items == []
        print("redraw: ok")


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Labels: drawing and hit testing
####################################################################################################
def test_label_offsets_and_backgrounds():
    with drawing() as (r, scene, backgrounds):
        hid = replace(level, lines_visible=False)

        plain = texts_drawn(r, backgrounds, Document(axes=hid, electrical_limits=limits(voltage=100.0)))
        assert tag_v(100) in plain and backgrounds == []  # transparent: no background item
        x0, y0 = plain[tag_v(100)]
        moved = Document(axes=hid, electrical_limits=limits(voltage=100.0))
        moved.electrical_limits["voltage"] = DefinedLimit(100.0, label_settings=LabelSettings(offset=ImageVector(7.0, -4.0)))
        assert texts_drawn(r, backgrounds, moved)[tag_v(100)] == (round(x0 + 7.0, 2), round(y0 - 4.0, 2))  # offset from where it would be
        moved.electrical_limits["voltage"] = DefinedLimit(100.0, label_settings=LabelSettings(offset=ImageVector(-9999.0, 9999.0)))
        x, y = texts_drawn(r, backgrounds, moved)[tag_v(100)]
        assert x == 0.0 and y == 450.0 - 10.0  # kept on the image (the fake text is 20 x 10)
        for background, count in ((Background.OPAQUE, 1), (Background.TRANSLUCENT, 1), (Background.TRANSPARENT, 0)):
            moved.electrical_limits["voltage"] = DefinedLimit(100.0, label_settings=LabelSettings(background=background))
            texts_drawn(r, backgrounds, moved)
            assert len(backgrounds) == count, background
        # a border is a rectangle too, even behind a transparent label; the pen is as wide as the text is tall / 15
        moved.electrical_limits["voltage"] = DefinedLimit(100.0, label_settings=LabelSettings(border=True))
        texts_drawn(r, backgrounds, moved)
        assert len(backgrounds) == 1, "a transparent label with a border has a rectangle"
        # the label hidden or the element hidden: the line (if shown) but no label
        for visibility, line_drawn, label_drawn in ((LabeledElementVisibility.SHOWN, True, True), (LabeledElementVisibility.LABEL_HIDDEN, True, False),
                                                    (LabeledElementVisibility.HIDDEN, False, False)):
            moved.electrical_limits["voltage"] = DefinedLimit(100.0, visibility=visibility)
            shown = texts_drawn(r, backgrounds, moved)
            assert (tag_v(100) in shown) == label_drawn, visibility
            assert any(e[:2] == ("item", "GPoly") for e in scene.log) == line_drawn, visibility
        for key, tag in (("power", tag_w(5)), ("current", tag_ma(20))):  # the other limits work the same way
            both = Document(axes=hid, electrical_limits=limits(power=5.0, current=20.0))
            assert tag in texts_drawn(r, backgrounds, both)
            both.electrical_limits[key] = DefinedLimit(both.electrical_limits[key].value, visibility=LabeledElementVisibility.LABEL_HIDDEN)
            assert tag not in texts_drawn(r, backgrounds, both)


def test_load_line_label():
    with drawing() as (r, _scene, backgrounds):
        hid = replace(level, lines_visible=False)

        # the load line's label: moved, with a background, or hidden
        line = LoadLine.constant_current(current_mA=20.0)
        doc = Document(axes=hid, load_line=line)
        x0, y0 = texts_drawn(r, backgrounds, doc)[STR.LOAD_LINE_TAG_CURRENT.format(current=STR.milliamps(20))]
        line.label_settings = LabelSettings(offset=ImageVector(3.0, 5.0), background=Background.OPAQUE)
        assert texts_drawn(r, backgrounds, doc)[STR.LOAD_LINE_TAG_CURRENT.format(current=STR.milliamps(20))] == (
                round(x0 + 3.0, 2), round(y0 + 5.0, 2)) and len(backgrounds) == 1
        line.visibility = LabeledElementVisibility.LABEL_HIDDEN
        assert STR.LOAD_LINE_TAG_CURRENT.format(current=STR.milliamps(20)) not in texts_drawn(r, backgrounds, doc)
        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
        doc = Document(axes=hid, load_line=line)
        assert "Ra = 2 k\u03a9" in texts_drawn(r, backgrounds, doc)
        line.visibility = LabeledElementVisibility.LABEL_HIDDEN
        assert "Ra = 2 k\u03a9" not in texts_drawn(r, backgrounds, doc)
        doc = Document(axes=hid, load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0, rk_kohm=0.5))
        assert "Ra = 2 k\u03a9\nRk = 500 \u03a9" in texts_drawn(r, backgrounds, doc), list(texts_drawn(r, backgrounds, doc))  # a second line for Rk


def test_ac_load_line_label():
    with drawing() as (r, _scene, backgrounds):
        # the AC line's label is placed like the DC line's: lifted off the line, and left out only when it is hidden
        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
        line.operating_point_plate_V = 100.0
        line.ac_load_line = AcLoadLine(rl_kohm=2.0)
        doc = Document(axes=replace(level, lines_visible=False), load_line=line)
        tag = STR.AC_LOAD_LINE_TAG.format(rac=STR.kilohms(1.0))
        near = texts_drawn(r, backgrounds, doc, fit=1.0)[tag]
        far = texts_drawn(r, backgrounds, doc, fit=0.5)[tag]  # (a smaller fit zoom lifts it further)
        assert far[0] > near[0] and far[1] < near[1], (near, far)  # up and to the right of a falling line
        line.ac_load_line.visibility = LabeledElementVisibility.LABEL_HIDDEN
        assert tag not in texts_drawn(r, backgrounds, doc)
        print("AC load line label: ok")


def test_axis_title_labels():
    with drawing() as (r, _scene, backgrounds):
        # the axis titles: moved and with a background; the tick values have neither
        base = texts_drawn(r, backgrounds, Document(axes=level))
        assert backgrounds == []
        titled = Document(axes=replace(level, x_title_settings=LabelSettings(offset=ImageVector(6.0, -2.0), background=Background.OPAQUE)))
        moved_titles = texts_drawn(r, backgrounds, titled)
        assert len(backgrounds) == 1
        x_base = base[STR.AXIS_X_UNITS]
        assert moved_titles[STR.AXIS_X_UNITS] == (round(x_base[0] + 6.0, 2), round(x_base[1] - 2.0, 2))
        assert moved_titles[STR.AXIS_Y_UNITS] == base[STR.AXIS_Y_UNITS]
        assert {k: v for k, v in moved_titles.items() if k not in (STR.AXIS_X_UNITS, STR.AXIS_Y_UNITS)} == {
            k: v for k, v in base.items() if k not in (STR.AXIS_X_UNITS, STR.AXIS_Y_UNITS)}


def test_operating_values_not_drawn():
    with drawing() as (r, _scene, backgrounds):
        hid = replace(level, lines_visible=False)

        # the operating point's values are in the side panel, not drawn as a label on the graph
        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
        doc = Document(axes=hid, load_line=line)
        line.operating_point_plate_V = 200.0
        reading = STR.volts(200.0)
        assert reading not in texts_drawn(r, backgrounds, doc) and not any(t.startswith("Vp") for t in texts_drawn(r, backgrounds, doc, preview=180.0))
        print("labels: ok")


def test_label_under_a_position():
    with drawing() as (r, _scene, backgrounds):
        # finding the label under a scene position (for the right-click menu)

        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
        line.operating_point_plate_V = 200.0
        doc = Document(axes=level, electrical_limits=limits(power=5.0, voltage=100.0, current=20.0), load_line=line)
        positions = texts_drawn(r, backgrounds, doc)
        by_text = {
            tag_w(5): doc.electrical_limits["power"].label_settings, tag_v(100): doc.electrical_limits["voltage"].label_settings,
            tag_ma(20): doc.electrical_limits["current"].label_settings, "Ra = 2 k\u03a9": line.label_settings,
            STR.AXIS_X_UNITS: doc.axes.x_title_settings, STR.AXIS_Y_UNITS: doc.axes.y_title_settings}
        assert set(by_text) <= set(positions), set(by_text) - set(positions)
        for drawn_text, settings in by_text.items():
            x, y = positions[drawn_text]
            found = r._graph_labels.label_at((x + 5, y + 4))  # inside the text
            assert found.settings is settings and found.text == drawn_text, (drawn_text, found)
        assert [t for t in positions if t not in by_text]  # (the tick values are drawn too, but are not labels)
        assert r._graph_labels.label_at((-500.0, -500.0)) is None
        x, y = positions[tag_v(100)]
        below = r._graph_labels.label_at((x + 5, y + 40))  # well below its text
        assert below is None or below.text != tag_v(100)
        # labels that are not drawn can't be found: hidden ones, and none after the scene is forgotten
        power = doc.electrical_limits["power"].label_settings
        doc.electrical_limits["power"] = DefinedLimit(5.0, visibility=LabeledElementVisibility.LABEL_HIDDEN, label_settings=power)
        texts_drawn(r, backgrounds, doc)
        assert r._graph_labels.drawn_label(power) is None
        r.clear()
        assert r._graph_labels._drawn == [] and r._graph_labels.label_at(positions[tag_v(100)]) is None
        doc.electrical_limits["power"] = DefinedLimit(5.0, visibility=LabeledElementVisibility.SHOWN, label_settings=power)
        voltage = LabelSettings(offset=ImageVector(7.0, 3.0))  # moved
        doc.electrical_limits["voltage"] = DefinedLimit(100.0, label_settings=voltage)
        positions = texts_drawn(r, backgrounds, doc)
        drawn_one = r._graph_labels.drawn_label(voltage)  # the unmoved place, to compute an offset from
        item, default = drawn_one.item, drawn_one.default
        assert item.text == tag_v(100) and item.pos == positions[tag_v(100)]
        assert (round(default[0] + 7.0, 2), round(default[1] + 3.0, 2)) == item.pos
        assert r._graph_labels.drawn_label(doc.electrical_limits["current"].label_settings) is not None
        assert r._graph_labels.drawn_label(power) is not None
        assert r._graph_labels.drawn_label(doc.axes.x_title_settings).item.text == STR.AXIS_X_UNITS
        doc.electrical_limits.pop("voltage")
        texts_drawn(r, backgrounds, doc)
        assert r._graph_labels.drawn_label(voltage) is None  # not drawn
        print("label hit test: ok")


def test_load_line_label_is_lifted():
    with drawing() as (r, _scene, backgrounds):
        # the load line label starts lifted off the line, clear of any grid tangent and label marked later; it never moves
        # by itself afterwards (a drag adds an offset)
        tag = "Ra = 2 k\u03a9"
        line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
        doc = Document(axes=level, load_line=line)
        home = texts_drawn(r, backgrounds, doc)[tag]
        line.tangents.marked = [GridTangent(grid_V=-1.0, plate_V=200.0, slope_mA_per_V=0.5)]
        for shown in (True, False):
            line.tangents.labels_visible = shown
            assert texts_drawn(r, backgrounds, doc)[tag] == home, "tangents and their labels do not move it"
        line.tangents.marked = []
        # lifted straight off the line to its upper side, by half a tangent and a label height as when the image fits
        ux, uy = 100.0, 350.0  # (the direction of the line from its left end, in the drawing)
        r._label_lift = lambda d: ImageVector(0.0, 0.0)
        plain = texts_drawn(r, backgrounds, doc)[tag]  # (the place by the line without the lift)
        del r._label_lift
        for fit in (1.0, 0.5):
            spot = texts_drawn(r, backgrounds, doc, fit=fit)[tag]
            away = LENGTH / 2 + ov.GRID_LABEL_PIXELS / fit
            dx, dy = spot[0] - plain[0], spot[1] - plain[1]
            assert dx > 0 and dy < 0, (fit, dx, dy)  # (up and to the right)
            assert abs(math.hypot(dx, dy) - away) < 0.01, (fit, dx, dy, away)
            assert abs(dx * ux + dy * uy) < 0.01 * math.hypot(ux, uy) * math.hypot(dx, dy), (dx, dy)  # perpendicular
        # a smaller fit zoom (a bigger window ratio the other way) lifts it further: the label height is on the screen
        assert texts_drawn(r, backgrounds, doc, fit=0.5)[tag][1] < texts_drawn(r, backgrounds, doc, fit=1.0)[tag][1]
        # a drag is an offset from that place and nothing else moves it
        line.label_settings = LabelSettings(offset=ImageVector(7.0, 3.0))
        dragged = texts_drawn(r, backgrounds, doc)[tag]
        assert round(dragged[0] - home[0], 6) == 7.0 and round(dragged[1] - home[1], 6) == 3.0
        line.tangents.marked = [GridTangent(grid_V=-1.0, plate_V=200.0, slope_mA_per_V=0.5)]
        assert texts_drawn(r, backgrounds, doc)[tag] == dragged
        line.visibility, line.label_settings = LabeledElementVisibility.SHOWN, LabelSettings()
        line.tangents.marked = []
        print("load line label lifted: ok")


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Labels: the user's own
####################################################################################################
def test_users_own_labels():
    with drawing() as (r, _scene, backgrounds):
        doc = Document(axes=level, free_labels=[FreeLabel(text="Class A", x_px=150.0, y_px=60.0),
                                                 FreeLabel(text="B", x_px=200.0, y_px=90.0,
                                                         settings=LabelSettings(offset=ImageVector(7.0, 3.0)))])
        positions = texts_drawn(r, backgrounds, doc)
        assert positions["Class A"] == (150.0, 60.0) and positions["B"] == (207.0, 93.0), positions
        first, second = (label.settings for label in doc.free_labels)
        assert r._graph_labels.label_at((155.0, 64.0)).free is doc.free_labels[0]
        assert r._graph_labels.label_at((155.0, 64.0)).settings is first and r._graph_labels.label_at((210.0, 96.0)).settings is second
        drawn_one = r._graph_labels.drawn_label(second)
        assert drawn_one.default == (200.0, 90.0) and drawn_one.item.pos == (207.0, 93.0)
        print("free labels: ok")


####################################################################################################
##  GRID TANGENTS  >  Drawing, hit testing, right-click
####################################################################################################
def test_grid_tangents_and_labels():
    with drawing() as (r, scene, _backgrounds):
        flat = LoadLine.constant_current(current_mA=5.0)
        doc = Document(axes=level, load_line=flat)
        assert ticks_and_labels(r, doc) == ([], [])  # no grid tangents, nothing
        flat.tangents.marked = [
            GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.0),
            GridTangent(grid_V=-3.5, plate_V=200.0, slope_mA_per_V=0.0)]
        flat.tangents.labels_visible = False
        grid_ticks, texts = ticks_and_labels(r, doc)
        assert len(grid_ticks) == 2 and texts == []  # tangents always, labels only when asked for
        grid_ticks, texts = ticks_and_labels(r, doc, grid_labels_forced=True)
        assert len(grid_ticks) == 2 and [t.text for t in texts] == ["-1", "-3.5"]
        flat.tangents.labels_visible = True
        assert [t.text for t in ticks_and_labels(r, doc)[1]] == ["-1", "-3.5"]  # shown by the line's flag
        # a level tangent (slope 0): drawn level, the label level, starting past its right-hand (upper) end
        tick = ticks_and_labels(r, doc)[0][0]
        half = LENGTH / 2
        assert tuple(round(v, 6) for v in tick.a) == (-half, 0.0, half, 0.0), tick.a
        assert texts[0].transform.calls[1] == ("rotate", 0.0) and texts[0].transform.calls[0][1] == ov.GRID_LABEL_GAP
        assert texts[0].transform.calls[0][2] == 0.0
        assert texts[0].transform.calls[2] == ("translate", 0.0, -5.0)  # (the text starts at its left edge, centered)
        x0, y0 = level.to_image(DataPoint(x=100.0, y=5.0))
        assert texts[0].pos == (round(x0 + half, 2), round(y0, 2))  # (at the tangent's end, in image pixels)
        # a tangent with a slope is drawn along it
        (ux, uy) = tangent_direction(level, 0.5)
        flat.tangents.marked = [GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.5)]
        tick = ticks_and_labels(r, doc)[0][0]
        assert tuple(round(v, 6) for v in tick.a) == tuple(round(v, 6) for v in (-half * ux, -half * uy, half * ux, half * uy))
        assert uy < 0 and ux > 0  # (a rising tangent: its upper end is to the right)
        flat.tangents.labels_visible = False

        # the operating dot is drawn while grid voltage tangents are marked (a gauge, labels forced)
        flat.operating_point_plate_V = 150.0
        assert len(dots(r, doc)) == 1
        scene.log.clear()
        r.redraw(doc=doc, image=r._image, axes_forced=False, grid_labels_forced=True,
                 gauge=Gauge(center_plate_V=120.0, theta=-20.0, length=100.0))
        assert len([e for e in scene.log if e[:2] == ("item", "QGraphicsEllipseItem")]) == 1

        # the tangent gauge: two arms (a gap between them) through the center, drawn even with no grid tangents
        flat.tangents.marked = []
        gauge = Gauge(center_plate_V=150.0, theta=-30.0, length=200.0)
        arms, _ = ticks_and_labels(r, doc, gauge=gauge)
        assert len(arms) == 2, arms
        ends = sorted(tuple(round(v, 3) for v in arm.a) for arm in arms)
        c, s = math.cos(math.radians(-30.0)), math.sin(math.radians(-30.0))
        inner, outer = ov.GAUGE_GAP / 2, 100.0
        want = sorted(
            tuple(round(v, 3) for v in (k * inner * c, k * inner * s, k * outer * c, k * outer * s)) for k in (-1.0, 1.0))
        assert ends == want, (ends, want)
        assert all(arm.pos == tuple(round(v, 2) for v in level.to_image(DataPoint(x=150.0, y=5.0))) for arm in arms)
        assert [arm.pen[0] for arm in arms] == ["pen", "pen"], "an adjusted gauge is solid"
        guess, _ = ticks_and_labels(r, doc, gauge=Gauge(center_plate_V=150.0, theta=-30.0, length=200.0, adjusted=False))
        assert [arm.pen for arm in guess] == [("dashed pen", ov.GAUGE_WIDTH, ov.EVEN_DASH)] * 2, [arm.pen for arm in guess]
        assert ticks_and_labels(r, doc)[0] == []  # not given: not drawn
        print("grid tangents: ok")
        # the interpolated tangent through the operating point: dashed, between two grid voltage tangents only
        flat.tangents.marked = [
            GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.5),
            GridTangent(grid_V=-3.0, plate_V=200.0, slope_mA_per_V=0.1)]
        flat.operating_point_plate_V = 150.0
        flat.tangents.labels_visible = False
        grid_ticks, texts = ticks_and_labels(r, doc)
        slope = 0.3  # (halfway between the two tangents' slopes)
        ux, uy = tangent_direction(level, slope)
        middle = [t for t in grid_ticks if t.pos == tuple(round(v, 2) for v in level.to_image(DataPoint(x=150.0, y=5.0)))]
        assert len(grid_ticks) == 3 and len(middle) == 1 and texts == [], (len(grid_ticks), len(middle))
        assert middle[0].pen == ("dashed pen", ov.LOAD_LINE_WIDTH, ov.EVEN_DASH), middle[0].pen  # (equal dashes and gaps)
        assert ov.EVEN_DASH[0] == ov.EVEN_DASH[1] and [t.pen[0] for t in grid_ticks if t is not middle[0]] == ["pen", "pen"]
        want = (-half * ux, -half * uy, half * ux, half * uy)
        assert tuple(round(v, 6) for v in middle[0].a) == tuple(round(v, 6) for v in want)
        flat.tangents.labels_visible = True
        texts = ticks_and_labels(r, doc)[1]
        assert [t.text for t in texts] == ["-1", "-3", "-2"], [t.text for t in texts]  # (the middle one's Ec = -2)
        doc.graph_type = GraphType.PENTODE  # a pentode's graph has no interpolated tangent (no rp): only the two tangents
        grid_ticks, texts = ticks_and_labels(r, doc)
        assert len(grid_ticks) == 2 and [t.text for t in texts] == ["-1", "-3"], ([t.text for t in texts])
        doc.graph_type = GraphType.TRIODE
        flat.operating_point_plate_V = 250.0  # beyond the outer tangent: none (no extrapolation)
        assert len(ticks_and_labels(r, doc)[0]) == 2
        flat.operating_point_plate_V = None
        assert len(ticks_and_labels(r, doc)[0]) == 2
        scene.log.clear()
        r.redraw(doc=doc, image=r._image, axes_forced=False, operating_preview=150.0)  # (while choosing the point)
        assert len([i for i in r._items if getattr(i, "z", None) == ov.Z_GRID_TICK]) == 3
        flat.tangents.marked[1] = GridTangent(grid_V=-3.0, plate_V=200.0, slope_mA_per_V=-0.1)
        flat.tangents.marked[0] = GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=-0.1)
        assert len(ticks_and_labels(r, doc, operating_preview=150.0)[0]) == 2  # (a curve that doesn't rise: not drawn)
        flat.tangents.marked = []
        # a pale layer under every tangent (wider, same place and direction; dashed like its tangent) and a pale outline
        # behind every label (same text, same place)
        flat.tangents.marked = [
            GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.5),
            GridTangent(grid_V=-3.0, plate_V=200.0, slope_mA_per_V=0.1)]
        flat.operating_point_plate_V = 150.0
        flat.tangents.labels_visible = False
        grid_ticks, texts = ticks_and_labels(r, doc)
        layers, outlines = halos(r)
        assert len(layers) == len(grid_ticks) == 3 and outlines == [] and texts == []  # (no labels, no outlines)
        for tick in grid_ticks:
            layer = [h for h in layers if h.pos == tick.pos and h.a == tick.a]
            assert len(layer) == 1 and layer[0].pen[1] == tick.pen[1] + ov.GRID_HALO_EXTRA, (layer, tick.pen)
            assert layer[0].pen[0] == tick.pen[0]  # (dashed if the tangent is)
        flat.tangents.labels_visible = True
        grid_ticks, texts = ticks_and_labels(r, doc)
        layers, outlines = halos(r)
        assert [t.text for t in outlines] == [t.text for t in texts] == ["-1", "-3", "-2"]
        assert [o.pos for o in outlines] == [t.pos for t in texts]
        assert [o.transform.calls for o in outlines] == [t.transform.calls for t in texts]
        flat.tangents.marked = []
        flat.operating_point_plate_V = None
        print("interpolated tangent: ok")


test_drawing_axes_and_ticks()
test_ticks_on_a_level_scan()
test_axis_parts_drawn_separately()
test_power_curve_label()
test_load_line_glow()
test_load_line_parts_shown()
test_operating_point_dot()
test_what_redraw_draws()
test_label_offsets_and_backgrounds()
test_load_line_label()
test_ac_load_line_label()
test_axis_title_labels()
test_operating_values_not_drawn()
test_label_under_a_position()
test_load_line_label_is_lifted()
test_users_own_labels()
test_grid_tangents_and_labels()
print("ALL OK")
