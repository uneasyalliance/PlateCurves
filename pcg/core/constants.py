"""Constants shared by several modules. No Qt in here, so the logic modules (axis_calibration,
document, file_validation, geometry) can be used and tested without PySide6. Constants used by one
module live in that module; colors and the marker size are in style.py and the keyboard
shortcuts in shortcuts.py."""
VERSION = "0.1"  # unreleased / unstable: kept at 0.1 for now, and file versions are not checked
DEFAULT_GRID_CURRENT_V = -1.0  # where grid current starts, if no datasheet value is entered (a rule of thumb)
SINE_PEAK_TO_RMS = 2.0 ** 0.5  # the peak of a sine wave over its RMS value
WINDOW_FRAME_HEIGHT = 32  # room for a window's title bar above its contents
