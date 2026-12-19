#
#  help.py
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

"""The Help tables (Help > Mouse and Help > Keyboard): what each mouse action and key does. Wording shared with the
menus comes from the other modules (Save, Close, Quit ...). Names: HELP_<ITEM> is the action or key, HELP_<ITEM>_DOES
what it does; a description several rows share has its own name."""

# ---- Mouse: actions
HELP_CLICK = "Click"
HELP_SPACE_DRAG = "Space + drag"
HELP_WHEEL = "Wheel"
HELP_SHIFT_WHEEL = "Shift + wheel"
HELP_CMD_WHEEL = "Cmd + wheel"
HELP_CTRL_WHEEL = "Ctrl + wheel"
HELP_RIGHT_CLICK = "Right click"
HELP_TRACKPAD = "Trackpad:"
HELP_SWIPE = "Two-finger swipe"
HELP_PINCH = "Pinch"

# ---- Mouse: what they do
HELP_CLICK_DOES = "Pick a point (when requested)"
HELP_SPACE_DRAG_DOES = "Pan the image"
HELP_WHEEL_DOES = "Vertical scroll"
HELP_SHIFT_WHEEL_DOES = "Horizontal scroll"
HELP_ZOOM_DOES = "Zoom"
HELP_RIGHT_CLICK_DOES = "Context Menu"
HELP_SWIPE_DOES = "Scroll in any direction"
HELP_PINCH_WINDOWS_DOES = "Zoom (precision touchpads)"
HELP_PINCH_OTHER_DOES = "Zoom (if supported)"

# ---- Keyboard: keys
HELP_ARROWS = "Arrow keys"
HELP_PAGE_KEYS = "Page Up / Down"
HELP_SPACE = "Space"
HELP_ESC = "Esc"

# ---- Keyboard: what they do
HELP_ARROWS_DOES = "Scroll"
HELP_PAGE_KEYS_DOES = "Scroll a page"
HELP_SPACE_DOES = "Hold and drag to pan"
HELP_ESC_DOES = "Cancel current operation (or go back one step in a multi-step operation)"
HELP_ZOOM_IN_DOES = "Zoom in"
HELP_ZOOM_OUT_DOES = "Zoom out"
HELP_FIT_DOES = "Fit the image to window"

# ---- Other
HELP_OR = " or "  # between the shortcuts of one command
