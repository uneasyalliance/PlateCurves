"""Colors, pens and the marker and cursor sizes."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen

AXIS_COLOR = QColor(200, 30, 30)
POWER_CURVE_COLOR = QColor(
        170,
        170,
        170,
        130)  # light gray; 4th value is alpha (0-255)
POWER_CURVE_WIDTH = 4  # screen pixels
MARKER_COLOR = QColor(0, 120, 255)
LOAD_LINE_COLOR = QColor(30, 115, 255)  # bright blue
LOAD_LINE_WIDTH = 2  # screen pixels
# While the pointer is on the load line, a soft glow of the same blue shows around it: stacked translucent
# lines, the widest first. It reaches LOAD_LINE_GLOW_REACH screen pixels beyond each edge of the line.
LOAD_LINE_GLOW_REACH = 2 * LOAD_LINE_WIDTH
LOAD_LINE_GLOW_COLOR = QColor(
        30,
        115,
        255,
        30)  # the load line's blue; 4th value is alpha (0-255), per layer
LOAD_LINE_GLOW_LAYERS = 8
LOAD_LINE_GLOW_WIDTHS = tuple(
        LOAD_LINE_WIDTH + 2 * LOAD_LINE_GLOW_REACH * (LOAD_LINE_GLOW_LAYERS - i) / LOAD_LINE_GLOW_LAYERS for i in range(
                LOAD_LINE_GLOW_LAYERS))  # 10 down to 3 pixels
MARKER_SIZE = 49  # screen pixels across the picked-point circle (odd)
PICK_CURSOR_SIZE = 127  # screen pixels across the crosshair cursor used while picking points (odd)


def cosmetic_pen(color, width):
    pen = QPen(color)
    pen.setCosmetic(True)  # constant on-screen width at any zoom
    pen.setWidthF(width)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen
