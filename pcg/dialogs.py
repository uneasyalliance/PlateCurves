"""Popups: number entry (plain text boxes), the help tables, and popup placement."""
import math
from collections.abc import Callable, Sequence

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import (
        QApplication,
        QDialog,
        QDialogButtonBox,
        QFormLayout,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QMessageBox,
        QVBoxLayout,
        QWidget)

from . import STR
from .constants import WINDOW_FRAME_HEIGHT
from .geometry import popup_position, typed_number_allowed
from .style import HINT_STYLE


class NumberValidator(QValidator):
    """Keeps a text box to numbers of at most 3 significant figures: a key that would make something else is simply
    not accepted (nothing is shown)."""

    def validate(self, text: str, pos: int) -> QValidator.State:  # type: ignore[override]
        if not typed_number_allowed(text):
            return QValidator.State.Invalid

        try:
            float(text)
        except ValueError:
            return QValidator.State.Intermediate  # (a sign or a point alone: more is to come)

        return QValidator.State.Acceptable


def number_edit(default: str = "") -> QLineEdit:
    """A text box for a number (see NumberValidator)."""
    edit = QLineEdit(default)
    edit.setValidator(NumberValidator(edit))
    return edit


def place_popup(dlg: QDialog, near: QPoint | None, clearance: int) -> None:
    """Move a popup so that it does not cover the screen position `near` (see popup_position);
    nothing is done if `near` is None."""
    if near is None:
        return

    dlg.adjustSize()
    screen = QApplication.screenAt(near) or QApplication.primaryScreen()
    area = screen.availableGeometry()
    x, y = popup_position(
            point=(near.x(), near.y()),
            size=(dlg.width(), dlg.height() + WINDOW_FRAME_HEIGHT),
            area=(area.left(),
                  area.top(),
                  area.right(),
                  area.bottom()),
            clearance=clearance)
    dlg.move(round(x), round(y))


def ask_numbers(
        parent: QWidget,
        title: str,
        fields: list[tuple[str, str]],  # (label, default text) of each box
        positive: bool = False,  # every number must be above zero
        near: QPoint | None = None,  # screen position the popup keeps clear of
        clearance: int = 0,  # pixels to keep away from `near`
        check: Callable[[list[float]], str | None] | None = None) -> list[float] | None:  # numbers -> warning or None
    """Modal popup with one ordinary text box per (label, default_text) pair.

    Returns a list of floats (one per field), or None if the user cancels.
    An empty default_text gives an empty box.
    If `near` (a screen position) is given, the popup is placed above and to the right of it,
    `clearance` pixels away, so it does not cover that spot.
    `check`, if given, is called with the list of numbers whenever the boxes hold valid numbers and
    returns a warning (text) or None. The warning is shown in the popup and OK is refused while there
    is one.
    """
    answer = ask_numbers_or_extra(
            parent=parent,
            title=title,
            fields=fields,
            positive=positive,
            near=near,
            clearance=clearance,
            check=check)
    return None if answer is None else answer[0]


def ask_numbers_or_extra(
        parent: QWidget,
        title: str,
        fields: list[tuple[str, str]],
        positive: bool = False,
        near: QPoint | None = None,
        clearance: int = 0,
        check: Callable[[list[float]], str | None] | None = None,
        extra_button: str | None = None) -> tuple[list[float], bool] | None:
    """Like ask_numbers, with a second accepting button called `extra_button` (if given) beside OK. It is
    refused and enabled exactly like OK. Returns (numbers, True if the extra button was used), or None if the user
    cancels."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    form = QFormLayout(dlg)
    edits = []
    for label, default in fields:
        edit = number_edit(default)
        edit.setMinimumWidth(180)
        form.addRow(label, edit)
        edits.append(edit)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    warning = QLabel("")
    warning.setWordWrap(True)
    warning.setStyleSheet("color: #b00020;")
    warning.setMinimumHeight(2 * warning.fontMetrics().height())  # room kept, so the popup doesn't jump
    if check is not None:
        form.addRow(warning)
    form.addRow(buttons)
    buttons.rejected.connect(dlg.reject)
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
    extra = None
    if extra_button is not None:
        extra = buttons.addButton(extra_button, QDialogButtonBox.ButtonRole.ActionRole)

    def typed_numbers() -> list[float] | None:
        """The numbers now in the boxes, or None if any box is not a number."""
        try:
            values = [float(edit.text().strip()) for edit in edits]
        except ValueError:
            return None

        return values if all(math.isfinite(v) for v in values) else None

    def current_warning() -> str | None:
        values = typed_numbers()
        if check is None or values is None or (positive and min(values) <= 0):
            return None

        return check(values)

    def show_warning() -> None:
        problem = current_warning()
        warning.setText(problem or "")
        ok_button.setEnabled(problem is None)
        if extra is not None:
            extra.setEnabled(problem is None)

    for edit in edits:
        edit.textChanged.connect(lambda _text: show_warning())
    show_warning()

    result: list[float] = []
    used_extra = [False]

    def on_accept() -> None:
        values = []
        for (label, _), edit in zip(fields, edits):
            name = label.rstrip(":")
            try:
                v = float(edit.text().strip())
                if not math.isfinite(v):
                    raise ValueError
            except ValueError:
                QMessageBox.warning(dlg, title, STR.NUMBER_REQUIRED.format(name=name))
                edit.setFocus()
                edit.selectAll()
                return

            if positive and v <= 0:
                QMessageBox.warning(dlg, title, STR.NUMBER_POSITIVE.format(name=name))
                edit.setFocus()
                edit.selectAll()
                return

            values.append(v)
        if current_warning() is not None:  # (OK is disabled then; this is for the Enter key)
            return

        result.extend(values)
        dlg.accept()

    buttons.accepted.connect(on_accept)
    if extra is not None:
        def on_extra() -> None:
            used_extra[0] = True
            on_accept()
            if not result:
                used_extra[0] = False  # (the numbers were refused: the popup stays)

        extra.clicked.connect(on_extra)
    edits[0].setFocus()
    edits[0].selectAll()
    place_popup(dlg=dlg, near=near, clearance=clearance)
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return list(result), used_extra[0]

    return None


def ask_one_of(
        parent: QWidget,
        title: str,
        note: str,  # a line above the boxes
        fields: list[tuple[str, str, bool]],  # (label, hint beside the box, usable) of each box
        check: Callable[[int, float], str | None]) -> tuple[int, float] | None:  # (box, number) -> warning or None
    """Modal popup with one text box per field, of which exactly one is filled in. While one box has text the others
    are grayed out (and come back when it is cleared); a box that is not `usable` is always grayed out. `check` is
    called with the box number and its value whenever the box holds a number, and returns a warning (shown in red; OK
    is refused while there is one) or None. Returns (box number, value), or None if the user cancels."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    form = QFormLayout(dlg)
    form.addRow(QLabel(note))
    edits = []
    for label, hint, usable in fields:
        edit = number_edit()
        edit.setMinimumWidth(100)
        edit.setEnabled(usable)
        hint_label = QLabel(hint)
        hint_label.setStyleSheet(HINT_STYLE)
        row = QHBoxLayout()
        row.addWidget(edit)
        row.addWidget(hint_label)
        form.addRow(label, row)
        edits.append(edit)
    warning = QLabel("")
    warning.setWordWrap(True)
    warning.setStyleSheet("color: #b00020;")
    warning.setMinimumHeight(2 * warning.fontMetrics().height())  # room kept, so the popup doesn't jump
    form.addRow(warning)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    form.addRow(buttons)
    buttons.rejected.connect(dlg.reject)
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)

    def entry() -> tuple[int, float] | None:
        """(box number, value) of the filled-in box, or None if no box holds a number."""
        for index, edit in enumerate(edits):
            text = edit.text().strip()
            if not text:
                continue

            try:
                value = float(text)
            except ValueError:
                return None

            return (index, value) if math.isfinite(value) else None

        return None

    def refresh() -> None:
        filled = [index for index, edit in enumerate(edits) if edit.text().strip()]
        for index, edit in enumerate(edits):
            edit.setEnabled(fields[index][2] and (not filled or filled[0] == index))

        typed = entry()
        problem = None if typed is None else check(typed[0], typed[1])
        warning.setText(problem or "")
        ok_button.setEnabled(typed is not None and problem is None)

    for edit in edits:
        edit.textChanged.connect(lambda _text: refresh())
    refresh()

    def on_accept() -> None:
        if ok_button.isEnabled():  # (the Enter key gets here too)
            dlg.accept()

    buttons.accepted.connect(on_accept)
    first_usable = next((edit for edit, field in zip(edits, fields) if field[2]), edits[0])
    first_usable.setFocus()
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return entry()

    return None


def ask_optional_numbers(
        parent: QWidget,
        title: str,
        note: str,  # a line above the boxes
        fields: list[tuple[str, str]]) -> list[float | None] | None:  # (label, default text) of each box
    """Modal popup with one ordinary text box per (label, default_text) pair, under the line `note`. A box may be left
    empty (that value is None); any other box has to hold a number above zero, or a notice says so and the popup
    stays. Returns one value per box, or None if the user cancels."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    form = QFormLayout(dlg)
    form.addRow(QLabel(note))
    edits = []
    for label, default in fields:
        edit = number_edit(default)
        edit.setMinimumWidth(180)
        form.addRow(label, edit)
        edits.append(edit)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    form.addRow(buttons)
    buttons.rejected.connect(dlg.reject)
    result: list[float | None] = []

    def on_accept() -> None:
        values: list[float | None] = []
        for (label, _), edit in zip(fields, edits):
            name = label.rstrip(":")
            text = edit.text().strip()
            if not text:
                values.append(None)
                continue

            try:
                v = float(text)
                if not math.isfinite(v):
                    raise ValueError
            except ValueError:
                QMessageBox.warning(dlg, title, STR.NUMBER_REQUIRED.format(name=name))
                edit.setFocus()
                edit.selectAll()
                return

            if v <= 0:
                QMessageBox.warning(dlg, title, STR.NUMBER_POSITIVE.format(name=name))
                edit.setFocus()
                edit.selectAll()
                return

            values.append(v)
        result.extend(values)
        dlg.accept()

    buttons.accepted.connect(on_accept)
    edits[0].setFocus()
    edits[0].selectAll()
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return list(result)

    return None


def show_notice(parent: QWidget, title: str, message: str) -> None:
    """A warning popup with an OK button (the user has to dismiss it)."""
    box = QMessageBox(
            QMessageBox.Icon.Warning,
            title,
            message,
            QMessageBox.StandardButton.Ok,
            parent)
    box.exec()


def ask_anyway(
        parent: QWidget,
        title: str,
        message: str,
        anyway: str,
        keep: str) -> bool:
    """A warning with two buttons: `anyway` (returns True) and `keep` (returns False; it is the default, and Esc or
    closing the window also mean it)."""
    box = QMessageBox(
            QMessageBox.Icon.Warning,
            title,
            message,
            QMessageBox.StandardButton.NoButton,
            parent)
    anyway_button = box.addButton(anyway, QMessageBox.ButtonRole.AcceptRole)
    keep_button = box.addButton(keep, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(keep_button)
    box.setEscapeButton(keep_button)
    box.exec()
    return box.clickedButton() is anyway_button


def show_help_table(parent: QWidget, title: str, rows: Sequence[tuple[str, str | None]]) -> None:
    """A small popup with the rows in two columns; Esc (or OK) closes it."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    table = QGridLayout()  # unlabeled columns: the key or mouse action, then what it does
    table.setHorizontalSpacing(24)
    for row, (action, descr_text) in enumerate(rows):
        heading = QLabel(action)
        heading.setTextFormat(Qt.TextFormat.PlainText)
        if descr_text is None:  # a heading line
            font = heading.font()
            font.setBold(True)
            heading.setFont(font)
            table.addWidget(
                    heading,
                    row,
                    0,
                    1,
                    2)
            continue
        description = QLabel(descr_text)
        description.setTextFormat(Qt.TextFormat.PlainText)
        table.addWidget(heading, row, 0)
        table.addWidget(description, row, 1)
    table.setColumnStretch(1, 1)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
    buttons.accepted.connect(dialog.accept)
    layout = QVBoxLayout(dialog)
    layout.addLayout(table)
    layout.addWidget(buttons)
    dialog.exec()
