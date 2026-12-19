#
#  general.py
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

"""Wording that mentions nothing specific to the application's subject (plate curves, load lines, and so on): files,
windows, menus of any program. "Template" and "graph" count as general here: they only mean a kind of document and
the document itself (the nouns and dialog titles are NOUN_ and DIALOG_ names; the application's own file kinds, with
their file extensions, are KIND_ names in `domain.py`). A phrase with any domain term in it belongs in `domain.py`,
built from a template here when its frame is generic. Phrases are whole strings with {named} fields (filled with
`.format(name=...)`), never fragments to be glued together. Imports are underscored so that `import *` exports only
wording."""

# ---- Unicode characters (named here, not written in the wording; the electronics ones are in domain.py)
U_TIMES = "\u00d7"  # multiplication sign
U_PLUS_MINUS = "\u00b1"  # plus-minus sign
U_EM_DASH = "\u2014"  # em dash: no value
U_COMMAND_KEY = "\u2318"  # place of interest sign: the Mac's Command key
U_ARROW_LEFT = "\u2190"  # leftwards arrow
U_ARROW_RIGHT = "\u2192"  # rightwards arrow
U_ARROW_UP = "\u2191"  # upwards arrow
U_ARROW_DOWN = "\u2193"  # downwards arrow
U_TRIANGLE_LEFT = "\u25c0"  # black left-pointing triangle: a step button
U_TRIANGLE_RIGHT = "\u25b6"  # black right-pointing triangle: a step button
U_TURN_ANTICLOCKWISE = "\u21ba"  # anticlockwise open circle arrow: a step button
U_TURN_CLOCKWISE = "\u21bb"  # clockwise open circle arrow: a step button

# ---- Menu bar
MENU_FILE = "&File"
MENU_GRAPH = "&Graph"
MENU_VIEW = "&View"
MENU_WINDOW = "&Window"
MENU_HELP = "&Help"

# ---- File menu
MENU_OPEN_RECENT = "Open Recent"
MENU_CLEAR_RECENT = "Clear Recent"
MENU_SAVE = "Save"
MENU_SAVE_AS = "Save As..."
MENU_SAVE_TEMPLATE = "Save as Template..."
MENU_NEW_WINDOW = "New Window"
MENU_CLOSE = "Close"
MENU_QUIT = "Quit"

# ---- View menu
MENU_ZOOM_IN = "Zoom In"
MENU_ZOOM_OUT = "Zoom Out"
MENU_FIT_TO_WINDOW = "Fit to Window"

# ---- Input devices and keys (the Help menu items, table headings)
MOUSE = "Mouse"
KEYBOARD = "Keyboard"
KEY_CTRL = "Ctrl"

# ---- Buttons
BTN_CANCEL = "Cancel"
BTN_OK = "OK"
BTN_DONE = "Done"
BTN_ACCEPT = "Accept"

# ---- File types: nouns, filters and dialog titles (the application's own file kinds are in domain.py)
NOUN_IMAGE = "image"
NOUN_AN_IMAGE = "an image"
NOUN_TEMPLATE = "template"
NOUN_A_TEMPLATE = "a template"
NOUN_GRAPH = "graph"
NOUN_A_GRAPH = "a graph"
FILTER_ALL_FILES = "All files (*)"
FILTER_IMAGES = "Images (*.jpg *.jpeg *.png *.gif *.bmp *.tif *.tiff *.webp)"
DIALOG_IMPORT_IMAGE = "Import graph image"
DIALOG_LOAD_TEMPLATE = "Load graph template"
DIALOG_SAVE_TEMPLATE = "Save Graph Template"
DIALOG_OPEN_GRAPH = "Open graph"
DIALOG_SAVE_GRAPH = "Save Graph"

# ---- Window titles and names
TITLE_UNTITLED = "(Untitled)"
TITLE_MODIFIED = " (modified)"
WINDOW_EMPTY = "(Empty)"
WINDOW_DUPLICATE = "{name} ({number})"
TITLE_NAME = f" {U_EM_DASH} {{name}}"  # after the program's name

# ---- Opening a file
OPEN_FAILED_TITLE = "Open failed"
OPEN_FAILED = "Could not open {kind}:\n{path}\n\n{detail}"
OPEN_FAILED_DISPLAY = (
        "Could not open {kind}:\n{path}\n\n"
        "Unexpected program error while displaying the file: {error}\n"
        "(in {function}, line {line})")
OPEN_RECENT_MISSING = "This file no longer exists:\n{path}"

# ---- Reading a file: problems
FILE_UNREADABLE = "The file could not be read: {detail}"
FILE_NOT_JSON = "The file is not valid JSON: {detail}"
FILE_INVALID = "The file is invalid:\n{problems}"
FILE_PROBLEM_LINE = "  - {problem}"
FILE_DATA_UNUSABLE = "The file's data could not be used: {detail}"

# ---- Program errors
PROGRAM_ERROR = "Unexpected program error: {error}\n(in {function}, line {line})"

# ---- Images
IMPORT_FAILED_TITLE = "Import failed"
IMPORT_FAILED = "Could not read the image:\n{detail}"
IMAGE_NOT_FOUND_TITLE = "Image not found"
IMAGE_NOT_FOUND = "The graph image was not found:\n{path}"
CHECKSUM_FAILURE_TITLE = "Image checksum failure"
CHECKSUM_FAILURE = (
        "The image file doesn't match the one this file was created with "
        "(its SHA-256 checksum is different; the image has been changed or replaced):\n"
        "{path}\n\n"
        "checksum stored in file: {stored}\n"
        "checksum of image file:  {actual}")

# ---- Saving a file
SAVE_FAILED_TITLE = "Save failed"
SAVE_FAILED = "Could not save {kind}:\n{detail}"
SAVE_AS = "Save As"  # the dialog title and the Help row
SAVE_REPLACE_ASK = "{name} already exists.\nDo you want to replace it?"

# ---- Unsaved changes
UNSAVED_TITLE = "Unsaved changes"
UNSAVED_CURRENT_FILE = "The current file"
UNSAVED_ASK_SAVE = "{name} has been modified.\nDo you want to save your changes?"

# ---- Number entry
NUMBER_REQUIRED = "Please enter a decimal number for {name}."
NUMBER_POSITIVE = "{name} must be greater than zero."
NUMBER_NOT_ABOVE_ZERO = "{name} must be zero or below."

# ---- Status messages
OPENED = "{kind} opened: {path}"
SAVED = "Saved: {path}"
SAVED_TEMPLATE = "Saved as template: {path}"
NO_CHANGE = "No change."
