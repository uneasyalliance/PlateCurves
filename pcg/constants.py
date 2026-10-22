"""Constants shared by the modules. No Qt in here, so the logic modules (calibration, document,
validation, geometry) can be used and tested without PySide6; colors are in style.py and the
keyboard shortcuts in shortcuts.py."""
X_UNITS = "Plate Volts"
Y_UNITS = "Plate milliamps"
OHM = "\u03a9"

VERSION = "0.1"  # unreleased / unstable: kept at 0.1 for now, and file versions are not checked
MAX_RECENT = 8  # entries kept in File > Open Recent
WHEEL_ZOOM_STEP = 1.15  # zoom factor of one wheel notch (Ctrl/Cmd + wheel)
AUTO_ZOOM = 5.0  # while defining axes, zoom this many times the "fit the image" size
WINDOW_FRAME_HEIGHT = 32  # room for a window's title bar above its contents
MARKER_SIZE = 49  # screen pixels across the picked-point circle and the picking cursor (odd)
AUTO_ZOOM_MS = 1000  # duration of one automatic zoom / pan
ZOOM_MAX = 10.0  # zoom in up to 10 times the baseline size (original size, or the fitted size)
ZOOM_MIN = 0.25  # zoom out to 1/4 of the baseline size

# Shortest allowed axis, as a fraction of the image width (X axis) or height (Y axis): short
# reference distances make the calibration less accurate.
MIN_AXIS_FRACTION = 0.2
# A right click is "near" an axis point when it is within this fraction of the image width
# (horizontally) and of the image height (vertically) of it.
NEAR_FRACTION = 0.10
AXIS_TOO_SHORT = "Axis too short, use the farthest available reference point for greatest accuracy"

# Window title name of a load line graph that has not been saved yet
UNTITLED_GRAPH = "(Untitled load line graph)"
# Same, for a template made from an imported image
UNTITLED_TEMPLATE = "(Untitled template)"
