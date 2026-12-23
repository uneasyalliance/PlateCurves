#
#  style.py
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

"""Colors, pens and the marker and cursor sizes."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette, QPen
from PySide6.QtWidgets import QWidget

from ..core.display import Background

AXIS_COLOR =                QColor(200, 30, 30)
LIMIT_COLOR =               QColor(185, 135, 75)  # light brown: the electrical limit lines and curve, and their text
LIMIT_HALO_COLOR =          QColor(255, 255, 255, 170)  # the pale band under the limit dashes, so they show on black
GRID_HALO_COLOR =           QColor(255, 255, 255, 170)  # the pale layer under the grid tangents and their labels
TEXT_LABEL_COLOR =          QColor(20, 20, 20)  # the user's own labels and the axis titles: near black
LABEL_BORDER_COLOR =        QColor(0, 0, 0)  # the border some labels have
MARKER_COLOR =              QColor(0, 120, 255)  # blue: the picked-point marker, and the outline of a label being moved
AC_LOAD_LINE_COLOR =        QColor(20, 160, 80)  # emerald green: the AC load line (solid) and its label
AC_LOAD_LINE_HALO_COLOR =   QColor(255, 255, 255, 170)  # the pale band under the AC load line, so it shows on black
DC_LOAD_LINE_COLOR =        QColor(30, 115, 255)  # bright blue: the DC load line, and its label
AC_LOAD_LINE_GLOW_COLOR =   QColor(20, 160, 80, 30)  # the AC load line's green, translucent like DC_LOAD_LINE_GLOW_COLOR
DC_LOAD_LINE_GLOW_COLOR =   QColor(30, 115, 255, 30)  # the load line's blue; 4th value is alpha (0-255), per layer
OPERATING_BAND_COLOR =      QColor(255, 170, 90, 90)  # a pale orange (the gauge is orange, the load line blue)
OPERATING_BAND_HALO_COLOR = QColor(255, 255, 255, 110)  # a pale layer under it so that it shows on dark and light scans
OPERATING_DOT_RING_COLOR =  QColor(255, 255, 255)  # white: the ring around the operating point's dot
GAUGE_COLOR =               QColor(255, 122, 0)  # orange: the tangent being fitted (not the blue of the load line)
GAUGE_HALO_COLOR =          QColor(255, 255, 255, 170)
LABEL_BACKGROUND_COLORS = {  # behind a label's text (the transparent background has none)
        Background.OPAQUE: QColor(255, 255, 255),
        Background.TRANSLUCENT: QColor(255, 255, 255, 170)}
OPERATING_DOT_COLOR = GAUGE_COLOR  # the operating point's dot, except while grid tangents are marked
WARNING_COLOR =             QColor(176, 0, 32)  # dark red: warnings (a popup, the status bar, a readout row)
WARNING_DARK_MODE_COLOR =   QColor(255, 120, 120)  # RI#38: light red, for warnings on a dark (dark mode) background
HINT_COLOR =                QColor(128, 128, 128)  # gray: the range hints beside a popup's boxes

LIMIT_WIDTH = 1.5  # screen pixels
LIMIT_HALO_EXTRA = 2.0  # screen pixels: how much wider the limit's halo is than its line
AC_LOAD_LINE_HALO_EXTRA = 2.0  # screen pixels: how much wider the AC load line's halo is than the line
GRID_HALO_EXTRA = 2.0  # screen pixels: how much wider than the tangent's line the layer under it is
GRID_LABEL_HALO_WIDTH = 3.0  # screen pixels: the thickness of the outline behind a grid voltage label's digits
EVEN_DASH = (4.0, 4.0)  # the dash and the gap of a dashed line, in line widths: equal
LABEL_SIZE_FRACTION = 1 / 45  # the text height of every label, as a fraction of the image's smaller side
LABEL_SIZE_SCALE = 1.0  # the size setting for all labels: 1.0 is the usual size (a later setting per kind of label)
LABEL_SIZE_LEAST = 10  # image pixels: the least text height of a label, so that it can still be read
LABEL_BORDER_FRACTION = 1 / 15  # its width, as a fraction of the label's text height (so it scales like the text)
LABEL_BORDER_LEAST = 1.0  # image pixels: its least width
LOAD_LINE_WIDTH = 2  # screen pixels: the DC and AC load lines
# While the pointer is on the load line, a soft glow of the same blue shows around it: stacked translucent
# lines, the widest first. It reaches LOAD_LINE_GLOW_REACH screen pixels beyond each edge of the line.
LOAD_LINE_GLOW_REACH = 2 * LOAD_LINE_WIDTH
LOAD_LINE_GLOW_LAYERS = 8
LOAD_LINE_GLOW_WIDTHS = tuple(
        LOAD_LINE_WIDTH + 2 * LOAD_LINE_GLOW_REACH * (LOAD_LINE_GLOW_LAYERS - i) / LOAD_LINE_GLOW_LAYERS
        for i in range(LOAD_LINE_GLOW_LAYERS))  # 10 down to 3 pixels
OPERATING_BAND_WIDTH = 6 * LOAD_LINE_WIDTH  # screen pixels: the part of the load line the operating point is on
OPERATING_BAND_HALO_EXTRA = 4  # screen pixels wider than the band
OPERATING_DOT_DIAMETER = 3 * LOAD_LINE_WIDTH  # screen pixels: the operating point (orange; blue while marking)
OPERATING_DOT_RING_WIDTH = 1.5  # screen pixels: the white ring around the dot while the load line is highlighted
GRID_HIT_PIXELS = 4.0  # how close (screen pixels) the pointer must be to a tangent's line to be on it
GRID_POPUP_CLEARANCE = 24  # pixels between a picked grid tangent and the popup that asks for its voltage
GRID_LABEL_PIXELS = 20  # screen pixels: the height of the text of a grid voltage label (the same at any zoom)
GAUGE_GAP = 12  # screen pixels: the gap in the middle of the tangent gauge, so the curve under it shows
GAUGE_WIDTH = LOAD_LINE_WIDTH  # screen pixels: the tangent gauge's line
GAUGE_HALO_WIDTH = GAUGE_WIDTH + 2  # screen pixels: the pale band under it, so that it shows on black curves too
GRID_LABEL_GAP = 2  # screen pixels between the end of a tick and its label
OPERATING_HIT_PIXELS = OPERATING_DOT_DIAMETER / 2 + 4  # pointer distance (screen px) that shows the readout
LABEL_BACKGROUND_PAD = 0.15  # how far the background reaches beyond the text, as a fraction of the font height
NEAR_LIMIT_PIXELS = 5.0  # how close (screen pixels) the pointer must be to a limit curve / line (the line is thin)
AXIS_WIDTH = 1.5  # screen pixels: axis lines and ticks
MARKER_SIZE = 49  # screen pixels across the picked-point circle (odd)
PICK_CURSOR_SIZE = 127  # screen pixels across the crosshair cursor used while picking points (odd)

# Stacking order of the scene items, lowest first
Z_IMAGE = 0
Z_LIMIT = 1  # max power curve, max voltage / current lines
Z_LOAD_LINE_GLOW = 1.5
Z_LINE = 2  # the axes and the load line
Z_GRID_HALO = 2.35  # the pale layer under the grid tangent ticks
Z_GRID_TICK = 2.4  # the grid tangent ticks: on the load line, under the operating point
Z_OPERATING_POINT = 2.5  # the operating point dot: on the load line, under the labels
Z_GRID_LABEL_HALO = 2.95  # the pale outline behind the grid voltage labels
Z_TEXT = 3  # labels
Z_GUIDE = 4  # guide lines while picking a point
Z_MARKER = 5  # the circle with cross-hairs at a picked point

HINT_STYLE = f"color: {HINT_COLOR.name()};"  # style sheet of the range hints beside a popup's boxes
GUIDE_LIGHT_STYLE = "QTextBrowser { background-color: #f2f6fa; color: #222222; }"  # the user guide: pale blue-gray
GUIDE_DARK_STYLE = "QTextBrowser { background-color: #000000; color: #ffffff; }"  # ... and white on black in dark mode
DARK_LIGHTNESS = 128  # a window color darker than this (0 black to 255 white) means the system is in dark mode


def dark_mode(widget: QWidget) -> bool:
    """True if `widget` has the colors of dark mode (its window color is dark)."""
    return widget.palette().color(QPalette.ColorRole.Window).lightness() < DARK_LIGHTNESS


def warning_style(widget: QWidget) -> str:
    """RI#38: the style sheet of the red warning in a popup and in the status bar, which have the system's colors: the
    dark red, or a light red in dark mode. (The side panel's readout rows have a fixed light background: always the
    dark red.)"""
    color = WARNING_DARK_MODE_COLOR if dark_mode(widget) else WARNING_COLOR
    return f"color: {color.name()};"


# Cosmetic pens are used to draw strokes that have a constant width regardless of any transformations
# applied to the QPainter they are used with. Drawing a shape with a cosmetic pen ensures that its
# outline will have the same thickness at different scale factors.
def cosmetic_pen(color: QColor, width: float) -> QPen:
    """A pen `width` screen pixels wide at any zoom."""
    pen = QPen(color)
    pen.setCosmetic(True)  # constant width on the screen at any zoom
    pen.setWidthF(width)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen


def flat_cosmetic_pen(color: QColor, width: float) -> QPen:
    """Like cosmetic_pen, but the ends of the stroke are cut square exactly where it ends."""
    pen = cosmetic_pen(color=color, width=width)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    return pen


def dashed_cosmetic_pen(color: QColor, width: float, dash: tuple[float, float] | None = None) -> QPen:
    """A `cosmetic_pen` that draws a dashed line: with the standard dashes, or `dash` = (dash, gap) in line widths."""
    pen = cosmetic_pen(color=color, width=width)
    if dash is None:
        pen.setStyle(Qt.PenStyle.DashLine)
    else:
        pen.setDashPattern(list(dash))

    return pen
