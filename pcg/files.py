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

from . import text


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
        QMessageBox.warning(parent, text.IMPORT_FAILED_TITLE, text.IMPORT_FAILED.format(detail=exc))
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
        QMessageBox.warning(parent, text.IMAGE_NOT_FOUND_TITLE, text.IMAGE_NOT_FOUND.format(path=stored))
        return None

    actual = file_sha256(stored)
    if actual.lower() != expected.lower():
        QMessageBox.warning(
                parent,
                text.CHECKSUM_FAILURE_TITLE,
                text.CHECKSUM_FAILURE.format(
                        path=stored,
                        stored=expected,
                        actual=actual))
        return None

    return stored, actual, read_image_file(stored)


def load_saved_document(parent: QWidget, kind: FileKind, path: str) -> tuple[Document, QImage] | None:
    """Read a template or a .pcg graph file (kind says which) and the image it refers to.
    Returns (doc, image), or None if the file can't be used (the user has been told)."""

    def fail(detail: str) -> None:
        QMessageBox.warning(
                parent,
                text.OPEN_FAILED_TITLE,
                text.OPEN_FAILED.format(
                        kind=kind.key,
                        path=path,
                        detail=detail))

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except OSError as exc:
        fail(text.FILE_UNREADABLE.format(detail=exc))
        return None
    except ValueError as exc:  # includes JSON syntax errors and bad UTF-8
        fail(text.FILE_NOT_JSON.format(detail=exc))
        return None

    problems = validate_document(data=data, kind=kind)
    if problems:
        fail(text.FILE_INVALID.format(problems="\n".join(text.FILE_PROBLEM_LINE.format(problem=p) for p in problems)))
        return None

    try:
        located = _load_referenced_image(parent=parent, data=data)
        if located is None:
            return None  # image missing or checksum failure (already reported)

        _, image_sha, img = located
        doc = Document.from_dict(data=data, kind=kind, path=path)
        doc.image_sha256 = image_sha  # the checksum as computed (lower case)
    except (OSError, ValueError) as exc:
        fail(text.FILE_DATA_UNUSABLE.format(detail=exc))
        return None
    except Exception as exc:  # a bug in the program, not a bad file: say where
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        fail(
                text.PROGRAM_ERROR.format(
                        error=f"{type(exc).__name__}: {exc}",
                        function=frame.name,
                        line=frame.lineno))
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
            text.OPEN_FAILED_TITLE,
            text.OPEN_FAILED_DISPLAY.format(
                    kind=kind.key,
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
    has been told)."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc.to_dict(kind), f, indent=2)
            f.write("\n")
    except OSError as exc:
        QMessageBox.warning(parent, text.SAVE_FAILED_TITLE, text.SAVE_FAILED.format(kind=kind.key, detail=exc))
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
            text.SAVE_AS_TITLE,
            text.SAVE_REPLACE_ASK.format(name=os.path.basename(path)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes
