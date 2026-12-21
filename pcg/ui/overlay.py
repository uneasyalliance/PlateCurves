#
#  overlay.py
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

"""Drawing the overlays on the image: axes with ticks and titles, the DC load line and the max power
curve, max voltage line and max current line. Everything is rebuilt from the document by
OverlayRenderer.redraw()."""
import math
from collections.abc import Callable
from typing import Any, NamedTuple

from PySide6.QtCore import (
        QLineF,
        QPointF,
        QRectF,
        Qt)
from PySide6.QtGui import (
        QBrush,
        QColor,
        QFont,
        QImage,
        QPainterPath,
        QPen,
        QPolygonF,
        QTransform)
from PySide6.QtWidgets import (
        QGraphicsEllipseItem,
        QGraphicsItem,
        QGraphicsLineItem,
        QGraphicsPathItem,
        QGraphicsPolygonItem,
        QGraphicsRectItem,
        QGraphicsScene,
        QGraphicsSimpleTextItem)

from .. import strings as STR
from ..core.aliases import DataPoint, ImagePoint, Line, Point
from ..core.axis_calibration import AxisCalibration
from ..core.display import ElementDisplay, Placement
from ..core.document import Document
from ..core.graph_type import GraphType
from ..core.electrical_limits import CURRENT, ELECTRICAL_LIMITS, POWER, VOLTAGE
from ..core.geometry import tick_values
from ..calc.gauge_geometry import Gauge
from ..calc.grid_geometry import label_style, tangent_direction, tangent_length
from ..core.labels import (
        AC_LOAD_LABEL,
        LOAD_LINE_LABEL,
        X_TITLE_LABEL,
        Y_TITLE_LABEL,
        LabelRef,
        free_label,
        limit_label)
from ..core.load_line_model import LoadLine
from ..core.tangent_line import LineKind, TangentLine, tangent_lines
from ..core.operating_params import possible_plate_V_span
from .qt_points import qpointf
from .style import (
        AXIS_COLOR,
        AXIS_WIDTH,
        OPERATING_BAND_COLOR,
        OPERATING_BAND_HALO_COLOR,
        OPERATING_BAND_HALO_EXTRA,
        OPERATING_BAND_WIDTH,
        OPERATING_DOT_COLOR,
        OPERATING_DOT_DIAMETER,
        OPERATING_DOT_RING_COLOR,
        OPERATING_DOT_RING_WIDTH,
        GRID_LABEL_GAP,
        GRID_LABEL_PIXELS,
        GAUGE_GAP,
        GAUGE_HALO_COLOR,
        GAUGE_HALO_WIDTH,
        GAUGE_WIDTH,
        LABEL_BACKGROUND_COLORS,
        LABEL_BACKGROUND_PAD,
        LABEL_BORDER_COLOR,
        LABEL_BORDER_FRACTION,
        LABEL_BORDER_LEAST,
        AC_LOAD_COLOR,
        AC_LOAD_WIDTH,
        LIMIT_COLOR,
        GRID_HALO_COLOR,
        GRID_HALO_EXTRA,
        GRID_LABEL_HALO_WIDTH,
        EVEN_DASH,
        LIMIT_HALO_COLOR,
        LIMIT_HALO_EXTRA,
        LABEL_SIZE_FRACTION,
        LABEL_SIZE_LEAST,
        LABEL_SIZE_SCALE,
        LIMIT_WIDTH,
        DC_LOAD_COLOR,
        AC_LOAD_GLOW_COLOR,
        DC_LOAD_GLOW_COLOR,
        LOAD_LINE_GLOW_WIDTHS,
        LOAD_LINE_WIDTH,
        GAUGE_COLOR,
        Z_OPERATING_POINT,
        Z_GRID_HALO,
        Z_GRID_LABEL_HALO,
        Z_GRID_TICK,
        Z_LIMIT,
        Z_LINE,
        Z_LOAD_LINE_GLOW,
        TEXT_LABEL_COLOR,
        Z_TEXT,
        cosmetic_pen,
        dashed_cosmetic_pen,
        flat_cosmetic_pen)
from ..calc.tube_calc import small_signal


class DrawnLabel(NamedTuple):
    """A label among the overlay items."""
    ref: LabelRef
    item: QGraphicsSimpleTextItem
    default: ImagePoint  # where it would be unmoved


class LabelPlace(NamedTuple):
    """A drawn label's text item and where it would be unmoved."""
    item: QGraphicsSimpleTextItem
    default: ImagePoint


class TickGeometry(NamedTuple):
    """Where a tick and its number label go."""
    line: Line
    label_at: ImagePoint


def label_font(pixel_size: float) -> QFont:
    """The one font of every label: the system default, not bold, `pixel_size` pixels high."""
    font = QFont()
    font.setPixelSize(int(pixel_size))
    return font


def _layer_pen(color: QColor, width: float, dashed: bool) -> QPen:
    """The pen of one layer of a line: a cosmetic pen, with equal dashes and gaps when `dashed`."""
    if dashed:
        return dashed_cosmetic_pen(color=color, width=width, dash=EVEN_DASH)

    return cosmetic_pen(color=color, width=width)


def resistor_tag(line: LoadLine) -> str:
    """The text beside a resistor load line: Ra, and on a second line Rk if the line has a cathode resistor."""
    if line.has_cathode_resistor():
        return STR.LOAD_LINE_TAG_RK.format(ra=STR.kilohms(line.ra_kohm), rk=STR.kilohms(line.rk_kohm))

    return STR.LOAD_LINE_TAG_RESISTOR.format(ra=STR.kilohms(line.ra_kohm))


class OverlayRenderer:
    def __init__(self, scene: QGraphicsScene) -> None:
        self.scene = scene
        self.doc = Document()  # the document and image being drawn (set by redraw)
        self.image: QImage | None = None
        self._items: list[QGraphicsItem] = []  # the overlay items now in the scene
        # The labels among them, drawn last on top: which label, its text item, and where it would be unmoved
        self._labels: list[DrawnLabel] = []
        self._load_line_highlighted = False
        self._ac_line_highlighted = False
        self._fit_scale = 1.0  # the zoom at which the whole image fits the view (set by redraw)
        self._limit_drawers: dict[str, Callable[[float, ElementDisplay, LabelRef | None], None]] = {
                POWER.key: self._draw_power_curve,
                VOLTAGE.key: self._draw_voltage_line,
                CURRENT.key: self._draw_current_line}

    def _axes(self) -> AxisCalibration:
        """The axes of the document being drawn (the drawing methods run only when there are some)."""
        axes = self.doc.axes
        assert axes is not None
        return axes

    def _image_size(self) -> tuple[int, int]:
        image = self.image
        assert image is not None
        return image.width(), image.height()

    def _font_px(self) -> int:
        """The text height of every label (image pixels): LABEL_SIZE_FRACTION of the image's smaller side times
        LABEL_SIZE_SCALE (the size setting for all labels), but at least LABEL_SIZE_LEAST."""
        if self.image is None:
            return 12

        side = min(self.image.width(), self.image.height())
        return max(LABEL_SIZE_LEAST, int(side * LABEL_SIZE_FRACTION * LABEL_SIZE_SCALE))

    def _overlay_text(self, text: str, color: QColor = AXIS_COLOR) -> QGraphicsSimpleTextItem:
        t = QGraphicsSimpleTextItem(text)
        t.setFont(label_font(self._font_px()))
        t.setBrush(QBrush(color))
        t.setZValue(Z_TEXT)
        self.scene.addItem(t)
        self._items.append(t)
        return t

    def _overlay_line(
            self,
            x1: float,  # scene coordinates (image pixels)
            y1: float,
            x2: float,
            y2: float,
            pen: QPen) -> QGraphicsLineItem:
        item = self.scene.addLine(x1, y1, x2, y2, pen)
        item.setZValue(Z_LINE)
        self._items.append(item)
        return item

    def forget(self) -> None:
        """The scene was cleared (a new image): its items are gone, so forget them."""
        self._items.clear()
        self._labels.clear()

    def redraw(
            self,
            doc: Document,
            image: QImage | None,
            axes_forced: bool,
            load_line_highlighted: bool = False,
            ac_line_highlighted: bool = False,
            operating_preview: float | None = None,
            grid_labels_forced: bool = False,
            gauge: Gauge | None = None,
            fit_scale: float = 1.0,
            load_line_forced: bool = False,
            hidden_line: LineKind | None = None) -> None:
        """Rebuild every overlay from the document. The axes are drawn when they are visible, or
        when `axes_forced` (the pointer is near an axis point). The load line is brighter when
        `load_line_highlighted` (the pointer is on it), and so is the AC load line when `ac_line_highlighted`. The
        operating point dot is drawn at `operating_preview`
        (where the point would go if the pointer clicked now) instead of at the load line's operating point. The grid
        voltage tangent labels are drawn when the load
        line says so, or when `grid_labels_forced`. While a grid tangent is being picked, the tangent `gauge` is
        drawn: a long line through the place where the crossing would go, in the marker color. `fit_scale` is the
        zoom at which the whole image fits the window (screen pixels per image pixel). Everything of the load line is
        drawn when `load_line_forced` (a tool is working on it), whatever the visibility settings say. The DC or the
        AC load line (`hidden_line`) is left out with its tangents and labels while the tangents of the other one are
        marked (the operating point stays)."""
        self.doc, self.image = doc, image
        self._fit_scale = fit_scale if fit_scale > 0 else 1.0
        self._load_line_highlighted = load_line_highlighted
        self._ac_line_highlighted = ac_line_highlighted
        for it in self._items:
            if it.scene() is not None:
                self.scene.removeItem(it)
        self._items.clear()
        self._labels.clear()

        if image is None or doc.axes is None:
            return

        for limit in ELECTRICAL_LIMITS:
            defined = limit.defined(doc)
            if defined is not None and defined.display.visibility.element_shown():
                self._limit_drawers[limit.key](defined.value, defined.display, limit_label(limit.key))

        line = doc.load_line
        if line is not None:
            labels = grid_labels_forced or line.grid_labels_visible
            dc_shown = hidden_line is not LineKind.DC
            if dc_shown:
                self._draw_dc_load_line(line=load_line_forced or line.line_visible,
                                     band=load_line_forced or line.operating_point_visible)

            for tangent_line in tangent_lines(line):
                if tangent_line.kind is hidden_line:
                    continue

                line_gauge = None
                if gauge is not None and gauge.line is tangent_line.kind:
                    line_gauge = gauge

                self._draw_grid_tangents(
                        line=tangent_line,
                        labels=grid_labels_forced or tangent_line.labels_visible(),
                        tangents=load_line_forced or tangent_line.tangents_visible(),
                        gauge=line_gauge)

            plate_V = operating_preview if operating_preview is not None else line.operating_V()
            if plate_V is not None:
                if dc_shown and (load_line_forced or line.interpolated_tangent_visible):
                    self._draw_interpolated_tangent(plate_V=plate_V, labels=labels)
                if load_line_forced or line.operating_point_visible:
                    self._draw_operating_point(plate_V=plate_V, marking=gauge is not None)
                if (line.ac_load is not None and hidden_line is not LineKind.AC
                        and (load_line_forced or line.ac_load.display.visibility.element_shown())):
                    self._draw_ac_load_line(plate_V)

        for index, text_label in enumerate(doc.free_labels):
            self._overlay_label(
                    text=text_label.text,
                    color=TEXT_LABEL_COLOR,
                    position=lambda br: ImagePoint(x=text_label.x_px, y=text_label.y_px),  # (a free label starts at a fixed place, whatever its size)
                    placement=text_label.placement,
                    ref=free_label(index))

        axes = doc.axes
        if axes_forced:
            self._draw_axes(lines=True, numbers=True, titles=True)
        elif axes.lines_visible or axes.numbers_visible or axes.titles_visible:
            self._draw_axes(lines=axes.lines_visible, numbers=axes.numbers_visible, titles=axes.titles_visible)

    def _draw_axes(self, lines: bool, numbers: bool, titles: bool) -> None:
        """The axis lines with their tick marks (`lines`), the tick numbers (`numbers`) and the two axis titles
        (`titles`). What is left out still counts in the layout, so that the rest does not move."""

        def x_geometry(v: float, br: QRectF) -> TickGeometry:
            """Tick line and label position for data value `v`; `br` is the label's bounding rectangle."""
            x, y = a.to_image(DataPoint(x=v, y=a.y0_mA))
            lx, ly = x + (tick + pad) * xo, y + (tick + pad) * yo
            line = Line(
                    x1=x,
                    y1=y,
                    x2=x + tick * xo,
                    y2=y + tick * yo)
            return TickGeometry(
                    line=line,
                    label_at=ImagePoint(x=lx - br.width() / 2, y=ly if yo >= 0 else ly - br.height()))

        def y_geometry(v: float, br: QRectF) -> TickGeometry:
            """Tick line and label position for data value `v`; `br` is the label's bounding rectangle."""
            x, y = a.to_image(DataPoint(x=a.x0_V, y=v))
            lx, ly = x - (tick + pad) * ux, y - (tick + pad) * uy
            line = Line(
                    x1=x,
                    y1=y,
                    x2=x - tick * ux,
                    y2=y - tick * uy)
            return TickGeometry(line=line, label_at=ImagePoint(x=lx - br.width(), y=ly - br.height() / 2))

        a = self._axes()
        pen = cosmetic_pen(color=AXIS_COLOR, width=AXIS_WIDTH)
        (ux, uy), (vx, vy) = a.directions()
        ex, ey = a.x_end()
        fx, fy = a.y_end()
        if lines:
            self._overlay_line(
                    x1=a.origin_x_px,
                    y1=a.origin_y_px,
                    x2=ex,
                    y2=ey,
                    pen=pen)
            self._overlay_line(
                    x1=a.origin_x_px,
                    y1=a.origin_y_px,
                    x2=fx,
                    y2=fy,
                    pen=pen)

        fpx = self._font_px()
        tick = fpx * 0.45
        pad = fpx * 0.3

        # X ticks stick out on the side of the X axis away from the plot (below it for a level
        # scan), labels centered beyond them; Y ticks stick out to the left, labels right-aligned
        # against them. Labels stay upright however the scan is tilted.
        side = -1.0 if a.y_len_px > 0 else 1.0
        xo, yo = side * vx, side * vy  # unit vector pointing away from the plot, from the X axis

        x_label_h = self._draw_ticks(
                values=tick_values(a=a.x0_V, b=a.x1_V),
                geometry=x_geometry,
                extent=lambda br: br.height(),
                pen=pen,
                lines=lines,
                numbers=numbers)
        y_label_w = self._draw_ticks(
                values=tick_values(a=a.y0_mA, b=a.y1_mA),
                geometry=y_geometry,
                extent=lambda br: br.width(),
                pen=pen,
                lines=lines,
                numbers=numbers)

        if not titles:
            return

        # Axis titles: X centered beyond the X tick labels, Y beyond the Y tick labels, each turned
        # to run along its axis.
        self._draw_axis_title(
                text=STR.AXIS_X_UNITS,
                end=(ex, ey),
                out=(xo, yo),
                clearance=tick + pad + x_label_h + pad,
                angle=-a.angle_deg,
                placement=a.x_title,
                ref=X_TITLE_LABEL)
        self._draw_axis_title(
                text=STR.AXIS_Y_UNITS,
                end=(fx, fy),
                out=(-ux, -uy),
                clearance=tick + pad + y_label_w + pad,
                angle=-(90 + a.angle_deg),
                placement=a.y_title,
                ref=Y_TITLE_LABEL)

    def _draw_axis_title(
            self,
            text: str,
            end: Point,  # the far end of the axis, in image pixels
            out: Point,  # the unit vector pointing away from the plot, from the axis
            clearance: float,  # image pixels from the axis to the near edge of the title (ticks and their labels)
            angle: float,  # degrees counterclockwise, to run along the axis
            placement: Placement,
            ref: LabelRef) -> None:
        """An axis title: centered along the axis, `clearance` beyond it, turned to run along it."""
        a = self._axes()
        t = self._overlay_text(text=text, color=TEXT_LABEL_COLOR)
        br = t.boundingRect()
        gap = clearance + br.height() / 2
        cx, cy = (a.origin_x_px + end[0]) / 2 + gap * out[0], (a.origin_y_px + end[1]) / 2 + gap * out[1]
        t.setTransformOriginPoint(br.center())  # turn about the middle of the text
        t.setRotation(angle)
        default = ImagePoint(x=cx - br.center().x(), y=cy - br.center().y())
        t.setPos(default.x + placement.dx_px, default.y + placement.dy_px)
        self._add_background(item=t, placement=placement)
        self._labels.append(DrawnLabel(ref=ref, item=t, default=default))

    def _add_clipped(
            self,
            clip: QPolygonF,
            z: float,  # stacking order
            make_child: Callable[[QGraphicsItem], Any],
            pen: QPen) -> QGraphicsPolygonItem:
        """Add an overlay item (made by make_child(parent)) that is clipped to the polygon
        `clip`: an invisible polygon with "clips children" set, holding the item as its child."""
        clip_item = QGraphicsPolygonItem(clip)
        clip_item.setPen(QPen(Qt.PenStyle.NoPen))
        clip_item.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        clip_item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemClipsChildrenToShape, True)
        clip_item.setZValue(z)
        child = make_child(clip_item)
        child.setPen(pen)
        self.scene.addItem(clip_item)
        self._items.append(clip_item)
        return clip_item

    def _add_limit_stroke(self, make_child: Callable[[QGraphicsItem], Any]) -> None:
        """The stroke of an electrical limit line or curve (made by make_child(parent), clipped to the plot): dashes in
        LIMIT_COLOR over a pale halo of the same dashes, LIMIT_HALO_EXTRA wider, so that they show on black curves."""
        halo_width = LIMIT_WIDTH + LIMIT_HALO_EXTRA
        halo_dash = (EVEN_DASH[0] * LIMIT_WIDTH / halo_width, EVEN_DASH[1] * LIMIT_WIDTH / halo_width)  # (the same
        # lengths in pixels: the dash lengths are in line widths)
        self._add_clipped(
            clip=self._plot_clip_polygon(),
            z=Z_LIMIT - 0.01,
            make_child=make_child,
            pen=dashed_cosmetic_pen(color=LIMIT_HALO_COLOR, width=halo_width, dash=halo_dash))
        self._add_clipped(
            clip=self._plot_clip_polygon(),
            z=Z_LIMIT,
            make_child=make_child,
            pen=dashed_cosmetic_pen(color=LIMIT_COLOR, width=LIMIT_WIDTH, dash=EVEN_DASH))

    def _add_background(self, item: QGraphicsSimpleTextItem, placement: Placement) -> None:
        """Put the background (none for a transparent one) and the border, if the label has one, behind a label's
        text: a rectangle a little larger than the text, a child of the text so that it moves and turns with it. The
        border is as wide as the text is tall times LABEL_BORDER_FRACTION (image pixels, so it zooms like the text)."""
        color = LABEL_BACKGROUND_COLORS.get(placement.background)
        if color is None and not placement.border:
            return

        font_px = self._font_px()
        pad = font_px * LABEL_BACKGROUND_PAD
        rect = QGraphicsRectItem(item.boundingRect().adjusted(-pad, -pad, pad, pad), item)
        if placement.border:
            rect.setPen(QPen(LABEL_BORDER_COLOR, max(LABEL_BORDER_LEAST, font_px * LABEL_BORDER_FRACTION)))
        else:
            rect.setPen(QPen(Qt.PenStyle.NoPen))
        rect.setBrush(QBrush(color) if color is not None else QBrush(Qt.BrushStyle.NoBrush))
        rect.setFlag(QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent, True)

    def _overlay_label(
            self,
            text: str,
            color: QColor,
            position: Callable[[QRectF], ImagePoint],
            placement: Placement = Placement(),
            ref: LabelRef | None = None) -> QGraphicsSimpleTextItem:
        """Add a text label with the background of `placement`, at position(label_rect) -> (x, y) moved by the
        placement's offset. Labels are not clipped to the axes rectangle; they are only kept on the image. `ref`
        says which label it is (for finding it again with label_at)."""
        t = self._overlay_text(text=text, color=color)
        br = t.boundingRect()
        default = position(br)
        w, h = self._image_size()
        x, y = default.x + placement.dx_px, default.y + placement.dy_px
        t.setPos(max(0.0, min(x, w - br.width())), max(0.0, min(y, h - br.height())))
        self._add_background(item=t, placement=placement)
        if ref is not None:
            self._labels.append(DrawnLabel(ref=ref, item=t, default=default))
        return t

    def _draw_ticks(
            self,
            values: list[float],
            geometry: Callable[[float, QRectF], TickGeometry],
            extent: Callable[[QRectF], float],
            pen: QPen,
            lines: bool = True,
            numbers: bool = True) -> float:
        """Draw a tick (with `lines`) and its number label (with `numbers`) for each value. geometry(v, label_rect)
        gives the tick line (x1, y1, x2, y2) and the label position (x, y). Returns the largest extent(label_rect)
        among the labels, also those not drawn (the layout of the titles does not depend on what is shown)."""
        biggest = 0.0
        for v in values:
            t = self._overlay_text(text=f"{v:.10g}")
            br = t.boundingRect()
            tick = geometry(v, br)
            if lines:
                self._overlay_line(*tick.line, pen)
            t.setPos(*tick.label_at)
            t.setVisible(numbers)
            biggest = max(biggest, extent(br))
        return biggest

    def _plot_clip_polygon(self) -> QPolygonF:
        """The plot rectangle (a tilted scan makes it a tilted rectangle), found from the axes.
        Load lines and max power curves are clipped to it."""
        return QPolygonF([qpointf(corner) for corner in self._axes().corners()])

    def _draw_glow(self, p1: QPointF, p2: QPointF, color: QColor) -> None:
        """The pointer is on a load line (from `p1` to `p2`, scene points): a soft glow of `color` around it, clipped
        to the plot rectangle, widest layer first."""
        for width in LOAD_LINE_GLOW_WIDTHS:
            self._add_clipped(
                    clip=self._plot_clip_polygon(),
                    z=Z_LOAD_LINE_GLOW,
                    make_child=lambda parent: QGraphicsLineItem(QLineF(p1, p2), parent),
                    pen=cosmetic_pen(color=color, width=width))

    def _draw_dc_load_line(self, line: bool = True, band: bool = True) -> None:
        """Draw the DC load line (with `line`), clipped to the plot rectangle, and its label (by the line, lifted clear
        of where grid tangents will go: `_label_lift`; no line, no label), and (with `band`) the band where the
        operating point will be."""
        a = self._axes()
        ll = self.doc.load_line
        assert ll is not None
        (v1, i1), (v2, i2) = ll.data_ends(a)
        p1 = qpointf(a.to_image(DataPoint(x=v1, y=i1)))
        p2 = qpointf(a.to_image(DataPoint(x=v2, y=i2)))
        if line and self._load_line_highlighted:
            self._draw_glow(p1=p1, p2=p2, color=DC_LOAD_GLOW_COLOR)
        span = possible_plate_V_span(ll)
        if band and span is not None:  # the operating point will be on this part: a wide pale stroke
            band_start = qpointf(a.to_image(DataPoint(x=span.low, y=ll.current_at(span.low))))
            band_end = qpointf(a.to_image(DataPoint(x=span.high, y=ll.current_at(span.high))))
            for color, width in ((OPERATING_BAND_HALO_COLOR, OPERATING_BAND_WIDTH + OPERATING_BAND_HALO_EXTRA),
                                 (OPERATING_BAND_COLOR, OPERATING_BAND_WIDTH)):
                self._add_clipped(
                        clip=self._plot_clip_polygon(),
                        z=Z_LOAD_LINE_GLOW,
                        make_child=lambda parent: QGraphicsLineItem(QLineF(band_start, band_end), parent),
                        pen=flat_cosmetic_pen(color=color, width=width))
        if not line:
            return

        self._add_clipped(
                clip=self._plot_clip_polygon(),
                z=Z_LINE,
                make_child=lambda parent: QGraphicsLineItem(QLineF(p1, p2), parent),
                pen=cosmetic_pen(color=DC_LOAD_COLOR, width=LOAD_LINE_WIDTH))

        # Label (not clipped to the plot rectangle; only kept on the image). The visible part of
        # the line is found in data units, where the plot rectangle is upright.
        part = ll.visible_part(a)
        if part is None:
            return  # no part of the line is inside the plot rectangle

        if not ll.label.visible:
            return

        q1, q2 = sorted((a.to_image(part.start), a.to_image(part.end)))  # (left to right)
        pad = self._font_px() * 0.3
        length = math.hypot(q2[0] - q1[0], q2[1] - q1[1])
        d = ((q2[0] - q1[0]) / length, (q2[1] - q1[1]) / length) if length > 0 else (1.0, 0.0)

        lift = self._label_lift(d)
        if not ll.is_constant_current():
            # just above and to the right of the midpoint of the visible part of the line
            self._overlay_label(
                    text=resistor_tag(ll),
                    color=DC_LOAD_COLOR,
                    position=lambda br: ImagePoint(
                            x=(q1[0] + q2[0]) / 2 + pad + lift[0],
                            y=(q1[1] + q2[1]) / 2 - pad - br.height() + lift[1]),
                    placement=ll.label.placement,
                    ref=LOAD_LINE_LABEL)
        else:
            # above the right-hand end of the line
            self._overlay_label(
                    text=STR.LOAD_LINE_TAG_CURRENT.format(current=STR.milliamps(ll.current_mA)),
                    color=DC_LOAD_COLOR,
                    position=lambda br: ImagePoint(
                            x=q2[0] - br.width() - pad + lift[0],
                            y=q2[1] - pad - br.height() + lift[1]),
                    placement=ll.label.placement,
                    ref=LOAD_LINE_LABEL)

    def _draw_ac_load_line(self, plate_V: float) -> None:
        """The AC load line through the operating point (at `plate_V`), dashed over a pale halo and clipped to the plot
        rectangle, and its label (with the line's visibility) above its right-hand end."""
        a = self._axes()
        ll = self.doc.load_line
        assert ll is not None and ll.ac_load is not None
        part = ll.ac_visible_part(axes=a, plate_V=plate_V)
        if part is None:
            return

        p1 = qpointf(a.to_image(part.start))
        p2 = qpointf(a.to_image(part.end))
        if self._ac_line_highlighted:
            self._draw_glow(p1=p1, p2=p2, color=AC_LOAD_GLOW_COLOR)
        halo_width = AC_LOAD_WIDTH + LIMIT_HALO_EXTRA
        for color, width, z in (
                (LIMIT_HALO_COLOR, halo_width, Z_LINE - 0.01),
                (AC_LOAD_COLOR, AC_LOAD_WIDTH, Z_LINE)):
            self._add_clipped(
                    clip=self._plot_clip_polygon(),
                    z=z,
                    make_child=lambda parent: QGraphicsLineItem(QLineF(p1, p2), parent),
                    pen=cosmetic_pen(color=color, width=width))
        rac = ll.ac_rac_kohm()
        if rac is None or not ll.ac_load.display.visibility.label_shown():
            return

        q2 = max((p1.x(), p1.y()), (p2.x(), p2.y()))  # (the right-hand end)
        pad = self._font_px() * 0.3
        self._overlay_label(
                text=STR.AC_LOAD_TAG.format(rac=STR.kilohms(rac)),
                color=AC_LOAD_COLOR,
                position=lambda br: ImagePoint(x=q2[0] - br.width() - pad, y=q2[1] - pad - br.height()),
                placement=ll.ac_load.display.label,
                ref=AC_LOAD_LABEL)

    def _label_lift(self, d: Point) -> Point:
        """How far the load line label's default place is moved off the line (line direction `d`, rightward): straight
        to its upper side (the normal pointing up the screen), by half a tangent plus a grid label's height, so
        that it is clear of any tangent and its label wherever one is marked later. The label's height is a size on
        the screen, so it is taken as when the whole image fits the window (`fit_scale`)."""
        assert self.image is not None
        away = tangent_length(self.image.height()) / 2 + GRID_LABEL_PIXELS / self._fit_scale
        return (d[1] * away, -d[0] * away)

    def _draw_grid_tangents(self, line: TangentLine, labels: bool, gauge: Gauge | None, tangents: bool = True) -> None:
        """The grid voltage tangents of the DC or the AC load line: a short line at each, along its slope (the same
        length on the screen at any zoom), and with `labels` the grid voltage written beyond its upper end, small, in
        the line's color and the same size at any zoom, along the tangent (see grid_geometry). The tangent `gauge` of
        the crossing that is being picked is in the marker color. Without `tangents` none of the tangents is drawn,
        nor their labels."""
        if not line.tangents() and gauge is None:
            return

        assert self.image is not None
        a = self._axes()
        length = tangent_length(self.image.height())
        color = AC_LOAD_COLOR if line.kind is LineKind.AC else DC_LOAD_COLOR
        for point in line.tangents() if tangents else []:
            at = a.to_image(DataPoint(x=point.plate_V, y=line.current_at(point.plate_V)))
            ux, uy = tangent_direction(axes=a, slope_mA_per_V=point.slope_mA_per_V)
            self._draw_tangent(
                    at=at,
                    direction=(ux, uy),
                    length=length,
                    color=color,
                    text=f"{point.grid_V:g}" if labels else None)

        if gauge is not None:
            self._draw_gauge(gauge=gauge, line=line)

    def _draw_interpolated_tangent(self, plate_V: float, labels: bool) -> None:
        """The tangent of the plate curve through the operating point, as interpolated between the two grid voltage
        tangents the point is between (the slope that gives rp): dashed, in the tangents' color and of their length,
        and with `labels` its grid voltage Ec written beyond its upper end like theirs. Nothing is drawn if the
        operating point is not between two tangents or the curve does not rise, or the graph is a pentode's."""
        if self.doc.graph_type is GraphType.PENTODE:  # (its slope gives rp, which is not calculated for a pentode)
            return

        ll = self.doc.load_line
        assert ll is not None and self.image is not None
        values = small_signal(line=ll, plate_V=plate_V)
        if values is None or values.slope_mA_per_V <= 0:
            return

        a = self._axes()
        length = tangent_length(self.image.height())
        at = a.to_image(DataPoint(x=plate_V, y=ll.current_at(plate_V)))
        ux, uy = tangent_direction(axes=a, slope_mA_per_V=values.slope_mA_per_V)
        self._draw_tangent(
                at=at,
                direction=(ux, uy),
                length=length,
                color=DC_LOAD_COLOR,
                text=STR.significant(values.grid_bias_V) if labels else None,
                dashed=True)

    def _draw_gauge(self, gauge: Gauge, line: TangentLine) -> None:
        """The tangent gauge: a line `gauge.length` screen pixels long through the gauge's center, turned to
        `gauge.theta`, with a small gap in the middle so that the curve under the center shows. A gauge that was
        not adjusted yet is dashed (with even dashes), an adjusted one is solid."""
        a = self._axes()
        at = a.to_image(DataPoint(x=gauge.center_plate_V, y=line.current_at(gauge.center_plate_V)))
        ux, uy = math.cos(math.radians(gauge.theta)), math.sin(math.radians(gauge.theta))
        near, far = GAUGE_GAP / 2, gauge.length / 2
        for side in (-1.0, 1.0):
            for color, width, z, dashed in (
                    (GAUGE_HALO_COLOR, GAUGE_HALO_WIDTH, Z_GRID_TICK - 0.01, False),  # (a pale band under the line)
                    (GAUGE_COLOR, GAUGE_WIDTH, Z_GRID_TICK, not gauge.adjusted)):  # (a first guess: dashed)
                self._add_line_item(
                        x1=side * near * ux,
                        y1=side * near * uy,
                        x2=side * far * ux,
                        y2=side * far * uy,
                        at=at,
                        pen=_layer_pen(color=color, width=width, dashed=dashed),
                        z=z,
                        screen_size=True)

    def _add_line_item(
            self,
            x1: float,  # relative to `at`
            y1: float,
            x2: float,
            y2: float,
            at: ImagePoint,
            pen: QPen,
            z: float,
            screen_size: bool = False) -> None:
        """Add a line from (x1, y1) to (x2, y2), relative to `at` in the scene. With `screen_size` the lengths are
        screen pixels, the same at any zoom, instead of image pixels."""
        item = QGraphicsLineItem(x1, y1, x2, y2)
        if screen_size:
            item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)

        item.setPen(pen)
        item.setPos(qpointf(at))
        item.setZValue(z)
        self.scene.addItem(item)
        self._items.append(item)

    def _draw_tangent(
            self,
            at: ImagePoint,
            direction: Point,
            length: float,
            color: QColor,
            text: str | None,
            dashed: bool = False) -> None:
        """A grid voltage tangent (see `_draw_tick`) and, unless `text` is None, its label past its upper end."""
        self._draw_tick(
                at=at,
                direction=direction,
                length=length,
                color=color,
                dashed=dashed)

        if text is None:
            return

        tilt, ends_at_anchor = label_style(direction)
        self._draw_grid_label(
                text=text,
                at=ImagePoint(x=at.x + direction[0] * length / 2, y=at.y + direction[1] * length / 2),
                outward=direction,
                tilt=tilt,
                ends_at_anchor=ends_at_anchor,
                color=color)

    def _draw_tick(
            self,
            at: ImagePoint,
            direction: Point,
            length: float,
            color: QColor,
            dashed: bool = False) -> None:
        """A grid voltage tangent, `length` image pixels long (it scales with the image), centered on `at`; its
        line is the same width at any zoom (dashed, with equal dashes and gaps, for the interpolated one)."""
        half = length / 2
        for layer_color, extra, z in ((GRID_HALO_COLOR, GRID_HALO_EXTRA, Z_GRID_HALO), (color, 0.0, Z_GRID_TICK)):
            # (a pale layer, a little wider, under the line, so that it shows against the dark grid curves)
            self._add_line_item(
                    x1=-half * direction[0],
                    y1=-half * direction[1],
                    x2=half * direction[0],
                    y2=half * direction[1],
                    at=at,
                    pen=_layer_pen(color=layer_color, width=LOAD_LINE_WIDTH + extra, dashed=dashed),
                    z=z)

    def _draw_grid_label(
            self,
            text: str,
            at: ImagePoint,  # the upper end of the tangent
            outward: Point,  # from the middle of the tangent to its upper end
            tilt: float,  # degrees counterclockwise
            ends_at_anchor: bool,
            color: QColor = DC_LOAD_COLOR) -> None:
        """One grid voltage label, past the upper end `at` of a tangent."""
        font = label_font(GRID_LABEL_PIXELS)
        for brush_color, outline, z in ((GRID_HALO_COLOR, GRID_LABEL_HALO_WIDTH, Z_GRID_LABEL_HALO),
                                        (color, 0.0, Z_TEXT)):
            # (a pale outline of the digits under the digits, so that they show against the dark grid curves)
            label = QGraphicsSimpleTextItem(text)
            label.setFont(font)
            label.setBrush(QBrush(brush_color))
            if outline:
                label.setPen(cosmetic_pen(color=brush_color, width=outline))
            else:
                label.setPen(QPen(Qt.PenStyle.NoPen))
            label.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
            br = label.boundingRect()
            reach = GRID_LABEL_GAP  # screen pixels from the end of the tangent to the text
            edge_x = br.width() if ends_at_anchor else 0.0  # the middle of the text's edge that faces the tick
            # (the item's own transform applies even though it ignores the view's: local units are screen pixels)
            transform = QTransform()
            transform.translate(outward[0] * reach, outward[1] * reach)
            transform.rotate(-tilt)
            transform.translate(-edge_x, -br.height() / 2)
            label.setTransform(transform)
            label.setPos(qpointf(at))
            label.setZValue(z)
            self.scene.addItem(label)
            self._items.append(label)

    def _draw_operating_point(self, plate_V: float, marking: bool = False) -> None:
        """The operating point: an orange dot, the same size on the screen at any zoom. While grid
        tangents are being marked (`marking`) it is the load line's blue instead. While the load line is
        highlighted (either one) it has a white ring so that it still shows."""
        r = OPERATING_DOT_DIAMETER / 2  # screen pixels
        dot = QGraphicsEllipseItem(-r, -r, 2 * r, 2 * r)
        dot.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        ll = self.doc.load_line
        assert ll is not None
        dot.setPos(qpointf(self._axes().to_image(DataPoint(x=plate_V, y=ll.current_at(plate_V)))))
        if self._load_line_highlighted or self._ac_line_highlighted:
            dot.setPen(cosmetic_pen(color=OPERATING_DOT_RING_COLOR, width=OPERATING_DOT_RING_WIDTH))
        else:
            dot.setPen(QPen(Qt.PenStyle.NoPen))

        dot.setBrush(QBrush(DC_LOAD_COLOR if marking else OPERATING_DOT_COLOR))
        dot.setZValue(Z_OPERATING_POINT)
        self.scene.addItem(dot)
        self._items.append(dot)

    def _draw_power_curve(
            self,
            watts: float,
            display: ElementDisplay = ElementDisplay(),
            ref: LabelRef | None = None) -> None:
        """Draw I(mA) = 1000 * P / V, clipped to the plot rectangle (the label is not clipped, and is left out
        when `display` hides it)."""
        a = self._axes()
        w, h = self._image_size()
        x_lo, y_lo, x_hi, y_hi = a.data_range()

        # Sample along the X axis about every half image pixel. Near 0 V the curve runs off to
        # infinity; keep it within a limited distance of the plot.
        limit = 20.0 * max(w, h)
        assert a.y_len_px != 0  # RI#21: validated axes have a Y axis of some length (`AxisCalibration.validate`)
        reach = limit * abs(a.y1_mA - a.y0_mA) / abs(a.y_len_px)  # mA that is `limit` pixels along the Y axis
        steps = max(2, math.ceil(a.x_len_px / 0.5))
        path = QPainterPath()
        started = False
        last_visible = None
        for i in range(steps + 1):
            v = x_lo + (x_hi - x_lo) * i / steps
            if v > 0:
                ma = 1000.0 * watts / v
                x, y = a.to_image(DataPoint(x=v, y=max(a.y0_mA - reach, min(a.y0_mA + reach, ma))))
                if not started:
                    path.moveTo(x, y)
                    started = True
                else:
                    path.lineTo(x, y)

                if y_lo <= ma <= y_hi:
                    last_visible = (x, y)
            else:
                started = False

        self._add_limit_stroke(make_child=lambda parent: QGraphicsPathItem(path, parent))

        if last_visible is not None and display.visibility.label_shown():
            self._limit_label(
                    text=STR.LIMIT_TAG_POWER.format(watts=STR.watts(watts)),
                    position=lambda br, pad: ImagePoint(x=last_visible[0] - br.width() - pad, y=last_visible[1] + pad),
                    display=display,
                    ref=ref)

    def _limit_label(
            self,
            text: str,
            position: Callable[[QRectF, float], ImagePoint],
            display: ElementDisplay,
            ref: LabelRef | None) -> None:
        """The label of an electrical limit, in LIMIT_COLOR (the caller checks that `display` shows it).
        `position(br, pad)` is the label's top-left corner, given its bounding rectangle and the gap to keep from the
        limit (image pixels)."""
        pad = self._font_px() * 0.3
        self._overlay_label(
                text=text,
                color=LIMIT_COLOR,
                position=lambda br: position(br, pad),
                placement=display.label,
                ref=ref)

    def _draw_voltage_line(
            self,
            volts: float,
            display: ElementDisplay = ElementDisplay(),
            ref: LabelRef | None = None) -> None:
        """A vertical line at `volts`, clipped to the plot rectangle and labeled at its top end (the label is left
        out when `display` hides it)."""
        a = self._axes()
        x_lo, y_lo, x_hi, y_hi = a.data_range()
        if not x_lo <= volts <= x_hi:
            return  # not on the graph (the axes were changed after the value was set)

        q1 = a.to_image(DataPoint(x=volts, y=y_lo))
        q2 = a.to_image(DataPoint(x=volts, y=y_hi))
        self._add_limit_stroke(make_child=lambda parent: QGraphicsLineItem(QLineF(qpointf(q1), qpointf(q2)), parent))
        if display.visibility.label_shown():
            self._limit_label(
                    text=STR.LIMIT_TAG_VOLTAGE.format(volts=STR.volts(volts)),
                    position=lambda br, pad: ImagePoint(x=q2[0] - br.width() - pad, y=q2[1] + pad),
                    display=display,
                    ref=ref)

    def _draw_current_line(
            self,
            ma: float,
            display: ElementDisplay = ElementDisplay(),
            ref: LabelRef | None = None) -> None:
        """A horizontal line at `ma`, clipped to the plot rectangle and labeled above its left end (the label is left
        out when `display` hides it)."""
        a = self._axes()
        x_lo, y_lo, x_hi, y_hi = a.data_range()
        if not y_lo <= ma <= y_hi:
            return

        q1 = a.to_image(DataPoint(x=x_lo, y=ma))
        q2 = a.to_image(DataPoint(x=x_hi, y=ma))
        self._add_limit_stroke(make_child=lambda parent: QGraphicsLineItem(QLineF(qpointf(q1), qpointf(q2)), parent))
        if display.visibility.label_shown():
            self._limit_label(
                    text=STR.LIMIT_TAG_CURRENT.format(ma=STR.milliamps(ma)),
                    position=lambda br, pad: ImagePoint(x=q1[0] + pad, y=q1[1] - pad - br.height()),
                    display=display,
                    ref=ref)

    def label_pad(self) -> float:
        """How far the background of a label reaches beyond its text (image pixels)."""
        return self._font_px() * LABEL_BACKGROUND_PAD

    def label_at(self, scene_point: ImagePoint) -> LabelRef | None:
        """The label drawn at this scene position (x, y), if any (the one on top if they overlap); a little
        margin around the text counts, as far as the background reaches."""
        pad = self.label_pad()  # RI#22
        point = qpointf(scene_point)
        for label in reversed(self._labels):
            if label.item.boundingRect().adjusted(-pad, -pad, pad, pad).contains(label.item.mapFromScene(point)):
                return label.ref

        return None

    def label_geometry(self, ref: LabelRef) -> LabelPlace | None:
        """The text item of a drawn label and where it would be if it were not moved (x, y), or None if the label
        is not drawn."""
        for label in self._labels:
            if label.ref == ref:
                return LabelPlace(item=label.item, default=label.default)

        return None
