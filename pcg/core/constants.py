#
#  constants.py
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

"""Constants shared by several modules. No Qt in here, so the logic modules (axis_calibration,
document, file_validation, geometry) can be used and tested without PySide6. Constants used by one
module live in that module; colors and the marker size are in style.py and the keyboard
shortcuts in shortcuts.py."""
DEFAULT_GRID_CURRENT_V = -1.0  # where grid current starts, if no datasheet value is entered (a rule of thumb)
SINE_PEAK_TO_RMS = 2.0 ** 0.5  # the peak of a sine wave over its RMS value
WINDOW_FRAME_HEIGHT = 32  # room for a window's title bar above its contents
AUTO_ZOOM = 5.0  # an automatic zoom in to place a point: this many times the "fit the image" size
