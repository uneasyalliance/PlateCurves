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


def new_popup(parent: QWidget, title: str, note: str | None = None) -> tuple[QDialog, QFormLayout]:
    """A popup with a form layout, holding the line `note` (above the boxes) if given. The caller adds its rows,
    then the footer (see add_footer)."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    form = QFormLayout(dlg)
    if note is not None:
        form.addRow(QLabel(note))

    return dlg, form


def add_footer(dlg: QDialog, form: QFormLayout, with_warning: bool) -> tuple[QDialogButtonBox, QLabel]:
    """Add the last rows of the form: the red warning label (its height is reserved, so the popup doesn't jump;
    it is left out of the form if not `with_warning`) and the OK/Cancel buttons (Cancel closes the popup)."""
    warning = QLabel("")
    warning.setWordWrap(True)
    warning.setStyleSheet("color: #b00020;")
    warning.setMinimumHeight(2 * warning.fontMetrics().height())
    if with_warning:
        form.addRow(warning)

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    form.addRow(buttons)
    buttons.rejected.connect(dlg.reject)
    return buttons, warning


def number_in(edit: QLineEdit) -> float | None:
    """The finite number in a text box, or None if it holds anything else."""
    try:
        value = float(edit.text().strip())
    except ValueError:
        return None

    return value if math.isfinite(value) else None


def accepted_number(dlg: QDialog, title: str, label: str, edit: QLineEdit, positive: bool) -> float | None:
    """The number in a box for an OK press; if it is not a number (or not above zero when `positive`), a notice
    says so, the box gets the focus, and None is returned."""
    name = label.rstrip(":")
    value = number_in(edit)
    if value is None:
        problem = STR.NUMBER_REQUIRED
    elif positive and value <= 0:
        problem = STR.NUMBER_POSITIVE
    else:
        return value

    QMessageBox.warning(dlg, title, problem.format(name=name))
    edit.setFocus()
    edit.selectAll()
    return None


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
    dlg, form = new_popup(parent=parent, title=title)
    edits = []
    for label, default in fields:
        edit = number_edit(default)
        edit.setMinimumWidth(180)
        form.addRow(label, edit)
        edits.append(edit)
    buttons, warning = add_footer(dlg=dlg, form=form, with_warning=check is not None)
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
    extra = None
    if extra_button is not None:
        extra = buttons.addButton(extra_button, QDialogButtonBox.ButtonRole.ActionRole)

    def typed_numbers() -> list[float] | None:
        """The numbers now in the boxes, or None if any box is not a number."""
        values = [number_in(edit) for edit in edits]
        return None if None in values else [v for v in values if v is not None]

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
            v = accepted_number(dlg=dlg, title=title, label=label, edit=edit, positive=positive)
            if v is None:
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
        fields: list[tuple[str, str, bool, str]],  # (label, hint beside the box, usable, starting text) of each box
        check: Callable[[int, float], str | None],  # (box, number) -> warning or None
        others: Callable[[int, float], list[str]]) -> tuple[int, float] | None:  # (box, number) -> all boxes' texts
    """Modal popup with one text box per field. The boxes open with their starting texts; changing one makes it THE
    box: the others are grayed out (and come back, with their starting texts, when the box is changed back to its
    starting text or cleared; a cleared box stays empty so that something else can be typed). A box that is not
    `usable` is always grayed out. While the box holds a number that `check` accepts, the grayed boxes show what that
    number would make of them (`others` gives the texts of all the boxes). `check` returns a warning (shown in red;
    OK is refused while there is one) or None. Returns (box number, value), or None if the user cancels."""
    dlg, form = new_popup(parent=parent, title=title, note=note)
    edits = []
    for label, hint, usable, start in fields:
        edit = number_edit(start)
        edit.setMinimumWidth(100)
        edit.setEnabled(usable)
        hint_label = QLabel(hint)
        hint_label.setStyleSheet(HINT_STYLE)
        row = QHBoxLayout()
        row.addWidget(edit)
        row.addWidget(hint_label)
        form.addRow(label, row)
        edits.append(edit)
    buttons, warning = add_footer(dlg=dlg, form=form, with_warning=True)
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
    state: dict[str, int | bool | None] = {"changed": None, "last": None, "updating": False}

    def typed() -> tuple[int, float] | None:
        """(box number, value) of the changed box, or None if there is none or it holds no number."""
        index = state["changed"]
        if not isinstance(index, int):
            return None

        value = number_in(edits[index])
        return None if value is None else (index, value)

    def show_texts(texts: list[str]) -> None:
        state["updating"] = True
        for index, edit in enumerate(edits):
            if index not in (state["changed"], state["last"]) and edit.text() != texts[index]:
                edit.setText(texts[index])
        state["updating"] = False

    def refresh() -> None:
        changed = state["changed"]
        for index, edit in enumerate(edits):
            edit.setEnabled(fields[index][2] and (changed is None or changed == index))

        entry = typed()
        problem = None if entry is None else check(entry[0], entry[1])
        warning.setText(problem or "")
        if entry is not None and problem is None:
            show_texts(others(entry[0], entry[1]))
        else:
            show_texts([start for _, _, _, start in fields])
        ok_button.setEnabled(entry is not None and problem is None)

    def edited(index: int, text: str) -> None:
        if state["updating"]:
            return

        state["last"] = index  # (the box being typed in keeps what is typed, whatever the others show)
        if text.strip() == fields[index][3].strip() or not text.strip():
            if state["changed"] == index:
                state["changed"] = None  # (changed back, or cleared: the others come back)
        else:
            state["changed"] = index
        refresh()

    for number, edit in enumerate(edits):
        edit.textChanged.connect(lambda text, n=number: edited(n, text))
    refresh()

    def on_accept() -> None:
        if ok_button.isEnabled():  # (the Enter key gets here too)
            dlg.accept()

    buttons.accepted.connect(on_accept)
    first_usable = next((edit for edit, field in zip(edits, fields) if field[2]), edits[0])
    first_usable.setFocus()
    first_usable.selectAll()
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return typed()

    return None


def ask_optional_numbers(
        parent: QWidget,
        title: str,
        note: str,  # a line above the boxes
        fields: list[tuple[str, str]]) -> list[float | None] | None:  # (label, default text) of each box
    """Modal popup with one ordinary text box per (label, default_text) pair, under the line `note`. A box may be left
    empty (that value is None); any other box has to hold a number above zero, or a notice says so and the popup
    stays. Returns one value per box, or None if the user cancels."""
    dlg, form = new_popup(parent=parent, title=title, note=note)
    edits = []
    for label, default in fields:
        edit = number_edit(default)
        edit.setMinimumWidth(180)
        form.addRow(label, edit)
        edits.append(edit)
    buttons, _ = add_footer(dlg=dlg, form=form, with_warning=False)
    result: list[float | None] = []

    def on_accept() -> None:
        values: list[float | None] = []
        for (label, _), edit in zip(fields, edits):
            if not edit.text().strip():
                values.append(None)
                continue

            v = accepted_number(dlg=dlg, title=title, label=label, edit=edit, positive=True)
            if v is None:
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
