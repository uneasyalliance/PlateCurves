#
#  files.py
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

"""Reading and writing the files: images, templates (.pcg_tmpl) and load line graphs (.pcg).

These functions do only the file work and tell the user about problems (with message boxes
parented on `parent`). What happens to the window afterwards (mode, title, recent files, the
offer to save the file being replaced) is decided by the caller."""
import json
import os
import shutil
import traceback
from contextlib import suppress
from typing import NamedTuple

from PySide6.QtGui import QImage, QImageReader
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from ..core.aliases import JsonDict
from ..core.document import Document, file_sha256
from ..core.file_validation import validate_document
from ..core.data_paths import make_folder, resolve
from ..core.filekinds import IMAGE_FILE, FileKind

from .. import strings as STR

TEMPORARY_SUFFIX = ".saving"  # RI#4: a file is written as <its name>.saving, then renamed


def read_image_file(path: str) -> QImage:
    """Load an image file (EXIF orientation applied) as ARGB32. Raises ValueError if unreadable."""
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    img = reader.read()
    if img.isNull():
        raise ValueError(reader.errorString())

    return img.convertToFormat(QImage.Format.Format_ARGB32)


class LoadedDocument(NamedTuple):
    """A document read from a file and its image."""
    doc: Document
    image: QImage


class ReferencedImage(NamedTuple):
    """The image a saved file refers to, as read from the stored path."""
    path: str
    sha256: str  # as computed (lower case)
    image: QImage


def load_image_document(parent: QWidget, path: str) -> LoadedDocument | None:
    """A new Document for an image file and the image itself, as a LoadedDocument. Returns None if
    the image can't be read (the user has been told). Saved files refer to the image by its path
    and checksum."""
    path = os.path.abspath(path)
    try:
        img = read_image_file(path)
        sha = file_sha256(path)
    except (OSError, ValueError) as exc:
        QMessageBox.warning(parent, STR.IMPORT_FAILED_TITLE, STR.IMPORT_FAILED.format(detail=exc))
        return None

    return LoadedDocument(
            doc=Document(image_path=path, image_sha256=sha, title_name=os.path.basename(path)),
            image=img)


def _load_referenced_image(parent: QWidget, data: JsonDict) -> ReferencedImage | None:
    """Load the image a template / .pcg file refers to, from exactly the stored path, and
    check it against the stored checksum.
    Returns a ReferencedImage, or None if the image is missing or the checksum differs
    (the user has been told). Raises OSError / ValueError for unreadable files."""
    stored = resolve(str(data["image_path"]), IMAGE_FILE.key)
    expected = str(data["image_sha256"])
    if not os.path.isfile(stored):
        QMessageBox.warning(parent, STR.IMAGE_NOT_FOUND_TITLE, STR.IMAGE_NOT_FOUND.format(path=stored))
        return None

    actual = file_sha256(stored)
    if actual.lower() != expected.lower():
        QMessageBox.warning(
                parent,
                STR.CHECKSUM_FAILURE_TITLE,
                STR.CHECKSUM_FAILURE.format(
                        path=stored,
                        stored=expected,
                        actual=actual))
        return None

    return ReferencedImage(path=stored, sha256=actual, image=read_image_file(stored))


def _reject_constant(name: str) -> float:
    """RI#1: JSON has no Infinity or NaN, so a file holding one is not valid JSON (Python's json reads them by
    default)."""
    raise ValueError(name)


def load_saved_document(parent: QWidget, kind: FileKind, path: str) -> LoadedDocument | None:
    """Read a template or a .pcg graph file (kind says which) and the image it refers to.
    Returns a LoadedDocument, or None if the file can't be used (the user has been told)."""

    def fail(detail: str) -> None:
        QMessageBox.warning(
                parent,
                STR.OPEN_FAILED_TITLE,
                STR.OPEN_FAILED.format(
                        kind=kind.name,
                        path=path,
                        detail=detail))

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f, parse_constant=_reject_constant)  # RI#1
    except OSError as exc:
        fail(STR.FILE_UNREADABLE.format(detail=exc))
        return None
    except ValueError as exc:  # includes JSON syntax errors and bad UTF-8
        fail(STR.FILE_NOT_JSON.format(detail=exc))
        return None

    problems = validate_document(data=data, kind=kind)
    if problems:
        fail(STR.FILE_INVALID.format(problems="\n".join(STR.FILE_PROBLEM_LINE.format(problem=p) for p in problems)))
        return None

    try:
        located = _load_referenced_image(parent=parent, data=data)
        if located is None:
            return None  # image missing or checksum failure (already reported)

        img = located.image
        doc = Document.from_dict(data=data, kind=kind, path=path)
        doc.image_sha256 = located.sha256  # the checksum as computed (lower case)
    except (OSError, ValueError) as exc:
        fail(STR.FILE_DATA_UNUSABLE.format(detail=exc))
        return None
    except Exception as exc:  # a bug in the program, not a bad file: say where
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        fail(
                STR.PROGRAM_ERROR.format(
                        error=f"{type(exc).__name__}: {exc}",
                        function=frame.name,
                        line=frame.lineno))
        return None

    return LoadedDocument(doc=doc, image=img)


def report_display_error(
        parent: QWidget,
        kind: FileKind,
        path: str,
        exc: Exception) -> None:
    """Tell the user about a program error (not a bad file) while showing an opened file."""
    frame = traceback.extract_tb(exc.__traceback__)[-1]
    QMessageBox.warning(
            parent,
            STR.OPEN_FAILED_TITLE,
            STR.OPEN_FAILED_DISPLAY.format(
                    kind=kind.name,
                    path=path,
                    error=f"{type(exc).__name__}: {exc}",
                    function=frame.name,
                    line=frame.lineno))


def write_document(
        parent: QWidget,
        doc: Document,
        kind: FileKind,
        path: str) -> bool:
    """Write `doc` as a file of this kind. Returns False if it could not be written (the user
    has been told). RI#4: it is written to a temporary file next to it first, which then replaces the file in one
    step, so a failed save leaves an existing file as it was (with its permissions)."""
    temporary = path + TEMPORARY_SUFFIX
    try:
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(doc.to_dict(kind), f, indent=2, allow_nan=False)  # RI#1: never write Infinity or NaN
            f.write("\n")
        if os.path.exists(path):
            shutil.copymode(path, temporary)
        os.replace(temporary, path)
    except (OSError, ValueError) as exc:  # (ValueError: a number that is not finite)
        with suppress(OSError):  # (there may be nothing to remove)
            os.remove(temporary)
        QMessageBox.warning(parent, STR.SAVE_FAILED_TITLE, STR.SAVE_FAILED.format(kind=kind.name, detail=exc))
        return False

    return True


def ask_save_path(parent: QWidget, kind: FileKind, default: str) -> str | None:
    """Ask for the name to save a file of this kind under (`default` is offered first), warning
    before replacing an existing file. Returns the path (with the extension added if it was left
    off), or None if cancelled."""
    if not default:
        default = make_folder(kind.key)  # (the first save makes the default folder)
    path, _ = QFileDialog.getSaveFileName(
            parent,
            kind.save_title,
            default,
            kind.file_filter)
    if not path:
        return None

    if not path.lower().endswith(kind.ext):
        # The dialog only checked for the name as entered, so check the final name here
        path += kind.ext
        if os.path.exists(path) and not _confirm_replace(parent=parent, path=path):
            return None

    return path


def _confirm_replace(parent: QWidget, path: str) -> bool:
    answer = QMessageBox.question(
            parent,
            STR.SAVE_AS,
            STR.SAVE_REPLACE_ASK.format(name=os.path.basename(path)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes
