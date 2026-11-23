"""The popup for the distortion test level: a sine wave's level at the input or output, as a peak or an RMS value."""
from collections.abc import Callable
from typing import NamedTuple

from PySide6.QtWidgets import (
        QButtonGroup,
        QDialog,
        QDialogButtonBox,
        QHBoxLayout,
        QLabel,
        QRadioButton,
        QWidget)

from .. import strings as STR
from ..core.signal_level import LevelKind, LevelSide, SignalLevel
from .dialogs import add_footer, new_popup, number_edit, number_in
from .style import WARNING_STYLE


class LevelAnswer(NamedTuple):
    """What ask_signal_level returns."""
    level: SignalLevel | None  # None: "Remove level" was chosen


def _radio_row(group: QButtonGroup, texts: list[str]) -> QHBoxLayout:
    """A row of radio buttons (the first is chosen), numbered from 0 in `group`."""
    row = QHBoxLayout()
    for index, text in enumerate(texts):
        button = QRadioButton(text)
        group.addButton(button, index)
        row.addWidget(button)
    group.button(0).setChecked(True)
    return row


def ask_signal_level(
        parent: QWidget,
        title: str,
        note: str,
        start: SignalLevel | None,
        describe: Callable[[SignalLevel], tuple[str, bool]]) -> LevelAnswer | None:
    """Modal popup: where the level is given (input or output), what it is (peak or RMS) and a number box, which start
    as `start` (None: an empty box, Output and Peak). `describe(level)` gives the text shown under the box (what the
    level comes to at the input and the output, or a warning about it) and whether that is a warning (shown in red;
    the level can be set anyway). OK is refused only while the box holds no number above zero. If there is a `start`,
    a second button "Remove level" accepts with no level. Returns None if the user cancels."""

    def level() -> SignalLevel | None:
        """The level the popup now holds, or None if the box holds no number above zero."""
        value = number_in(edit)
        if value is None or value <= 0:
            return None

        return SignalLevel(
                side=LevelSide.INPUT if side_group.checkedId() == 0 else LevelSide.OUTPUT,
                kind=LevelKind.PEAK if kind_group.checkedId() == 0 else LevelKind.RMS,
                value=value)

    def refresh(*_ignored: object) -> None:
        entered = level()
        text, warned = ("", False) if entered is None else describe(entered)
        shown.setText(text)
        shown.setStyleSheet(WARNING_STYLE if warned else "")
        ok_button.setEnabled(entered is not None)

    def on_accept() -> None:
        entered = level()
        if ok_button.isEnabled() and entered is not None:  # (the Enter key gets here too)
            answers.append(LevelAnswer(level=entered))
            dlg.accept()

    def on_remove() -> None:
        answers.append(LevelAnswer(level=None))
        dlg.accept()

    dlg, form = new_popup(parent=parent, title=title, note=note)
    side_group = QButtonGroup(dlg)
    form.addRow(_radio_row(side_group, [STR.DIST_SIDE_INPUT, STR.DIST_SIDE_OUTPUT]))
    kind_group = QButtonGroup(dlg)
    form.addRow(_radio_row(kind_group, [STR.DIST_KIND_PEAK, STR.DIST_KIND_RMS]))
    edit = number_edit("" if start is None else STR.significant(start.value))
    edit.setMinimumWidth(120)
    form.addRow(STR.DIST_LEVEL_FIELD.format(unit=STR.UNIT_VOLT), edit)
    shown = QLabel("")
    shown.setWordWrap(True)
    shown.setMinimumHeight(3 * shown.fontMetrics().height())
    form.addRow(shown)
    buttons, _warning = add_footer(dlg=dlg, form=form, with_warning=False)
    ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
    remove_button = None
    if start is not None:
        remove_button = buttons.addButton(STR.DIST_REMOVE_BUTTON, QDialogButtonBox.ButtonRole.ActionRole)

    answers: list[LevelAnswer] = []
    side_group.button(0 if start is not None and start.side is LevelSide.INPUT else 1).setChecked(True)
    kind_group.button(0 if start is None or start.kind is LevelKind.PEAK else 1).setChecked(True)
    side_group.idClicked.connect(refresh)
    kind_group.idClicked.connect(refresh)
    edit.textChanged.connect(refresh)
    buttons.accepted.connect(on_accept)
    if remove_button is not None:
        remove_button.clicked.connect(on_remove)
    refresh()
    edit.setFocus()
    edit.selectAll()
    if dlg.exec() == QDialog.DialogCode.Accepted and answers:
        return answers[0]

    return None
