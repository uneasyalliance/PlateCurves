#
#  dialogs.py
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

"""Popups: number entry (plain text boxes), the help tables, and popup placement."""
import html
import math
from dataclasses import dataclass
from collections.abc import Callable, Sequence
from typing import NamedTuple

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFontDatabase, QImage, QPixmap, QTextCursor, QValidator
from PySide6.QtWidgets import (
        QApplication,
        QButtonGroup,
        QCheckBox,
        QDialog,
        QDialogButtonBox,
        QFormLayout,
        QGridLayout,
        QHBoxLayout,
        QInputDialog,
        QLabel,
        QLineEdit,
        QMessageBox,
        QPlainTextEdit,
        QRadioButton,
        QTextBrowser,
        QVBoxLayout,
        QWidget)

from .. import strings as STR
from ..core.aliases import GlobalPoint, GlobalSize
from ..core.constants import WINDOW_FRAME_HEIGHT
from ..core.geometry import popup_position, entered_number_allowed
from ..presentation.help_text import HelpHeading, HelpRow, heading_slug
from .qt_points import global_rect_of, qpoint_of
from .style import GUIDE_DARK_STYLE, GUIDE_LIGHT_STYLE, HINT_STYLE, dark_mode, warning_style


CHOICE_PICTURE_WIDTH = 640  # screen pixels: the most the picture in ask_choice takes
CHOICE_PICTURE_HEIGHT = 420
NOTE_CHARS = 60  # a popup's note wraps when a line of it is wider than this many (average) characters


class NumberField(NamedTuple):
    """One text box of a number popup."""
    label: str
    text: str  # what the box starts with ("" for an empty box)
    optional: bool = False  # an empty box is allowed and counts as 0 (a positive number is still required if entered)
    below_zero: bool = False  # (ask_optional_numbers) the number entered must be zero or below, not above zero


class NumberBox(NamedTuple):
    """A number box on screen: what it asks, and its text edit."""
    field: NumberField
    edit: QLineEdit


class OneOfField(NamedTuple):
    """One text box of ask_one_of."""
    label: str
    hint: str  # written beside the box
    usable: bool  # False: the box is always grayed out
    start: str  # what the box starts with


class OneOfBox(NamedTuple):
    """A box of ask_one_of on screen: what it asks, and its text edit."""
    field: OneOfField
    edit: QLineEdit


@dataclass
class LinkedBoxesState:
    """Which box of a popup whose boxes calculate each other (ask_one_of, the level popup) is being edited."""
    changed: int | None = None  # the box the others are calculated from (None: none edited, or changed back)
    last: int | None = None  # the box being edited now: it keeps what is entered until focus leaves it
    updating: bool = False  # True while the other boxes are being filled in (their edits are not user input)


class OneOfAnswer(NamedTuple):
    """What ask_one_of returns."""
    box: int  # which box was changed
    value: float


class ChoiceNumber(NamedTuple):
    """The number box of ask_choice: it is there only while the option `option` is chosen."""
    option: int
    label: str
    hint: str  # written beside the box (the unit)


class ChoiceAnswer(NamedTuple):
    """What ask_choice returns."""
    option: int  # the option chosen
    number: float | None  # what was entered in the number box (None if the chosen option has none)


class NumbersAnswer(NamedTuple):
    """What ask_numbers_or_extra returns."""
    numbers: list[float]  # (0 for the first box while the checkbox is ticked)
    used_extra: bool  # the extra button was used, not OK
    toggled: bool = False  # the checkbox was ticked


class NewPopup(NamedTuple):
    """The pieces of a new popup (see new_popup)."""
    dlg: QDialog
    form: QFormLayout


class Footer(NamedTuple):
    """The last rows of a popup (see add_footer)."""
    buttons: QDialogButtonBox
    warning: QLabel


class NumberValidator(QValidator):
    """Keeps a text box to numbers of at most 3 significant figures: a key that would make something else is simply
    not accepted (nothing is shown)."""

    def validate(self, text: str, pos: int) -> QValidator.State:  # type: ignore[override]
        if not entered_number_allowed(text):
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


def _note_label(note: str) -> QLabel:
    """The label for a popup's note: on one line per line of the text, unless a line is wider than NOTE_CHARS
    characters (of the font's average width): then the text wraps at that width, so a long note doesn't make the popup
    wide."""
    label = QLabel(note)
    metrics = label.fontMetrics()
    limit = NOTE_CHARS * metrics.averageCharWidth()
    if max(metrics.horizontalAdvance(line) for line in note.split("\n")) > limit:
        label.setWordWrap(True)
        label.setFixedWidth(limit)
    return label


def new_popup(parent: QWidget, title: str, note: str | None = None) -> NewPopup:
    """A popup with a form layout, holding the text `note` (above the boxes) if given: see note_label. The caller adds
    its rows, then the footer (see add_footer)."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    form = QFormLayout(dlg)
    if note is not None:
        form.addRow(_note_label(note))

    return NewPopup(dlg=dlg, form=form)


def add_footer(dlg: QDialog, form: QFormLayout, with_warning: bool) -> Footer:
    """Add the last rows of the form: the red warning label (its height is reserved, so the popup doesn't jump;
    it is left out of the form if not `with_warning`) and the OK/Cancel buttons (Cancel closes the popup)."""
    warning = QLabel("")
    warning.setWordWrap(True)
    warning.setStyleSheet(warning_style(warning))  # RI#38
    warning.setMinimumHeight(2 * warning.fontMetrics().height())
    if with_warning:
        form.addRow(warning)

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    form.addRow(buttons)
    buttons.rejected.connect(dlg.reject)
    return Footer(buttons=buttons, warning=warning)


def number_in(edit: QLineEdit) -> float | None:
    """The finite number in a text box, or None if it holds anything else."""
    try:
        value = float(edit.text().strip())
    except ValueError:
        return None

    return value if math.isfinite(value) else None


def _accepted_number(
        dlg: QDialog,
        title: str,
        label: str,
        edit: QLineEdit,
        positive: bool,
        below_zero: bool = False) -> float | None:
    """The number in a box for an OK press; if it is not a number (or not above zero when `positive`, or not zero or
    below when `below_zero`), a notice says so, the box gets the focus, and None is returned."""
    name = label.rstrip(":")
    value = number_in(edit)
    if value is None:
        problem = STR.NUMBER_REQUIRED
    elif positive and value <= 0:
        problem = STR.NUMBER_POSITIVE
    elif below_zero and value > 0:
        problem = STR.NUMBER_NOT_ABOVE_ZERO
    else:
        return value

    QMessageBox.warning(dlg, title, problem.format(name=name))
    edit.setFocus()
    edit.selectAll()
    return None


def _place_popup(dlg: QDialog, near: GlobalPoint | None, clearance: int) -> None:
    """Move a popup so that it does not cover the screen position `near` (see popup_position);
    nothing is done if `near` is None."""
    if near is None:
        return

    dlg.adjustSize()
    screen = QApplication.screenAt(qpoint_of(near)) or QApplication.primaryScreen()
    x, y = popup_position(
            point=near,
            size=GlobalSize(width=dlg.width(), height=dlg.height() + WINDOW_FRAME_HEIGHT),
            area=global_rect_of(screen.availableGeometry()),
            clearance=clearance)
    dlg.move(round(x), round(y))


def _number_boxes(form: QFormLayout, fields: list[NumberField]) -> list[NumberBox]:
    """Add one text box per field to `form`, in order."""
    boxes = []
    for field in fields:
        edit = number_edit(field.text)
        edit.setMinimumWidth(180)
        form.addRow(field.label, edit)
        boxes.append(NumberBox(field=field, edit=edit))

    return boxes


def ask_numbers(
        parent: QWidget,
        title: str,
        fields: list[NumberField],
        positive: bool = False,  # every number must be above zero
        near: GlobalPoint | None = None,  # screen position the popup keeps clear of
        clearance: int = 0,  # pixels to keep away from `near`
        check: Callable[[list[float]], str | None] | None = None,  # numbers -> warning or None
        note: str | None = None) -> list[float] | None:  # a line above the boxes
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
            check=check,
            note=note)
    if answer is None:
        return None

    return answer.numbers


def ask_numbers_or_extra(
        parent: QWidget,
        title: str,
        fields: list[NumberField],
        positive: bool = False,
        near: GlobalPoint | None = None,
        clearance: int = 0,
        check: Callable[[list[float]], str | None] | None = None,
        extra_button: str | None = None,
        note: str | None = None,
        toggle: str | None = None,
        toggled: bool = False) -> NumbersAnswer | None:
    """Like ask_numbers, with a second accepting button called `extra_button` (if given) beside OK. It is
    refused and enabled exactly like OK. If `toggle` is given it is the text of a checkbox under the boxes (ticked at
    the start if `toggled`): while it is ticked the first box is grayed out and not asked for. Returns a
    NumbersAnswer, or None if the user cancels."""

    def skipped(index: int) -> bool:
        """True for the first box while the checkbox is ticked."""
        return index == 0 and toggle_box is not None and toggle_box.isChecked()

    def box_number(index: int, box: NumberBox) -> float | None:
        """The number in one box: 0 for an empty optional box or a skipped one, None if it is not a number."""
        if skipped(index) or (box.field.optional and not box.edit.text().strip()):
            return 0.0

        return number_in(box.edit)

    def current_answer() -> list[float] | None:
        """The numbers now in the boxes (0 for an empty optional box or a skipped one), or None if any box is not a
        number."""
        values = [box_number(index=index, box=box) for index, box in enumerate(boxes)]
        if None in values:
            return None

        return [v for v in values if v is not None]

    def current_warning() -> str | None:
        values = current_answer()
        if check is None or values is None:
            return None

        if positive and any(v <= 0 for index, (v, box) in enumerate(zip(values, boxes))
                            if not box.field.optional and not skipped(index)):
            return None

        return check(values)

    def show_warning() -> None:
        problem = current_warning()
        warning.setText(problem or "")
        ok_button.setEnabled(problem is None)
        if extra is not None:
            extra.setEnabled(problem is None)

    def on_accept() -> None:
        values = []
        for index, box in enumerate(boxes):
            if skipped(index) or (box.field.optional and not box.edit.text().strip()):
                values.append(0.0)
                continue

            v = _accepted_number(
                    dlg=dlg,
                    title=title,
                    label=box.field.label,
                    edit=box.edit,
                    positive=positive)
            if v is None:
                return

            values.append(v)
        if current_warning() is not None:  # (OK is disabled then; this is for the Enter key)
            return

        result.extend(values)
        dlg.accept()

    def on_toggle() -> None:
        """The checkbox was ticked or cleared: the first box is not asked for while it is ticked."""
        assert toggle_box is not None
        boxes[0].edit.setEnabled(not toggle_box.isChecked())
        show_warning()

    def on_extra() -> None:
        used_extra[0] = True
        on_accept()
        if not result:
            used_extra[0] = False  # (the numbers were refused: the popup stays)

    dlg, form = new_popup(parent=parent, title=title, note=note)

    boxes = _number_boxes(form=form, fields=fields)
    toggle_box: QCheckBox | None = None
    if toggle is not None:
        toggle_box = QCheckBox(toggle)
        toggle_box.setChecked(toggled)
        form.addRow(toggle_box)

    buttons, warning = add_footer(dlg=dlg, form=form, with_warning=check is not None)
    buttons.accepted.connect(on_accept)
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)

    extra = None
    if extra_button is not None:
        extra = buttons.addButton(extra_button, QDialogButtonBox.ButtonRole.ActionRole)

    result: list[float] = []
    used_extra = [False]
    for box in boxes:
        box.edit.textChanged.connect(lambda _text: show_warning())
    if toggle_box is not None:
        toggle_box.toggled.connect(lambda _checked: on_toggle())
        boxes[0].edit.setEnabled(not toggled)
    show_warning()
    if extra is not None:
        extra.clicked.connect(on_extra)
    boxes[0].edit.setFocus()
    boxes[0].edit.selectAll()
    _place_popup(dlg=dlg, near=near, clearance=clearance)
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return NumbersAnswer(
                numbers=list(result),
                used_extra=used_extra[0],
                toggled=toggle_box is not None and toggle_box.isChecked())

    return None


def ask_one_of(
        parent: QWidget,
        title: str,
        note: str,  # a line above the boxes
        fields: list[OneOfField],
        check: Callable[[int, float], str | None],  # (box, number) -> warning or None
        others: Callable[[int, float], list[str]]) -> OneOfAnswer | None:  # (box, number) -> all boxes' texts
    """Modal popup with one text box per field. The boxes open with their starting texts; changing one makes it THE
    box: the others are grayed out (and come back, with their starting texts, when the box is changed back to its
    starting text or cleared; a cleared box stays empty so that something else can be entered). A box that is not
    `usable` is always grayed out. While the box holds a number that `check` accepts, the grayed boxes show what that
    number would make of them (`others` gives the texts of all the boxes). `check` returns a warning (shown in red;
    OK is refused while there is one) or None. Returns the changed box and its value, or None if the user cancels."""

    def current_answer() -> OneOfAnswer | None:
        """The changed box and its value, or None if there is none or it holds no number."""
        index = state.changed
        if index is None:
            return None

        value = number_in(boxes[index].edit)
        if value is None:
            return None

        return OneOfAnswer(box=index, value=value)

    def show_texts(texts: list[str]) -> None:
        state.updating = True
        for index, box in enumerate(boxes):
            if index not in (state.changed, state.last) and box.edit.text() != texts[index]:
                box.edit.setText(texts[index])
        state.updating = False

    def refresh() -> None:
        changed = state.changed
        for index, box in enumerate(boxes):
            box.edit.setEnabled(box.field.usable and (changed is None or changed == index))

        entry = current_answer()
        problem = None if entry is None else check(entry.box, entry.value)
        warning.setText(problem or "")
        if entry is not None and problem is None:
            show_texts(others(entry.box, entry.value))
        else:
            show_texts([box.field.start for box in boxes])
        ok_button.setEnabled(entry is not None and problem is None)

    def edited(index: int, text: str) -> None:
        if state.updating:
            return

        state.last = index  # (the box being edited keeps what is entered, whatever the others show)
        if text.strip() == boxes[index].field.start.strip() or not text.strip():
            if state.changed == index:
                state.changed = None  # (changed back, or cleared: the others come back)
        else:
            state.changed = index
        refresh()

    def on_accept() -> None:
        if ok_button.isEnabled():  # (the Enter key gets here too)
            dlg.accept()

    dlg, form = new_popup(parent=parent, title=title, note=note)
    boxes = []
    for field in fields:
        edit = number_edit(field.start)
        edit.setMinimumWidth(100)
        edit.setEnabled(field.usable)
        hint_label = QLabel(field.hint)
        hint_label.setStyleSheet(HINT_STYLE)
        row = QHBoxLayout()
        row.addWidget(edit)
        row.addWidget(hint_label)
        form.addRow(field.label, row)
        boxes.append(OneOfBox(field=field, edit=edit))
    buttons, warning = add_footer(dlg=dlg, form=form, with_warning=True)
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
    state = LinkedBoxesState()

    for number, box in enumerate(boxes):
        box.edit.textChanged.connect(lambda text, n=number: edited(index=n, text=text))
    refresh()

    buttons.accepted.connect(on_accept)
    first_usable = next((box.edit for box in boxes if box.field.usable), boxes[0].edit)
    first_usable.setFocus()
    first_usable.selectAll()
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return current_answer()

    return None


def ask_optional_numbers(
        parent: QWidget,
        title: str,
        note: str,  # a line above the boxes
        fields: list[NumberField]) -> list[float | None] | None:
    """Modal popup with one ordinary text box per (label, default_text) pair, under the line `note`. A box may be left
    empty (that value is None); any other box has to hold a number above zero (zero or below for a `below_zero` box),
    or a notice says so and the popup stays. Returns one value per box, or None if the user cancels."""

    def on_accept() -> None:
        values: list[float | None] = []
        for box in boxes:
            if not box.edit.text().strip():
                values.append(None)
                continue

            v = _accepted_number(
                    dlg=dlg,
                    title=title,
                    label=box.field.label,
                    edit=box.edit,
                    positive=not box.field.below_zero,
                    below_zero=box.field.below_zero)
            if v is None:
                return

            values.append(v)
        result.extend(values)
        dlg.accept()

    dlg, form = new_popup(parent=parent, title=title, note=note)
    boxes = _number_boxes(form=form, fields=fields)
    buttons, _ = add_footer(dlg=dlg, form=form, with_warning=False)
    result: list[float | None] = []
    buttons.accepted.connect(on_accept)
    boxes[0].edit.setFocus()
    boxes[0].edit.selectAll()
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return list(result)

    return None


def ask_text(
        parent: QWidget,
        title: str,
        prompt: str,
        text: str = "") -> str | None:
    """A popup for text of several lines. Returns it (not empty or only spaces), or None if cancelled or empty."""
    answer, accepted = QInputDialog.getMultiLineText(
            parent,
            title,
            prompt,
            text)
    if not accepted or not answer.strip():
        return None

    return answer


def ask_choice(
        parent: QWidget,
        title: str,
        note: str,
        options: list[str],
        picture: QImage | None = None,
        number: ChoiceNumber | None = None) -> ChoiceAnswer | None:
    """Modal popup with one radio button per option and none chosen at the start: OK stays refused until one is.
    `picture`, if given, is shown (scaled down to fit) under the note. `number`, if given, is a box for a positive
    number under the buttons, there only while its option is chosen (OK is refused until it holds a number).
    Returns the option chosen and the number, or None if the user cancels (the Esc key too)."""

    def current_number() -> float | None:
        value = number_in(edit)
        if value is None or value <= 0:
            return None

        return value

    def refresh(*_ignored: object) -> None:
        wanted = number is not None and group.checkedId() == number.option
        if wanted != number_row.isVisibleTo(dlg):
            number_row.setVisible(wanted)
            if wanted:
                edit.setFocus()
            dlg.adjustSize()

        ok_button.setEnabled(group.checkedId() >= 0 and (not wanted or current_number() is not None))

    dlg, form = new_popup(parent=parent, title=title, note=note)
    if picture is not None:
        shown = QLabel()
        shown.setPixmap(QPixmap.fromImage(picture).scaled(
                CHOICE_PICTURE_WIDTH,
                CHOICE_PICTURE_HEIGHT,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
        form.addRow(shown)

    group = QButtonGroup(dlg)
    buttons_by_index = []
    for index, text in enumerate(options):
        button = QRadioButton(text)
        group.addButton(button, index)
        form.addRow(button)
        buttons_by_index.append(button)

    edit = number_edit()
    number_row = QWidget()
    if number is not None:
        edit.setMinimumWidth(100)

        hint = QLabel(number.hint)
        hint.setStyleSheet(HINT_STYLE)

        row = QHBoxLayout(number_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel(number.label))
        row.addWidget(edit)
        row.addWidget(hint)
        row.addStretch(1)

        form.addRow(number_row)

    number_row.hide()
    footer = add_footer(dlg=dlg, form=form, with_warning=False)
    ok_button = footer.buttons.button(QDialogButtonBox.StandardButton.Ok)

    ok_button.setEnabled(False)
    group.idClicked.connect(refresh)
    edit.textChanged.connect(refresh)
    footer.buttons.accepted.connect(lambda: dlg.accept() if ok_button.isEnabled() else None)
    buttons_by_index[0].setFocus()
    if dlg.exec() == QDialog.DialogCode.Accepted and group.checkedId() >= 0:
        wanted = number is not None and group.checkedId() == number.option
        return ChoiceAnswer(option=group.checkedId(), number=current_number() if wanted else None)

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


def show_help_table(parent: QWidget, title: str, rows: Sequence[HelpRow | HelpHeading]) -> None:
    """A small popup with the rows in two columns; Esc (or OK) closes it."""

    dialog = QDialog(parent)
    dialog.setWindowTitle(title)

    table = QGridLayout()  # unlabeled columns: the key or mouse action, then what it does
    table.setHorizontalSpacing(24)

    for row, line in enumerate(rows):
        heading = QLabel(line.text if isinstance(line, HelpHeading) else line.action)
        heading.setTextFormat(Qt.TextFormat.PlainText)
        if isinstance(line, HelpHeading):
            font = heading.font()
            font.setBold(True)
            heading.setFont(font)
            table.addWidget(heading, row, 0, 1, 2)
            continue

        description = QLabel(line.does)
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


def show_about(parent: QWidget, title: str, text: str, link_text: str, on_link: Callable[[], None]) -> None:
    """The About window: the text, then a link (`link_text`) that calls `on_link`. It does not block the program, so
    what the link opens can be used while it is still showing; Esc (or Close) closes it."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setMinimumWidth(360)

    link = QLabel()
    link.setTextFormat(Qt.TextFormat.RichText)
    link.setText(STR.ABOUT_LINK_HTML.format(text=html.escape(link_text)))
    link.linkActivated.connect(lambda _link: on_link())

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.rejected.connect(dialog.close)

    layout = QVBoxLayout(dialog)
    layout.addWidget(label)
    layout.addWidget(link)
    layout.addWidget(buttons)
    dialog.show()


def show_text(parent: QWidget, title: str, text: str) -> None:
    """A window with read-only plain text in a fixed-width font (it does not block the program); Esc (or Close)
    closes it."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

    view = QPlainTextEdit()
    view.setReadOnly(True)
    view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
    view.setPlainText(text)
    view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.rejected.connect(dialog.close)

    layout = QVBoxLayout(dialog)
    layout.addWidget(view)
    layout.addWidget(buttons)
    dialog.resize(view.fontMetrics().averageCharWidth() * 90, 520)
    dialog.show()


def _scroll_to_heading(view: QTextBrowser, slug: str) -> None:
    """Scroll `view` (Markdown text) so that the heading called `slug` (see `heading_slug`) is at its top; nothing
    happens if there is no such heading."""
    block = view.document().begin()
    while block.isValid():
        if block.blockFormat().headingLevel() > 0 and heading_slug(block.text()) == slug:
            cursor = QTextCursor(block)
            view.setTextCursor(cursor)
            view.verticalScrollBar().setValue(view.verticalScrollBar().value() + view.cursorRect(cursor).top())
            return

        block = block.next()


def _follow_link(view: QTextBrowser, url: QUrl) -> None:
    """A link in `view` was clicked: one to the web opens in the browser, one to a heading of the text (`#name`)
    scrolls to it."""
    if url.scheme():
        QDesktopServices.openUrl(url)
        return

    _scroll_to_heading(view=view, slug=url.fragment())


def show_markdown(parent: QWidget, title: str, text: str) -> None:
    """A window with Markdown text shown formatted (headings, lists, links...), not modal; Esc (or Close) closes it.
    A link to the web opens in the browser, one to a heading (`#name`) scrolls to it. It is dark text on a pale
    blue-gray, or white on black when the system is in dark mode (see `style.GUIDE_*_STYLE`)."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

    view = QTextBrowser()
    view.setOpenLinks(False)
    view.anchorClicked.connect(lambda url: _follow_link(view=view, url=url))
    view.setStyleSheet(GUIDE_DARK_STYLE if dark_mode(view) else GUIDE_LIGHT_STYLE)
    view.setMarkdown(text)

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.rejected.connect(dialog.close)

    layout = QVBoxLayout(dialog)
    layout.addWidget(view)
    layout.addWidget(buttons)
    dialog.resize(view.fontMetrics().averageCharWidth() * 90, 560)
    dialog.show()
