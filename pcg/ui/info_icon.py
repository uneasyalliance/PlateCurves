#
#  info_icon.py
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

"""The info icon of the data readout: a small circled "i" beside a calculated value. Resting the pointer on it for a
moment (HOVER_DELAY_MS) shows a small note with the explanation of the value (what it is, its formula, and the formula
with the graph's numbers in it) in the place the popup has when the icon is clicked (below the icon, or above it if
there is no room); it goes when the pointer leaves the icon. Clicking the icon opens the same explanation in a popup
that stays until the user clicks anywhere else."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import (
        QColor,
        QEnterEvent,
        QFont,
        QHideEvent,
        QMouseEvent,
        QPainter,
        QPaintEvent,
        QPalette,
        QPen)
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QVBoxLayout, QWidget

ICON_SIZE = 14  # pixels across
ICON_COLOR = QColor(170, 170, 170)  # light gray (its own value; the power curve happens to be the same gray)
ICON_LINE_WIDTH = 1.2
POPUP_WIDTH = 300  # pixels: the width of the explanation's text
POPUP_MARGIN = 8
POPUP_BACKGROUND = QColor(255, 253, 244)
POPUP_TEXT = QColor(34, 34, 34)  # RI#26: set with the background, so the text is dark in dark mode too
POPUP_GAP = 3  # pixels between the icon and the popup
HOVER_DELAY_MS = 400  # how long the pointer rests on the icon before the note shows


class InfoPopup(QFrame):
    """The explanation: the name of the value in bold, then the text. Opened by a click it is a popup window, so a
    click outside closes it; shown by hovering it is a tooltip window (no focus, the pointer passes through it)."""

    def __init__(self, parent: QWidget, name: str, text: str, hover: bool = False) -> None:
        super().__init__(parent, Qt.WindowType.ToolTip if hover else Qt.WindowType.Popup)
        if hover:
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFrameShape(QFrame.Shape.Box)
        palette = QPalette(self.palette())
        palette.setColor(QPalette.ColorRole.Window, POPUP_BACKGROUND)
        palette.setColor(QPalette.ColorRole.WindowText, POPUP_TEXT)  # RI#26
        self.setPalette(palette)
        self.setAutoFillBackground(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(
                POPUP_MARGIN,
                POPUP_MARGIN,
                POPUP_MARGIN,
                POPUP_MARGIN)
        heading = QLabel(name)
        bold = QFont(heading.font())
        bold.setBold(True)
        heading.setFont(bold)
        body = QLabel(text)
        for label in (heading, body):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setFixedWidth(POPUP_WIDTH)
            layout.addWidget(label)

        self.adjustSize()

    def show_beside(self, icon: QWidget) -> None:
        """Show the popup below `icon`, its right edge under the icon's (the icon is at the edge of the window), or
        above it if there is no room below; always inside the screen."""
        corner = icon.mapToGlobal(QPoint(icon.width(), icon.height()))
        top = icon.mapToGlobal(QPoint(0, 0))
        screen = QApplication.screenAt(corner) or QApplication.primaryScreen()
        assert screen is not None  # RI#26: there is a screen while a window is shown
        area = screen.availableGeometry()
        x = max(area.left(), min(corner.x() - self.width(), area.right() - self.width()))
        y = corner.y() + POPUP_GAP
        if y + self.height() > area.bottom():
            y = top.y() - POPUP_GAP - self.height()

        self.move(x, max(area.top(), y))
        self.show()


class InfoIcon(QWidget):
    """A circled "i" that opens the explanation `text` of the value called `name`."""

    def __init__(self, name: str, text: str) -> None:
        super().__init__()
        self._name, self.text = name, text
        self._popup: InfoPopup | None = None  # the one opened by a click
        self._note: InfoPopup | None = None  # the one shown by hovering
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(HOVER_DELAY_MS)
        self._hover_timer.timeout.connect(self._show_note)
        self.setFixedSize(ICON_SIZE, ICON_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the keyboard stays with the graph view

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(ICON_COLOR)
        pen.setWidthF(ICON_LINE_WIDTH)
        painter.setPen(pen)
        inset = ICON_LINE_WIDTH
        rect = QRectF(
                inset,
                inset,
                self.width() - 2 * inset,
                self.height() - 2 * inset)
        painter.drawEllipse(rect)
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(round(self.height() * 0.7))
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "i")
        painter.end()

    def enterEvent(self, event: QEnterEvent) -> None:
        self._hover_timer.start()  # (the note shows if the pointer stays)
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hide_note()
        super().leaveEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:
        self._hide_note()
        self._close_popup()  # RI#26: the explanation of an icon that is no longer shown goes too
        super().hideEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._hide_note()
            self._show_explanation()

    def _show_note(self) -> None:
        """Show the explanation as a note where the click popup would be (not while the click popup is open)."""
        if self._popup is not None and self._popup.isVisible():
            return

        self._hide_note()
        self._note = InfoPopup(self, self._name, self.text, hover=True)
        self._note.show_beside(self)

    def _hide_note(self) -> None:
        """Close the note, and cancel it if it has not shown yet."""
        self._hover_timer.stop()
        if self._note is not None:
            self._note.close()
            self._note.deleteLater()
            self._note = None

    def _close_popup(self) -> None:
        """RI#26: close the popup opened by a click, if there is one, and let Qt delete it."""
        if self._popup is not None:
            self._popup.close()
            self._popup.deleteLater()
            self._popup = None

    def _show_explanation(self) -> None:
        """Open the popup with the explanation (the one opened before is closed first, RI#26)."""
        self._close_popup()
        self._popup = InfoPopup(self, self._name, self.text)
        self._popup.show_beside(self)
