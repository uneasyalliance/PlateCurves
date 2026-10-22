"""Colors and pens."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen

AXIS_COLOR = QColor(200, 30, 30)
POWER_CURVE_COLOR = QColor(170, 170, 170, 130)  # light gray; 4th value is alpha (0-255)
POWER_CURVE_WIDTH = 4  # screen pixels
MARKER_COLOR = QColor(0, 120, 255)
LOAD_LINE_COLOR = QColor(30, 115, 255)  # bright blue
LOAD_LINE_WIDTH = 2  # screen pixels


def cosmetic_pen(color, width):
    pen = QPen(color)
    pen.setCosmetic(True)  # constant on-screen width at any zoom
    pen.setWidthF(width)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    return pen
