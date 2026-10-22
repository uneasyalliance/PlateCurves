"""Constants shared by several modules. No Qt in here, so the logic modules (axis_calibration,
document, file_validation, geometry) can be used and tested without PySide6. Constants used by one
module live in that module; colors and the marker size are in style.py and the keyboard
shortcuts in shortcuts.py."""
X_UNITS = "Plate Volts"
Y_UNITS = "Plate milliamps"
OHM = "\u03a9"

VERSION = "0.1"  # unreleased / unstable: kept at 0.1 for now, and file versions are not checked
WINDOW_FRAME_HEIGHT = 32  # room for a window's title bar above its contents
