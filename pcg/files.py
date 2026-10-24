"""Reading and writing the files: images, templates (.pcg_tmpl) and load line graphs (.pcg).

These functions do only the file work and tell the user about problems (with message boxes
parented on `parent`). What happens to the window afterwards (mode, title, recent files, the
offer to save the file being replaced) is decided by the caller."""
import json
import os
import traceback

from PySide6.QtGui import QImage, QImageReader
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from .aliases import JsonDict
from .document import Document, file_sha256
from .file_validation import validate_document
from .filekinds import FileKind


def read_image_file(path: str) -> QImage:
    """Load an image file (EXIF orientation applied) as ARGB32. Raises ValueError if unreadable."""
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    img = reader.read()
    if img.isNull():
        raise ValueError(reader.errorString())

    return img.convertToFormat(QImage.Format.Format_ARGB32)


def load_image_document(parent: QWidget, path: str) -> tuple[Document, QImage] | None:
    """A new Document for an image file and the image itself, as (doc, image). Returns None if
    the image can't be read (the user has been told). Saved files refer to the image by its path
    and checksum."""
    path = os.path.abspath(path)
    try:
        img = read_image_file(path)
        sha = file_sha256(path)
    except (OSError, ValueError) as exc:
        QMessageBox.warning(parent, "Import failed", f"Could not read the image:\n{exc}")
        return None

    return Document(image_path=path, image_sha256=sha, title_name=os.path.basename(path)), img


def _load_referenced_image(parent: QWidget, data: JsonDict) -> tuple[str, str, QImage] | None:
    """Load the image a template / .pcg file refers to, from exactly the stored path, and
    check it against the stored checksum.
    Returns (path, sha256, QImage), or None if the image is missing or the checksum differs
    (the user has been told). Raises OSError / ValueError for unreadable files."""
    stored = str(data["image_path"])
    expected = str(data["image_sha256"])
    if not os.path.isfile(stored):
        QMessageBox.warning(parent, "Image not found", f"The graph image was not found:\n{stored}")
        return None

    actual = file_sha256(stored)
    if actual.lower() != expected.lower():
        QMessageBox.warning(
                parent,
                "Image checksum failure",
                "The image file doesn't match the one this file was created with "
                "(its SHA-256 checksum is different; the image has been changed or replaced):\n"
                f"{stored}\n\n"
                f"checksum stored in file: {expected}\n"
                f"checksum of image file:  {actual}")
        return None

    return stored, actual, read_image_file(stored)


def load_saved_document(parent: QWidget, kind: FileKind, path: str) -> tuple[Document, QImage] | None:
    """Read a template or a .pcg graph file (kind says which) and the image it refers to.
    Returns (doc, image), or None if the file can't be used (the user has been told)."""

    def fail(detail: str) -> None:
        QMessageBox.warning(
                parent,
                "Open failed",
                f"Could not open {kind.key}:\n{path}\n\n{detail}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except OSError as exc:
        fail(f"The file could not be read: {exc}")
        return None
    except ValueError as exc:  # includes JSON syntax errors and bad UTF-8
        fail(f"The file is not valid JSON: {exc}")
        return None

    problems = validate_document(data=data, kind=kind)
    if problems:
        fail("The file is invalid:\n" + "\n".join(f"  - {p}" for p in problems))
        return None

    try:
        located = _load_referenced_image(parent=parent, data=data)
        if located is None:
            return None  # image missing or checksum failure (already reported)

        _, image_sha, img = located
        doc = Document.from_dict(data=data, kind=kind, path=path)
        doc.image_sha256 = image_sha  # the checksum as computed (lower case)
    except (OSError, ValueError) as exc:
        fail(f"The file's data could not be used: {exc}")
        return None
    except Exception as exc:  # a bug in the program, not a bad file: say where
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        fail( f"Unexpected program error: {type(exc).__name__}: {exc}\n"
              f"(in {frame.name}, line {frame.lineno})")
        return None

    return doc, img


def report_display_error(
        parent: QWidget,
        kind: FileKind,
        path: str,
        exc: Exception) -> None:
    """Tell the user about a program error (not a bad file) while showing an opened file."""
    frame = traceback.extract_tb(exc.__traceback__)[-1]
    QMessageBox.warning(
            parent,
            "Open failed",
            f"Could not open {kind.key}:\n{path}\n\n"
            f"Unexpected program error while displaying the file: {type(exc).__name__}: {exc}\n"
            f"(in {frame.name}, line {frame.lineno})")


def write_document(
        parent: QWidget,
        doc: Document,
        kind: FileKind,
        path: str) -> bool:
    """Write `doc` as a file of this kind. Returns False if it could not be written (the user
    has been told)."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc.to_dict(kind), f, indent=2)
            f.write("\n")
    except OSError as exc:
        QMessageBox.warning(parent, "Save failed", f"Could not save {kind.key}:\n{exc}")
        return False

    return True


def ask_save_path(parent: QWidget, kind: FileKind, default: str) -> str | None:
    """Ask for the name to save a file of this kind under (`default` is offered first), warning
    before replacing an existing file. Returns the path (with the extension added if it was left
    off), or None if cancelled."""
    path, _ = QFileDialog.getSaveFileName(
            parent,
            kind.save_title,
            default,
            kind.file_filter)
    if not path:
        return None

    if not path.lower().endswith(kind.ext):
        # The dialog only checked for the name as typed, so check the final name here
        path += kind.ext
        if os.path.exists(path) and not _confirm_replace(parent=parent, path=path):
            return None

    return path


def _confirm_replace(parent: QWidget, path: str) -> bool:
    answer = QMessageBox.question(
            parent,
            "Save As",
            f"{os.path.basename(path)} already exists.\nDo you want to replace it?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes
