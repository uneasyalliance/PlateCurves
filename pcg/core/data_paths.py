#
#  data_paths.py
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

"""Where the program's data files are kept by default, and how paths inside saved files are written and read. No Qt.

The default folders are `data/images`, `data/templates` and `data/graphs` in the folder that holds
plate_curve_grapher.py (`APP_DIR`: where the program is, not the shell's current directory, which changes with
where it was started from).

Inside a saved file, the image that sits directly in its default folder is stored as the bare file name; anything
else as a full path. When a file is read, a stored value is resolved like this: a full path is used as it is,
a bare name is looked up in the default folder of its kind (images), and a relative path with a folder part
(`scans/a.png`) is taken from `APP_DIR`. The program itself always works with full paths; only the file holds
the short form."""
from __future__ import annotations

import os

APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # (this is pcg/core/)
DATA_DIR = "data"
HELP_PATH = os.path.join(APP_DIR, "help", "using.md")  # the user guide (Markdown), shown from the Help menu
LICENSE_PATH = os.path.join(APP_DIR, "LICENSE")  # the license text (plain text), shown from the About box
FOLDERS = {
        "image": "images",
        "template": "templates",
        "graph": "graphs"}  # by FileKind.key


def _data_folder(kind_key: str) -> str:
    """The default folder for files of this kind (the full path; it may not exist yet)."""
    return os.path.join(APP_DIR, DATA_DIR, FOLDERS[kind_key])


def existing_folder(kind_key: str) -> str:
    """The default folder of this kind if it exists, else "" (a file dialog then starts where it likes)."""
    folder = _data_folder(kind_key)
    return folder if os.path.isdir(folder) else ""


def make_folder(kind_key: str) -> str:
    """The default folder of this kind, made if needed; "" if it can't be made."""
    folder = _data_folder(kind_key)
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        return ""

    return folder


def _same_folder(a: str, b: str) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _has_folder_part(path: str) -> bool:
    return os.sep in path or "/" in path or (os.altsep is not None and os.altsep in path)


def stored_form(path: str, kind_key: str) -> str:
    """How to write this full path in a file: the bare file name if it is directly in the default folder of this kind,
    else the path as it is."""
    if not path or not os.path.isabs(path):
        return path

    if _same_folder(os.path.dirname(path), _data_folder(kind_key)):
        return os.path.basename(path)

    return path


def resolve(stored: str, kind_key: str) -> str:
    """The full path for a value read from a file (see the module text)."""
    if os.path.isabs(stored):
        return stored

    if _has_folder_part(stored):
        return os.path.normpath(os.path.join(APP_DIR, stored))

    return os.path.join(_data_folder(kind_key), stored)
