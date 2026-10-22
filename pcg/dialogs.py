"""Popups: number entry (plain text boxes), the help tables, and popup placement."""
import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from .constants import WINDOW_FRAME_HEIGHT
from .geometry import popup_position


def place_popup(dlg, near, clearance):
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
        area=(area.left(), area.top(), area.right(), area.bottom()),
        clearance=clearance,
    )
    dlg.move(x, y)


def ask_numbers(parent, title, fields, positive=False, near=None, clearance=0):
    """Modal popup with one ordinary text box per (label, default_text) pair.

    Returns a list of floats (one per field), or None if the user cancels.
    An empty default_text gives an empty box.
    If `near` (a screen position) is given, the popup is placed above and to the right of it,
    `clearance` pixels away, so it does not cover that spot.
    """
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    form = QFormLayout(dlg)
    edits = []
    for label, default in fields:
        edit = QLineEdit(default)
        edit.setMinimumWidth(180)
        form.addRow(label, edit)
        edits.append(edit)
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    form.addRow(buttons)
    buttons.rejected.connect(dlg.reject)

    result = []

    def on_accept():
        values = []
        for (label, _), edit in zip(fields, edits):
            name = label.rstrip(":")
            try:
                v = float(edit.text().strip())
                if not math.isfinite(v):
                    raise ValueError
            except ValueError:
                QMessageBox.warning(dlg, title, f"Please enter a decimal number for {name}.")
                edit.setFocus()
                edit.selectAll()
                return
            if positive and v <= 0:
                QMessageBox.warning(dlg, title, f"{name} must be greater than zero.")
                edit.setFocus()
                edit.selectAll()
                return
            values.append(v)
        result.extend(values)
        dlg.accept()

    buttons.accepted.connect(on_accept)
    edits[0].setFocus()
    edits[0].selectAll()
    place_popup(dlg=dlg, near=near, clearance=clearance)
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return list(result)
    return None


def show_help_table(parent, title, rows):
    """A small popup with the rows in two columns; Esc (or OK) closes it."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    table = QGridLayout()  # unlabeled columns: the key or mouse action, then what it does
    table.setHorizontalSpacing(24)
    for row, (action, text) in enumerate(rows):
        heading = QLabel(action)
        heading.setTextFormat(Qt.TextFormat.PlainText)
        if text is None:  # a heading line
            font = heading.font()
            font.setBold(True)
            heading.setFont(font)
            table.addWidget(heading, row, 0, 1, 2)
            continue
        description = QLabel(text)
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
