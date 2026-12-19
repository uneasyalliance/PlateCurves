#
#  filekinds.py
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

"""File kinds: everything that differs between the kinds of file the program opens / saves."""
from dataclasses import dataclass

from .. import strings as STR

# Fields every saved file must contain. All the other fields a file can hold have a default
# (the value in a fresh Document), which is used when the file leaves them out.
REQUIRED_KEYS = (
        "format",
        "version",
        "image_path",
        "image_sha256",
        "graph_type")


@dataclass(frozen=True)
class FileKind:
    key: str  # short id ("image", "template", "graph"): the key in Document.file_paths
    name: str  # the word for this kind of file in messages
    description: str  # used when a file of another kind is opened: "a template"
    ext: str  # default file extension ("" for images)
    file_filter: str  # file dialog filter (the open dialog adds "All files")
    format: str  # value of the "format" field inside the file ("" for images)
    open_title: str  # menu item text and open dialog title
    shortcut: str  # keyboard shortcut of the open menu item
    save_title: str  # save dialog title ("" for images, which are never saved)
    is_template: bool = False  # opening it starts an untitled graph; graphs saved later are based on it

    @property
    def open_filter(self) -> str:
        return self.file_filter + ";;" + STR.FILTER_ALL_FILES

    @property
    def required_keys(self) -> tuple[str, ...]:
        """The fields a saved file of this kind must contain."""
        return REQUIRED_KEYS


IMAGE_FILE = FileKind(
        key="image",
        name=STR.NOUN_IMAGE,
        description=STR.NOUN_AN_IMAGE,
        ext="",
        file_filter=STR.FILTER_IMAGES,
        format="",
        open_title=STR.DIALOG_IMPORT_IMAGE,
        shortcut="Ctrl+I",
        save_title="")
TEMPLATE_FILE = FileKind(
        key="template",
        name=STR.NOUN_TEMPLATE,
        description=STR.NOUN_A_TEMPLATE,
        ext=".pcg_tmpl",
        file_filter=STR.KIND_TEMPLATE_FILTER,
        format="plate-graph-template",
        open_title=STR.DIALOG_LOAD_TEMPLATE,
        shortcut="Ctrl+T",
        save_title=STR.DIALOG_SAVE_TEMPLATE,
        is_template=True)
GRAPH_FILE = FileKind(
        key="graph",
        name=STR.NOUN_GRAPH,
        description=STR.NOUN_A_GRAPH,
        ext=".pcg",
        file_filter=STR.KIND_GRAPH_FILTER,
        format="plate-curve-graph",
        open_title=STR.DIALOG_OPEN_GRAPH,
        shortcut="Ctrl+O",
        save_title=STR.DIALOG_SAVE_GRAPH)
OPEN_KINDS = (IMAGE_FILE, TEMPLATE_FILE, GRAPH_FILE)  # order of the File menu items
SAVED_KINDS = (TEMPLATE_FILE, GRAPH_FILE)  # kinds that we save (they have a "format")


def kind_for_path(path: str) -> FileKind:
    """Which kind of file this is, going by its extension (anything else is an image)."""
    low = path.lower()
    for kind in SAVED_KINDS:
        if low.endswith(kind.ext):
            return kind

    return IMAGE_FILE
