"""The info icon of the data readout: a small circled "i" beside a calculated value. Clicking it opens a small popup
that explains the value (what it is, its formula, and the formula with the graph's numbers in it); the popup closes
when the user clicks anywhere else."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPaintEvent, QPalette, QPen
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QVBoxLayout, QWidget

ICON_SIZE = 14  # pixels across
ICON_COLOR = QColor(170, 170, 170)  # light gray (its own value; the power curve happens to be the same gray)
ICON_LINE_WIDTH = 1.2
POPUP_WIDTH = 300  # pixels: the width of the explanation's text
POPUP_MARGIN = 8
POPUP_BACKGROUND = QColor(255, 253, 244)
POPUP_GAP = 3  # pixels between the icon and the popup


class InfoPopup(QFrame):
    """The explanation: the name of the value in bold, then the text. It is a popup window, so a click outside closes
    it."""

    def __init__(self, parent: QWidget, name: str, text: str) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setFrameShape(QFrame.Shape.Box)
        palette = QPalette(self.palette())
        palette.setColor(QPalette.ColorRole.Window, POPUP_BACKGROUND)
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
        self.name, self.text = name, text
        self._popup: InfoPopup | None = None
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

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.show_explanation()

    def show_explanation(self) -> None:
        """Open the popup with the explanation."""
        self._popup = InfoPopup(self, self.name, self.text)
        self._popup.show_beside(self)
