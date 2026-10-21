"""
Plate Curve Grapher
===================
Import an image of a device's characteristic graph, calibrate its axes
(Plate Volts on X, Plate milliamps on Y), overlay a maximum-power-dissipation
curve, and save everything as a re-usable template. A DC load line can then be
drawn and saved as a load line graph (.pcg).

States: Empty -> TemplateEdit (graphics file opened) -> LoadLineEdit (draw a load line);
        a template or .pcg file opened from Empty goes straight to LoadLineEdit.
        The "Template" and "Load Line" menus are absent in Empty; "Template" is also
        absent in LoadLineEdit.

Requires:  pip install PySide6
Run:       python plate_curve_grapher.py

Mouse and keyboard: see the Help menu (the text depends on the platform it is run on).
"""
import hashlib
import json
import math
import os
import sys
import traceback
from dataclasses import asdict, dataclass, field
from enum import Enum

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QLineF,
    QPointF,
    QRect,
    QRectF,
    QSettings,
    Qt,
    Signal,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QCursor,
    QFont,
    QImage,
    QImageReader,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QVBoxLayout,
)

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------
X_UNITS = "Plate Volts"
Y_UNITS = "Plate milliamps"

AXIS_COLOR = QColor(200, 30, 30)
POWER_CURVE_COLOR = QColor(170, 170, 170, 130)  # light gray; 4th value is alpha (0-255)
POWER_CURVE_WIDTH = 4  # screen pixels
MARKER_COLOR = QColor(0, 120, 255)
LOAD_LINE_COLOR = QColor(30, 115, 255)  # bright blue
LOAD_LINE_WIDTH = 2  # screen pixels
OHM = "Ω"

VERSION = "0.1"  # unreleased / unstable: kept at 0.1 for now, and file versions are not checked
MAX_RECENT = 8  # entries kept in File > Open Recent
WHEEL_ZOOM_STEP = 1.15  # zoom factor of one wheel notch (Ctrl/Cmd + wheel)
AUTO_ZOOM = 5.0  # while defining axes, zoom this many times the "fit the image" size
WINDOW_FRAME_HEIGHT = 32  # room for a window's title bar above its contents
MARKER_RADIUS = 0.4  # radius of a picked point's circle, as a fraction of the label font size
CROSSHAIR_MIN = 17  # smallest and largest size (logical pixels, odd) of the picking cursor
CROSSHAIR_MAX = 129
AUTO_ZOOM_MS = 1000  # duration of one automatic zoom / pan

# Keyboard shortcuts. Qt shows "Ctrl" as Cmd on macOS and swaps the keys itself.
SC_SAVE = "Ctrl+S"
SC_SAVE_AS = "Ctrl+Shift+S"
SC_CLOSE = "Ctrl+W"
SC_QUIT = "Ctrl+Q"
SC_FIT = "Ctrl+0"
SC_ZOOM_IN = [QKeySequence.StandardKey.ZoomIn, "Ctrl+="]  # the platform's zoom-in key, and the
SC_ZOOM_OUT = [QKeySequence.StandardKey.ZoomOut, "Ctrl+-"]  # unshifted "=" / "-" keys as well
ZOOM_MAX = 10.0  # zoom in up to 10 times the baseline size (original size, or the fitted size)
ZOOM_MIN = 0.25  # zoom out to 1/4 of the baseline size


class State(Enum):
    """What the application is currently doing with the loaded document.

    EMPTY           No file loaded or displayed. Any of the 3 file types may be opened.
                    Opening a graphics file -> TEMPLATE_EDIT;
                    opening a template or a load line file -> LOAD_LINE_EDIT.
    TEMPLATE_EDIT   Working on a template. Both the "Template" menu (axes, max power curve)
                    and the "Load Line" menu are present; choosing "Draw DC Load Line"
                    (available once axes are defined) -> LOAD_LINE_EDIT.
    LOAD_LINE_EDIT  Working on the DC load line. Only the "Load Line" menu is present.
    """

    EMPTY = "Empty"
    TEMPLATE_EDIT = "TemplateEdit"
    LOAD_LINE_EDIT = "LoadLineEdit"


# --------------------------------------------------------------------------
# File kinds: everything that differs between the kinds of file the program opens / saves
# --------------------------------------------------------------------------
# Fields every saved file must contain. All the other fields a file can hold have a default
# (the value in a fresh Document), which is used when the file leaves them out.
REQUIRED_KEYS = ("format", "version", "image_path", "image_sha256")


@dataclass(frozen=True)
class FileKind:
    key: str  # short id ("image", "template", "graph"): used in messages and as the
              # key in Document.file_paths
    description: str  # used when a file of another kind is opened: "a template"
    ext: str  # default file extension ("" for images)
    file_filter: str  # file dialog filter (the open dialog adds "All files")
    format: str  # value of the "format" field inside the file ("" for images)
    open_title: str  # menu item text and open dialog title
    shortcut: str  # keyboard shortcut of the open menu item
    save_title: str  # save dialog title ("" for images, which are never saved)
    open_state: State  # state entered after opening a file of this kind
    has_load_line: bool = False  # also stores the template path and the DC load line

    @property
    def open_filter(self):
        return self.file_filter + ";;All files (*)"

    @property
    def required_keys(self):
        """The fields a saved file of this kind must contain."""
        return REQUIRED_KEYS


IMAGE_FILE = FileKind(
    key="image", description="an image", ext="",
    file_filter="Images (*.jpg *.jpeg *.png *.gif *.bmp *.tif *.tiff *.webp)",
    format="", open_title="Import graph image", shortcut="Ctrl+I", save_title="",
    open_state=State.TEMPLATE_EDIT,
)
TEMPLATE_FILE = FileKind(
    key="template", description="a template", ext=".pcg_tmpl",
    file_filter="Plate Graph Template (*.pcg_tmpl)",
    format="plate-graph-template", open_title="Load graph template", shortcut="Ctrl+L",
    save_title="Save Graph Template", open_state=State.LOAD_LINE_EDIT,
)
GRAPH_FILE = FileKind(
    key="graph", description="a load line graph", ext=".pcg",
    file_filter="Plate Curve Graph (*.pcg)",
    format="plate-curve-graph", open_title="Open load line graph", shortcut="Ctrl+O",
    save_title="Save Load Line Graph", open_state=State.LOAD_LINE_EDIT, has_load_line=True,
)
OPEN_KINDS = (IMAGE_FILE, TEMPLATE_FILE, GRAPH_FILE)  # order of the File menu items
SAVED_KINDS = (TEMPLATE_FILE, GRAPH_FILE)  # kinds that we save (they have a "format")


def kind_for_path(path):
    """Which kind of file this is, going by its extension (anything else is an image)."""
    low = path.lower()
    for kind in SAVED_KINDS:
        if low.endswith(kind.ext):
            return kind
    return IMAGE_FILE


# Window title name of a load line graph that has not been saved yet
UNTITLED_GRAPH = "(Untitled load line graph)"
# Same, for a template made from an imported image
UNTITLED_TEMPLATE = "(Untitled template)"

DEFINE_PROMPTS = [
    "Define axes (1/3): click the ORIGIN of the graph, where the X and Y axes cross.  Esc cancels.",
    "Define axes (2/3): click a point ON THE X AXIS whose Plate Volts value you know "
    "(farther from the origin is more accurate).  Esc cancels.",
    "Define axes (3/3): click a point ON THE Y AXIS whose Plate milliamps value you know "
    "(farther from the origin is more accurate).  Esc cancels.",
]


# --------------------------------------------------------------------------
# Axis calibration (pixel <-> data conversion)
# --------------------------------------------------------------------------
# Steps 2 and 3 of defining axes: dialog title, units, the clicked point's coordinate, then the
# pending-dict keys for the origin's pixel and value and for this point's pixel and value.
AXIS_POINT_STEPS = [
    ("X axis reference point", X_UNITS, "x", "ox", "x0", "x1_px", "x1"),
    ("Y axis reference point", Y_UNITS, "y", "oy", "y0", "y1_px", "y1"),
]


@dataclass
class AxisCalibration:
    """Linear mapping between image pixels (scene coordinates) and data values.

    ox, oy      pixel location of the origin point
    x0, y0      data values (volts, mA) at the origin point
    x1_px, x1   pixel x and data value of a second point on the X axis
    y1_px, y1   pixel y and data value of a second point on the Y axis
    """

    ox: float
    oy: float
    x0: float
    y0: float
    x1_px: float
    x1: float
    y1_px: float
    y1: float

    def validate(self):
        if (
            abs(self.x1_px - self.ox) < 1e-6
            or abs(self.y1_px - self.oy) < 1e-6
            or self.x1 == self.x0
            or self.y1 == self.y0
        ):
            raise ValueError("Axis calibration points must be distinct.")

    # data -> pixel
    def x_to_px(self, volts):
        return self.ox + (volts - self.x0) * (self.x1_px - self.ox) / (self.x1 - self.x0)

    def y_to_py(self, ma):
        return self.oy + (ma - self.y0) * (self.y1_px - self.oy) / (self.y1 - self.y0)

    # pixel -> data (use these for any later point/line/curve tools)
    def px_to_x(self, px):
        return self.x0 + (px - self.ox) * (self.x1 - self.x0) / (self.x1_px - self.ox)

    def py_to_y(self, py):
        return self.y0 + (py - self.oy) * (self.y1 - self.y0) / (self.y1_px - self.oy)


# --------------------------------------------------------------------------
# The document: everything about the file being worked on
# --------------------------------------------------------------------------
@dataclass
class Document:
    """All the data of the open file, with no Qt objects in it (so it can be tested alone).
    A fresh Document() is the Empty state; opening or closing a file replaces it as a whole."""

    image_path: str = ""  # graphics file behind the displayed image
    image_sha256: str = ""  # checksum of that file; saved files store both
    axes: AxisCalibration | None = None
    axes_visible: bool = True  # False = axes are defined but hidden (right-click menu)
    power_watts: float | None = None  # max-power value in watts, or None if no curve
    power_visible: bool = True  # False = the max power curve is hidden
    # DC load line, or None. Only stored in .pcg files, never in templates.
    #   {"kind": "resistor", "ra_kohm": float, "b_plus_v": float}
    #   {"kind": "current", "current_ma": float}
    load_line: dict | None = None
    base_template: str | None = None  # template file a .pcg is based on (stored in .pcg)
    title_name: str = ""  # name of the file loaded last (shown in the window title)
    modified: bool = False  # True if the file has unsaved changes
    # Where each kind of file was last opened from / saved to (FileKind.key -> path); used as
    # the default name in the save dialogs
    file_paths: dict = field(default_factory=dict)

    def to_dict(self, kind):
        """The contents of a saved file of this kind. The image itself is not stored, only its
        path and a checksum of the file."""
        data = {
            "format": kind.format,
            "version": VERSION,
            "image_path": self.image_path,
            "image_sha256": self.image_sha256,
            "axes": asdict(self.axes) if self.axes else None,
            "axes_visible": self.axes_visible,
            "max_power_watts": self.power_watts,
            "power_visible": self.power_visible,
        }
        if kind.has_load_line:
            data["template_path"] = self.base_template  # the template this graph is based on
            data["load_line"] = dict(self.load_line) if self.load_line else None
        return data

    @classmethod
    def from_dict(cls, data, kind, path):
        """Build a Document from the contents of the file at `path`. The data must already have
        passed validate_document(). Raises ValueError if the values can't be used."""
        axes = None
        if data.get("axes"):
            axes = AxisCalibration(**{k: float(v) for k, v in data["axes"].items()})
            axes.validate()
        default = cls()  # values for anything the file leaves out
        watts = data.get("max_power_watts", default.power_watts)
        load_line = default.load_line
        if kind.has_load_line and data.get("load_line"):
            ll = data["load_line"]
            if ll["kind"] == "resistor":
                load_line = {
                    "kind": "resistor",
                    "ra_kohm": float(ll["ra_kohm"]),
                    "b_plus_v": float(ll["b_plus_v"]),
                }
            else:
                load_line = {"kind": "current", "current_ma": float(ll["current_ma"])}
        return cls(
            image_path=data["image_path"],
            image_sha256=data["image_sha256"],
            axes=axes,
            axes_visible=data.get("axes_visible", default.axes_visible),
            power_watts=None if watts is None else float(watts),
            power_visible=data.get("power_visible", default.power_visible),
            load_line=load_line,
            base_template=(
                data.get("template_path", default.base_template)
                if kind.has_load_line else os.path.abspath(path)
            ),
            title_name=os.path.basename(path),
            file_paths={kind.key: path},
        )


# --------------------------------------------------------------------------
# Tick helpers
# --------------------------------------------------------------------------
def nice_step(span, target=8):
    raw = abs(span) / target
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def tick_values(a, b, target=8):
    lo, hi = sorted((a, b))
    if hi - lo <= 0:
        return []
    step = nice_step(span=hi - lo, target=target)
    n0 = math.ceil(lo / step - 1e-9)
    n1 = math.floor(hi / step + 1e-9)
    return [round(n * step, 10) for n in range(n0, n1 + 1)]


def file_sha256(path):
    """SHA-256 (hex) of a file's bytes; used to check that a referenced image is the right one."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


AXIS_FIELDS = ("ox", "oy", "x0", "y0", "x1_px", "x1", "y1_px", "y1")


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_document(data, kind):
    """Check the structure of a loaded template / .pcg file (kind is TEMPLATE_FILE or GRAPH_FILE).
    Returns a list of human-readable problems (empty if the file is well formed)."""
    with_load_line = kind.has_load_line
    if not isinstance(data, dict):
        return ["the file does not contain a JSON object"]

    fmt = data.get("format")
    if fmt != kind.format:
        other = next((k for k in SAVED_KINDS if k.format == fmt), None)
        if other is not None:
            return [f"this is {other.description} file, but a {kind.key} file was expected "
                    f"(format is {fmt!r}, expected {kind.format!r})"]
        return [f"wrong file format: format is {fmt!r}, expected {kind.format!r}"]

    required = kind.required_keys
    problems = []
    missing = [k for k in required if k not in data]
    if missing:
        problems.append("missing data: " + ", ".join(missing))
    # Other fields that aren't recognized are ignored, but a file must not contain the image
    # itself: it has to refer to the image by path and checksum.
    image_data = [k for k in data if "image" in k.lower() and k not in required]
    if image_data:
        problems.append(
            "contains image data (" + ", ".join(image_data) + "); the image must be referred to "
            "by image_path and image_sha256 instead"
        )

    if "image_path" in data and not (isinstance(data["image_path"], str) and data["image_path"]):
        problems.append("image_path must be a non-empty text value")
    if "image_sha256" in data and not isinstance(data["image_sha256"], str):
        problems.append("image_sha256 must be a text value")
    for key in ("axes_visible", "power_visible"):
        if key in data and not isinstance(data[key], bool):
            problems.append(f"{key} must be true or false")
    if "max_power_watts" in data and data["max_power_watts"] is not None:
        if not _is_number(data["max_power_watts"]):
            problems.append("max_power_watts must be a number or null")
    if with_load_line and "template_path" in data and data["template_path"] is not None:
        if not isinstance(data["template_path"], str):
            problems.append("template_path must be a text value or null")

    axes = data.get("axes")
    if "axes" in data and axes is not None:
        if not isinstance(axes, dict):
            problems.append("axes must be an object or null")
        else:
            a_missing = [k for k in AXIS_FIELDS if k not in axes]
            a_extra = [k for k in axes if k not in AXIS_FIELDS]
            a_bad = [k for k in axes if k in AXIS_FIELDS and not _is_number(axes[k])]
            if a_missing:
                problems.append("axes: missing data: " + ", ".join(a_missing))
            if a_extra:
                problems.append("axes: unexpected data: " + ", ".join(a_extra))
            if a_bad:
                problems.append("axes: these values must be numbers: " + ", ".join(a_bad))

    ll = data.get("load_line")
    if with_load_line and "load_line" in data and ll is not None:
        if not isinstance(ll, dict):
            problems.append("load_line must be an object or null")
        else:
            kind = ll.get("kind")
            fields = {"resistor": ("kind", "ra_kohm", "b_plus_v"), "current": ("kind", "current_ma")}
            if kind not in fields:
                problems.append(f"load_line: unknown kind {kind!r} (expected 'resistor' or 'current')")
            else:
                l_missing = [k for k in fields[kind] if k not in ll]
                l_extra = [k for k in ll if k not in fields[kind]]
                l_bad = [k for k in fields[kind][1:] if k in ll and not _is_number(ll[k])]
                if l_missing:
                    problems.append("load_line: missing data: " + ", ".join(l_missing))
                if l_extra:
                    problems.append("load_line: unexpected data: " + ", ".join(l_extra))
                if l_bad:
                    problems.append("load_line: these values must be numbers: " + ", ".join(l_bad))
                if kind == "resistor" and _is_number(ll.get("ra_kohm")) and ll["ra_kohm"] <= 0:
                    problems.append("load_line: ra_kohm must be greater than zero")
            if axes is None:
                problems.append("the file has a load line but no axis definitions")
    return problems


def read_image_file(path):
    """Load an image file (EXIF orientation applied) as ARGB32. Raises ValueError if unreadable."""
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    img = reader.read()
    if img.isNull():
        raise ValueError(reader.errorString())
    return img.convertToFormat(QImage.Format.Format_ARGB32)


def reading_decimals(a, b):
    """Fixed number of decimal places for a tooltip value: 4 significant digits at the
    largest magnitude on the axis (so 0-400 V gives 1 decimal, 0-50 mA gives 2)."""
    top = max(abs(a), abs(b))
    if top <= 0:
        return 2
    return max(0, min(6, 3 - math.floor(math.log10(top))))


def fmt_fixed(v, decimals):
    """Format with a fixed number of decimals (zero-filled); never shows '-0.0'."""
    if round(v, decimals) == 0:
        v = 0.0
    return f"{v:.{decimals}f}"


def clip_segment(x1, y1, x2, y2, left, top, right, bottom):
    """Liang-Barsky: the part of segment (x1,y1)-(x2,y2) inside the rectangle, as
    (x1, y1, x2, y2), or None if none of it is inside."""
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - left), (dx, right - x1), (-dy, y1 - top), (dy, bottom - y1)):
        if p == 0:
            if q < 0:
                return None
            continue
        r = q / p
        if p < 0:
            if r > t1:
                return None
            t0 = max(t0, r)
        else:
            if r < t0:
                return None
            t1 = min(t1, r)
    return (x1 + t0 * dx, y1 + t0 * dy, x1 + t1 * dx, y1 + t1 * dy)


# --------------------------------------------------------------------------
# Number entry dialog (plain text boxes, no spin-box arrows)
# --------------------------------------------------------------------------
def popup_position(point, size, area, clearance):
    """Top left corner for a popup of `size` (width, height, title bar included) that stays out
    of the way of `point` (x, y), inside `area` (left, top, right, bottom): above and to the
    right of the point, `clearance` away from it; moved to the other side of the point if
    there is no room on that side."""
    width, height = size
    left, top, right, bottom = area
    px, py = point
    x = px + clearance
    if x + width > right:
        x = px - clearance - width  # no room to the right: put it to the left
    y = py - clearance - height
    if y < top:
        y = py + clearance  # no room above: put it below
    x = max(left, min(x, right - width))
    y = max(top, min(y, bottom - height))
    return x, y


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
    if near is not None:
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
    if dlg.exec() == QDialog.DialogCode.Accepted:
        return list(result)
    return None


# --------------------------------------------------------------------------
# Graphics view with zoom, pan and point picking
# --------------------------------------------------------------------------
def blend_view(start_scale, end_scale, start_center, end_center, t):
    """The view part of the way (t = 0..1) from one zoom and center to another: (scale, x, y).
    The zoom changes by the same factor in equal times, so it looks even."""
    scale = start_scale * (end_scale / start_scale) ** t
    x = start_center[0] + (end_center[0] - start_center[0]) * t
    y = start_center[1] + (end_center[1] - start_center[1]) * t
    return scale, x, y


def default_window_size(available_width, available_height):
    """Width and height of the first window's contents: 4:3, as tall as the screen's usable
    area allows (leaving room for the title bar), but no wider than that area."""
    height = available_height - WINDOW_FRAME_HEIGHT
    width = height * 4 // 3
    if width > available_width:
        width = available_width
        height = width * 3 // 4
    return width, height


def anchored_center(low, high, half, where):
    """One coordinate of the center of a view that shows `half` on each side of it, kept inside
    the range low..high. `where` is "low" or "high" (that end of the range is flush with that
    edge of the view) or a coordinate to center on (moved only as far as needed to stay inside
    the range). If the view is larger than the range, the middle of the range."""
    if high - low <= 2 * half:
        return (low + high) / 2
    if where == "low":
        return low + half
    if where == "high":
        return high - half
    return min(max(where, low + half), high - half)


def mouse_help_rows(platform):
    """(mouse action, what it does) rows for the Help > Mouse popup, in the terms of the given
    platform (a sys.platform value). A row whose second item is None is a bold heading."""
    mac = platform == "darwin"
    windows = platform.startswith("win")
    rows = [
        ("Click", "Pick a point (when requested)"),
        ("Space + drag", "Pan the image"),
        ("Wheel", "Vertical scroll"),
        ("Shift + wheel", "Horizontal scroll"),
        ("Cmd + wheel" if mac else "Ctrl + wheel", "Zoom"),
        ("Right click", "Context Menu"),
        ("Trackpad:", None),  # a heading for the rows below
        ("Two-finger swipe", "Scroll in any direction"),
    ]
    if mac:
        rows.append(("Pinch", "Zoom"))
    elif windows:
        rows.append(("Pinch", "Zoom (precision touchpads)"))
    else:
        rows.append(("Pinch", "Zoom (if your desktop passes pinch gestures on)"))
    return rows


def keyboard_help_rows(key):
    """(key, what it does) rows for the Help > Keyboard popup. key(shortcut) gives a shortcut
    as the platform writes it (Cmd symbols on macOS, Ctrl+ elsewhere)."""

    def keys(shortcuts):
        return " or ".join(dict.fromkeys(key(k) for k in shortcuts))  # without repeats

    rows = [
        ("Arrow keys", "Scroll"),
        ("Page Up / Down", "Scroll a page"),
        ("Space", "Hold and drag to pan"),
        ("Esc", "Cancel multi-step operation"),
        (keys(SC_ZOOM_IN), "Zoom in"),
        (keys(SC_ZOOM_OUT), "Zoom out"),
        (key(SC_FIT), "Fit the image to window"),
    ]
    rows += [(key(k.shortcut), k.open_title) for k in OPEN_KINDS]
    rows += [
        (key(SC_SAVE), "Save"),
        (key(SC_SAVE_AS), "Save As"),
        (key(SC_CLOSE), "Close"),
        (key(SC_QUIT), "Quit"),
    ]
    return rows


class GraphView(QGraphicsView):
    clicked = Signal(QPointF)  # scene coordinates, emitted only while picking
    hovered = Signal(QPointF, object)  # scene point, viewport QPoint (not emitted while panning)
    pointer_left = Signal()  # pointer left the viewport, or a pan started
    context_requested = Signal(object)  # right click: global screen QPoint (not while picking)

    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        # Panning is done by hand (below) so the pointer stays the standard arrow.
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setBackgroundBrush(QColor(60, 60, 60))
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self._picking = False
        self._space_down = False  # Space held: dragging pans
        self._animation = None  # running automatic zoom / pan, if any
        self._marker_diameter = 0.0
        self._pan_start = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # so the arrow keys and Space work
        self._zoom_base = 1.0  # size the zoom limits are measured from (1.0 = original image size)

        # Small tooltip-style readout, positioned by hand (above and right of the pointer)
        self._tip = QLabel(self.viewport())
        self._tip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._tip.setStyleSheet(
            "QLabel { background-color: #ffffe1; color: black; border: 1px solid #767676;"
            " padding: 1px 4px; }"
        )
        self._tip.hide()

    def set_picking(self, on):
        self._picking = on
        self._update_cursor()

    def _update_cursor(self):
        """Closed hand while panning, open hand while Space is held, a crosshair while picking
        points, otherwise the standard arrow."""
        if self._pan_start is not None:
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self._space_down:
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
        elif self._picking:
            self.viewport().setCursor(self._crosshair_cursor())
        else:
            self.viewport().unsetCursor()  # back to the standard arrow

    def set_marker_diameter(self, diameter):
        """Size (scene pixels) of a picked point's circle; the picking cursor matches it."""
        self._marker_diameter = diameter
        self._update_cursor()

    def _crosshair_size(self):
        """Size of the picking cursor: as big on the screen as a picked point's circle is at the
        current zoom (within limits), and odd so that the lines cross in the middle of a pixel."""
        size = round(self._marker_diameter * self.zoom_scale())
        return max(CROSSHAIR_MIN, min(size, CROSSHAIR_MAX)) // 2 * 2 + 1

    def _crosshair_cursor(self):
        """A large crosshair: a thin dark line with a light edge so it shows on any background.
        Its hot spot (the default, the middle of the picture) is where the lines cross."""
        ratio = self.devicePixelRatioF()
        size = self._crosshair_size()
        pixmap = QPixmap(round(size * ratio), round(size * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        mid = size / 2  # the middle of the center pixel
        for color, width in ((QColor(255, 255, 255), 3), (QColor(0, 0, 0), 1)):
            pen = QPen(color)
            pen.setWidthF(width)
            painter.setPen(pen)
            painter.drawLine(QPointF(0, mid), QPointF(size, mid))
            painter.drawLine(QPointF(mid, 0), QPointF(mid, size))
        painter.end()
        return QCursor(pixmap)

    def show_tip(self, text, vp_pos):
        self._tip.setText(text)
        self._tip.adjustSize()
        w, h = self._tip.width(), self._tip.height()
        x = vp_pos.x() + 14
        y = vp_pos.y() - h - 6
        x = max(0, min(x, self.viewport().width() - w))
        y = max(0, min(y, self.viewport().height() - h))
        self._tip.move(x, y)
        self._tip.show()
        self._tip.raise_()

    def hide_tip(self):
        self._tip.hide()

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.Leave:
            self.pointer_left.emit()
        elif (
            event.type() == QEvent.Type.NativeGesture
            and event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture
        ):
            self.zoom_by(1.0 + event.value())  # trackpad pinch
            event.accept()
            return True
        return super().viewportEvent(event)

    def zoom_scale(self):
        """Current zoom relative to the original image size (1.0 = original pixels)."""
        return self.transform().m11()

    def zoom_by(self, factor):
        """Zoom by a factor. The zoom limits are ZOOM_MIN .. ZOOM_MAX times the baseline size.
        A step that crosses a limit is applied in full, but once a limit has been exceeded
        no further zooming in that direction is allowed."""
        self.stop_animation()
        current = self.zoom_scale()
        if current <= 0:
            return
        lo, hi = self._zoom_base * ZOOM_MIN, self._zoom_base * ZOOM_MAX
        eps = 1e-9
        if factor > 1 and current > hi * (1 + eps):
            return  # already beyond the enlarge limit
        if factor < 1 and current < lo * (1 - eps):
            return  # already beyond the shrink limit
        self.scale(factor, factor)
        self._update_cursor()  # the picking cursor follows the zoom

    def fit_item(self, item):
        """Fit an item to the window, ignoring the zoom limits."""
        self.stop_animation()
        self.fitInView(item, Qt.AspectRatioMode.KeepAspectRatio)
        self._update_zoom_base()
        self._update_cursor()

    def _update_zoom_base(self):
        """The baseline for the zoom limits is the original size, unless the current size is
        outside the limits (it was fitted or zoomed automatically); then the current size
        becomes the baseline."""
        current = self.zoom_scale()
        self._zoom_base = 1.0 if ZOOM_MIN <= current <= ZOOM_MAX else current

    def is_animating(self):
        return self._animation is not None

    def stop_animation(self):
        if self._animation is not None:
            animation, self._animation = self._animation, None
            animation.stop()
            animation.deleteLater()

    def animate_to(self, x, y, bounds, magnification):
        """Smoothly zoom and pan (taking AUTO_ZOOM_MS) to `magnification` times the zoom that
        fits `bounds` (a QRectF) in the window. x and y say what is in the middle of the window
        horizontally and vertically: a scene coordinate, or "low" / "high" to put that edge of
        `bounds` against that edge of the window (see anchored_center)."""
        self.stop_animation()
        view = self.viewport().size()
        if bounds.isEmpty() or view.width() <= 0 or view.height() <= 0:
            return
        fit = min(view.width() / bounds.width(), view.height() / bounds.height())
        start_scale = self.zoom_scale()
        start_center = self.mapToScene(self.viewport().rect().center())
        start = (start_center.x(), start_center.y())
        end_scale = fit * magnification
        end = (
            anchored_center(bounds.left(), bounds.right(), view.width() / 2 / end_scale, x),
            anchored_center(bounds.top(), bounds.bottom(), view.height() / 2 / end_scale, y),
        )

        def step(t):
            scale, x, y = blend_view(start_scale, end_scale, start, end, t)
            self.setTransform(QTransform.fromScale(scale, scale))
            self.centerOn(QPointF(x, y))

        animation = QVariantAnimation(self)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setDuration(AUTO_ZOOM_MS)
        animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        animation.valueChanged.connect(step)
        animation.finished.connect(lambda: self._animation_finished(animation=animation))
        self._animation = animation
        animation.start()

    def _animation_finished(self, animation):
        if self._animation is animation:  # not one that was replaced or stopped
            self._animation = None
            animation.deleteLater()
            self._update_zoom_base()
            self._update_cursor()

    def wheelEvent(self, event):
        """Ctrl + wheel (Cmd + wheel on macOS) zooms, Shift + wheel scrolls sideways, and the
        wheel or a trackpad swipe scrolls as usual for the platform."""
        self.pointer_left.emit()  # the readout would be out of date
        self.stop_animation()
        delta = event.angleDelta()
        modifiers = event.modifiers()
        if modifiers & Qt.KeyboardModifier.ControlModifier:  # Cmd on macOS, Ctrl elsewhere
            self.zoom_by(WHEEL_ZOOM_STEP ** (delta.y() / 120))
            event.accept()
        elif modifiers & Qt.KeyboardModifier.ShiftModifier:
            # Some systems already turn Shift + wheel into a sideways wheel; others don't
            amount = delta.x() or delta.y()
            pixels = event.pixelDelta().x() or event.pixelDelta().y()
            bar = self.horizontalScrollBar()
            if not pixels:
                pixels = amount / 120 * QApplication.wheelScrollLines() * bar.singleStep()
            bar.setValue(bar.value() - round(pixels))
            event.accept()
        else:
            super().wheelEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self._space_down = True
                self._update_cursor()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self._space_down = False
                self._update_cursor()
            event.accept()
            return
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event):
        # A released Space key would never be seen
        self._space_down = False
        self._pan_start = None
        self._update_cursor()
        super().focusOutEvent(event)

    def mousePressEvent(self, event):
        left = event.button() == Qt.MouseButton.LeftButton
        if left and self._space_down:  # Space + drag pans
            self.stop_animation()
            self._pan_start = event.position().toPoint()
            self.pointer_left.emit()  # hide the readout while panning
            self._update_cursor()
            event.accept()
            return
        if left and self._picking:
            if self.is_animating():
                event.accept()  # the view is still moving: the click would land in the wrong place
                return
            self.clicked.emit(self.mapToScene(event.position().toPoint()))
            event.accept()
            return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        if not self._picking:
            self.pointer_left.emit()  # hide the readout while the menu is open
            self.context_requested.emit(event.globalPos())
        event.accept()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self._pan_start is not None:
            d = pos - self._pan_start
            self._pan_start = pos
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            event.accept()
            return
        self.hovered.emit(self.mapToScene(pos), pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._pan_start is not None:
            self._pan_start = None
            self._update_cursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.doc = Document()  # the data of the open file (axes, curves, image path, modified...)
        self.state = State.EMPTY
        self.image = None  # QImage of the graphics file being displayed
        self.image_item = None

        # Transient state
        self._overlay_items = []  # items redrawn from state by redraw_overlays()
        self._temp_items = []  # click markers shown while defining axes
        self._pick_step = None  # None = not defining axes, else 0..2
        self._pending = {}

        # Recently opened files (images, templates, .pcg graphs), remembered between runs
        self._settings = QSettings("PlateCurveGrapher", "PlateCurveGrapher")
        recent = self._settings.value("recentFiles", [])
        if isinstance(recent, str):
            recent = [recent]
        self._recent = [str(p) for p in (recent or [])][:MAX_RECENT]
        self._set_default_window()

        self.scene = QGraphicsScene(self)
        self.view = GraphView(scene=self.scene)
        self.setCentralWidget(self.view)
        self.view.clicked.connect(self._on_view_clicked)
        self.view.hovered.connect(self._on_hover)
        self.view.pointer_left.connect(self.view.hide_tip)
        self.view.setFocus()
        self.view.context_requested.connect(self._show_context_menu)

        self._build_menus()
        self.statusBar().showMessage("File > Import graph image to begin, or File > Load graph template.")
        self._update_title()

    # ------------------------------------------------------------------ UI
    def _add_action(self, menu, text, slot, shortcut=None):
        act = QAction(text, self)
        act.triggered.connect(lambda _checked=False, s=slot: s())
        if shortcut:
            keys = shortcut if isinstance(shortcut, list) else [shortcut]
            act.setShortcuts([QKeySequence(k) for k in keys])
        menu.addAction(act)
        return act

    def _build_menus(self):
        mb = self.menuBar()

        file_menu = mb.addMenu("&File")
        self._file_menu = file_menu
        for kind in OPEN_KINDS:  # Import graph image / Load graph template / Open load line graph
            self._add_action(
                menu=file_menu, text=kind.open_title, slot=lambda k=kind: self.open_file(kind=k), shortcut=kind.shortcut
            )
        self._recent_menu = file_menu.addMenu("Open Recent")
        self._rebuild_recent_menu()
        self._save_act = self._add_action(menu=file_menu, text="Save", slot=self.save, shortcut=SC_SAVE)
        self._save_as_act = self._add_action(
            menu=file_menu, text="Save As...", slot=self.save_as, shortcut=SC_SAVE_AS
        )
        self._close_act = self._add_action(menu=file_menu, text="Close", slot=self.close_file, shortcut=SC_CLOSE)
        file_menu.addSeparator()
        self._add_action(menu=file_menu, text="Quit", slot=self.close, shortcut=SC_QUIT)

        # "Template" menu: axes and max power curve (TemplateEdit only)
        graph_menu = mb.addMenu("&Template")
        self._template_menu = graph_menu
        self._define_axes_act = self._add_action(
            menu=graph_menu, text="Define axes", slot=self.start_define_axes
        )
        self._remove_axes_act = self._add_action(
            menu=graph_menu, text="Remove Axis Definitions", slot=self.remove_axis_definitions
        )
        self._max_power_act = self._add_action(
            menu=graph_menu, text="Graph max power curve", slot=self.graph_max_power_curve
        )
        graph_menu.addSeparator()
        self._clear_power_act = self._add_action(
            menu=graph_menu, text="Clear max power curve", slot=self.clear_power_curves
        )

        # "Load Line" menu: DC load line items (TemplateEdit and LoadLineEdit)
        load_menu = mb.addMenu("&Load Line")
        self._load_line_top_menu = load_menu
        self._load_line_menu = load_menu.addMenu("Draw DC Load Line")
        self._add_action(menu=self._load_line_menu, text="Resistor Loaded", slot=self.draw_resistor_load_line)
        self._add_action(menu=self._load_line_menu, text="Constant Current", slot=self.draw_constant_current_load_line)
        # Same idea as "Define axes": a plain disabled item stands in for the submenu when
        # drawing isn't available.
        self._draw_off_act = QAction("Draw DC Load Line", self)
        self._draw_off_act.setEnabled(False)
        load_menu.addAction(self._draw_off_act)
        self._clear_load_line_act = self._add_action(
            menu=load_menu, text="Clear DC load line", slot=self.clear_load_line
        )

        view_menu = mb.addMenu("&View")
        self._view_menu = view_menu
        self._add_action(menu=view_menu, text="Zoom In", slot=lambda: self.view.zoom_by(1.25), shortcut=SC_ZOOM_IN)
        self._add_action(menu=view_menu, text="Zoom Out", slot=lambda: self.view.zoom_by(0.8), shortcut=SC_ZOOM_OUT)
        self._add_action(menu=view_menu, text="Fit to Window", slot=self.fit_to_window, shortcut=SC_FIT)

        help_menu = mb.addMenu("&Help")
        self._help_menu = help_menu
        self._add_action(menu=help_menu, text="About Plate Curve Grapher", slot=self.show_about)
        self._add_action(menu=help_menu, text="Mouse", slot=self.show_mouse_help)
        self._add_action(menu=help_menu, text="Keyboard", slot=self.show_keyboard_help)
        self._update_menu_state()  # also decides which menus are on the menu bar

    # ------------------------------------------------------- Recent files
    def _rebuild_recent_menu(self):
        self._recent_menu.clear()
        for p in self._recent:
            act = QAction(os.path.basename(p).replace("&", "&&"), self)
            act.setStatusTip(p)
            act.setToolTip(p)
            act.triggered.connect(lambda _checked=False, path=p: self.open_recent(path))
            self._recent_menu.addAction(act)
        if self._recent:
            self._recent_menu.addSeparator()
            clear_act = QAction("Clear Recent", self)
            clear_act.triggered.connect(lambda _checked=False: self.clear_recent())
            self._recent_menu.addAction(clear_act)
        self._recent_menu.setEnabled(bool(self._recent))

    def clear_recent(self):
        self._recent = []
        self._save_recent()

    def _save_recent(self):
        self._settings.setValue("recentFiles", self._recent)
        self._rebuild_recent_menu()

    def _add_recent(self, path):
        path = os.path.abspath(path)
        self._recent = [path] + [p for p in self._recent if p != path]
        self._recent = self._recent[:MAX_RECENT]
        self._save_recent()

    def open_recent(self, path):
        if not os.path.exists(path):
            QMessageBox.warning(self, "Open Recent", f"This file no longer exists:\n{path}")
            self._recent = [p for p in self._recent if p != path]
            self._save_recent()
            return
        self.open_file(kind=kind_for_path(path), path=path)

    def _update_menu_state(self):
        """Show/hide and enable/gray out the state-dependent menu items.

        "Template" menu:   present only in TemplateEdit
        "Load Line" menu:  present in TemplateEdit and LoadLineEdit
        "View" menu:       present in every state except Empty
        """
        tmpl = self.state == State.TEMPLATE_EDIT
        load = self.state == State.LOAD_LINE_EDIT
        has_axes = self.doc.axes is not None

        self._refresh_menubar()

        # Template menu
        self._define_axes_act.setEnabled(tmpl and not has_axes)
        self._remove_axes_act.setEnabled(tmpl and has_axes)
        self._max_power_act.setEnabled(tmpl and has_axes)
        self._clear_power_act.setEnabled(tmpl and self.doc.power_watts is not None)

        # Load Line menu. Drawing needs axes (in TemplateEdit, choosing it moves to LoadLineEdit).
        can_draw = (tmpl or load) and has_axes
        self._load_line_menu.setEnabled(can_draw)
        self._load_line_menu.menuAction().setEnabled(can_draw)
        self._load_line_menu.menuAction().setVisible(can_draw)
        self._draw_off_act.setVisible(not can_draw)
        self._clear_load_line_act.setEnabled(load and self.doc.load_line is not None)

        # Save: any non-Empty state, only while the file has unsaved changes, and never for a
        # template without axes defined
        self._save_act.setEnabled(self._can_save())
        self._save_as_act.setEnabled(self._can_save_as())
        # Close: available whenever a file is open
        self._close_act.setEnabled(self.state != State.EMPTY)

    def close_file(self):
        """File > Close: warn about unsaved changes, then return to the Empty state."""
        if self.state == State.EMPTY or not self._maybe_save():
            return
        self._cancel_define_axes(message=None)
        self._overlay_items.clear()
        self._temp_items.clear()
        self.scene.clear()
        self.scene.setSceneRect(QRectF())
        self.view.hide_tip()
        self.image = None
        self.image_item = None
        self.doc = Document()
        self._set_state(State.EMPTY)
        self._update_title()
        self.statusBar().showMessage("File > Import graph image to begin, or File > Load graph template.")

    def _refresh_menubar(self):
        """Put exactly the menus for the current state on the menu bar, in order.

        Menus are really added to / removed from the menu bar (rather than just hidden)
        because hiding top-level menus is not reliable on every platform."""
        tmpl = self.state == State.TEMPLATE_EDIT
        load = self.state == State.LOAD_LINE_EDIT
        wanted = [self._file_menu]
        if tmpl:
            wanted.append(self._template_menu)
        if tmpl or load:
            wanted.append(self._load_line_top_menu)
        if self.state != State.EMPTY:
            wanted.append(self._view_menu)
        wanted.append(self._help_menu)

        mb = self.menuBar()
        if mb.actions() == [m.menuAction() for m in wanted]:
            return
        for act in mb.actions():
            mb.removeAction(act)
        for m in wanted:
            m.menuAction().setVisible(True)
            mb.addMenu(m)

    def _can_save_as(self):
        if self.state == State.EMPTY or self.image is None:
            return False
        if self.state == State.TEMPLATE_EDIT and self.doc.axes is None:
            return False  # a template must have its axes defined
        return True

    def _can_save(self):
        return self.doc.modified and self._can_save_as()

    def _set_state(self, state):
        self.state = state
        self._update_menu_state()

    def _commit(self, message=None):
        """Finish an edit command: redraw the overlays, mark the document modified, and show
        an optional status message."""
        self.redraw_overlays()
        self._set_modified(True)
        if message:
            self.statusBar().showMessage(message)

    def _set_modified(self, modified):
        self.doc.modified = modified
        if modified and self.state == State.TEMPLATE_EDIT and TEMPLATE_FILE.key not in self.doc.file_paths:
            # Changes to a freshly imported image: from now on this is an unsaved template
            self.doc.title_name = UNTITLED_TEMPLATE
        self._update_title()
        self._update_menu_state()

    def _update_title(self):
        name = f" \u2014 {self.doc.title_name}" if self.doc.title_name else ""
        suffix = " (modified)" if self.doc.modified else ""
        self.setWindowTitle(f"Plate Curve Grapher{name}{suffix}")

    def _maybe_save(self):
        """If the loaded file has unsaved changes, ask what to do.
        Returns True if it is OK to continue (saved, discarded, or nothing to save)."""
        if not self.doc.modified:
            return True
        name = self.doc.title_name or "The current file"
        if not self._can_save():
            # Modified, but it can't be saved (template without axes): only discard or cancel
            answer = QMessageBox.question(
                self,
                "Unsaved changes",
                f"{name} has been modified, but a template can't be saved without axes defined.\n"
                "Discard your changes?",
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            return answer == QMessageBox.StandardButton.Discard
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            f"{name} has been modified.\nDo you want to save your changes?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.Save:
            self.save()
            return not self.doc.modified  # still modified => save was cancelled or failed
        return True  # Discard

    def _set_default_window(self):
        """The window is always opened as a 4:3 window, as tall as the main screen allows, in
        the middle of it."""
        screen = QApplication.primaryScreen().availableGeometry()
        w, h = default_window_size(
            available_width=screen.width(), available_height=screen.height()
        )
        left = screen.x() + (screen.width() - w) // 2
        top = screen.y() + WINDOW_FRAME_HEIGHT + (screen.height() - WINDOW_FRAME_HEIGHT - h) // 2
        self.setGeometry(QRect(left, top, w, h))

    def closeEvent(self, event):
        if self._maybe_save():
            event.accept()
        else:
            event.ignore()

    def fit_to_window(self):
        if self.image_item is not None:
            self.view.fit_item(self.image_item)

    # ------------------------------------------------------------------ Help
    def show_about(self):
        QMessageBox.about(
            self,
            "About Plate Curve Grapher",
            f"Plate Curve Grapher {VERSION}\n\n"
            "Calibrate the axes of an image of an electronic device's plate characteristic "
            "graph, overlay a maximum power dissipation curve, draw DC load lines, and save "
            "the result as a re-usable template or a load line graph.\n\n"
            "Written by Claude, an AI assistant made by Anthropic, using Python and PySide6.",
        )

    def show_mouse_help(self):
        self._show_help(title="Mouse", rows=mouse_help_rows(platform=sys.platform))

    def show_keyboard_help(self):
        native = QKeySequence.SequenceFormat.NativeText
        self._show_help(
            title="Keyboard",
            rows=keyboard_help_rows(key=lambda k: QKeySequence(k).toString(native)),
        )

    def _show_help(self, title, rows):
        """A small popup with the rows in two columns; Esc (or OK) closes it."""
        dialog = QDialog(self)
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

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self._pick_step is not None:
            self._cancel_define_axes(message="Axis definition cancelled.")
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------- Image handling
    def _set_image(self, img):
        """Display a new image. self.doc must already be the new document."""
        self._cancel_define_axes(message=None)
        self._overlay_items.clear()
        self._temp_items.clear()
        self.scene.clear()

        self.image = img
        pix = QPixmap.fromImage(img)
        self.image_item = self.scene.addPixmap(pix)
        self.image_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.image_item.setZValue(0)

        m = 0.15 * max(img.width(), img.height())
        self.scene.setSceneRect(QRectF(-m, -m, img.width() + 2 * m, img.height() + 2 * m))
        self.view.resetTransform()
        self.view.set_marker_diameter(diameter=2 * MARKER_RADIUS * self._font_px())
        self.fit_to_window()
        self._update_title()

    def open_file(self, kind, path=None):
        """Open a file of the given kind (the file name is asked for if path is None)."""
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, kind.open_title, "", kind.open_filter)
        if not path:
            return
        if kind is IMAGE_FILE:
            self._open_image(path)
        else:
            self._open_saved(kind=kind, path=path)

    def _open_image(self, path):
        path = os.path.abspath(path)
        try:
            img = read_image_file(path)
            sha = file_sha256(path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Import failed", f"Could not read the image:\n{exc}")
            return
        if not self._maybe_save():  # offer to save the file being replaced
            return
        # Saved files refer to the image by its path and checksum
        self.doc = Document(image_path=path, image_sha256=sha, title_name=os.path.basename(path))
        self._set_image(img)
        self._set_state(IMAGE_FILE.open_state)  # a graphics file opens into TemplateEdit
        self._add_recent(path)
        self.statusBar().showMessage("Image imported. Next: Template > Define axes.")

    # ----------------------------------------------------- Axis definition
    def start_define_axes(self):
        if self.state != State.TEMPLATE_EDIT or self.image is None:
            return
        if self.doc.axes is not None:
            return  # axes already defined; use Remove Axis Definitions first
        self._cancel_define_axes(message=None)
        self._pending = {}
        self._pick_step = 0
        self.view.set_picking(True)
        self.statusBar().showMessage(DEFINE_PROMPTS[0])
        self._show_expected_point(step=0)

    def _show_expected_point(self, step):
        """Zoom in (AUTO_ZOOM times the fit size) and pan toward where the point for this step
        is expected. The origin: the bottom left corner of the image is in the bottom left
        corner of the window. The X point: against the right edge, level with the origin. The
        Y point: against the top edge, above the origin."""
        if self.image_item is None:
            return
        bounds = self.image_item.sceneBoundingRect()
        if step == 0:
            x, y = "low", "high"
        elif step == 1:
            x, y = "high", self._pending["oy"]
        else:
            x, y = self._pending["ox"], "low"
        self.view.animate_to(x=x, y=y, bounds=bounds, magnification=AUTO_ZOOM)

    def _cancel_define_axes(self, message):
        self._pick_step = None
        self._pending = {}
        self.view.set_picking(False)
        for m in self._temp_items:
            if m.scene() is not None:
                self.scene.removeItem(m)
        self._temp_items.clear()
        if message:
            self.statusBar().showMessage(message)

    def _add_marker(self, pt):
        r = self._font_px() * MARKER_RADIUS  # radius of the circle
        pen = self._cosmetic_pen(color=MARKER_COLOR, width=2)
        m = QGraphicsEllipseItem(pt.x() - r, pt.y() - r, 2 * r, 2 * r)
        m.setPen(pen)
        m.setZValue(5)
        # Cross-hairs as long as the circle's diameter, drawn the same way and removed with the
        # circle (they are its children).
        for x1, y1, x2, y2 in (
            (pt.x() - r, pt.y(), pt.x() + r, pt.y()),
            (pt.x(), pt.y() - r, pt.x(), pt.y() + r),
        ):
            QGraphicsLineItem(x1, y1, x2, y2, m).setPen(pen)
        self.scene.addItem(m)
        self._temp_items.append(m)
        return m

    def _popup_anchor(self, pt):
        """Where a scene point is on the screen, and how far a popup has to stay from it to
        clear the point's marker."""
        near = self.view.viewport().mapToGlobal(self.view.mapFromScene(pt))
        marker_radius = self._font_px() * MARKER_RADIUS * self.view.zoom_scale()
        return near, round(marker_radius) + 24

    def _drop_marker(self, marker):
        if marker in self._temp_items:
            self._temp_items.remove(marker)
        self.scene.removeItem(marker)

    def _on_view_clicked(self, pt):
        step = self._pick_step
        if step is None:
            return
        p = self._pending
        marker = self._add_marker(pt)
        near, clearance = self._popup_anchor(pt=pt)  # popups must not cover the point

        if step == 0:
            vals = ask_numbers(
                parent=self,
                title="Origin",
                fields=[(f"{X_UNITS}:", "0.0"), (f"{Y_UNITS}:", "0.0")],
                near=near,
                clearance=clearance,
            )
            if vals is None:
                self._drop_marker(marker)  # stay on this step; click again
                return
            p.update(ox=pt.x(), oy=pt.y(), x0=vals[0], y0=vals[1])

        else:  # steps 1 and 2: the X and Y axis reference points
            title, units, coord, o_px, o_val, px_key, val_key = AXIS_POINT_STEPS[step - 1]
            vals = ask_numbers(
                parent=self, title=title, fields=[(f"{units}:", "")], near=near, clearance=clearance
            )
            if vals is None:
                self._drop_marker(marker)  # stay on this step; click again
                return
            px = getattr(pt, coord)()
            if abs(px - p[o_px]) < 2 or vals[0] == p[o_val]:
                QMessageBox.warning(
                    self,
                    "Define axes",
                    "This point must be a different position AND a different value from the origin.",
                )
                self._drop_marker(marker)
                return
            p[px_key], p[val_key] = px, vals[0]

        if step < 2:
            self._pick_step = step + 1
            self.statusBar().showMessage(DEFINE_PROMPTS[step + 1])
            self._show_expected_point(step=step + 1)
            return

        # All three points collected
        try:
            cal = AxisCalibration(**p)
            cal.validate()
        except (TypeError, ValueError) as exc:
            self._cancel_define_axes(message=None)
            QMessageBox.warning(self, "Define axes", f"Could not define axes: {exc}")
            return
        self._cancel_define_axes(message=None)
        self.doc.axes = cal
        self.doc.axes_visible = True
        self._commit(message="Axes defined and labels added.")
        # Back to the whole image
        bounds = self.image_item.sceneBoundingRect()
        self.view.animate_to(
            x=bounds.center().x(), y=bounds.center().y(), bounds=bounds, magnification=1.0
        )

    def remove_axis_definitions(self):
        if self.state != State.TEMPLATE_EDIT or self.doc.axes is None:
            return
        self.doc.axes = None
        self.doc.axes_visible = True
        self.view.hide_tip()
        self._commit(message="Axis definitions removed. Template > Define axes is available again.")

    def _on_hover(self, scene_pt, vp_pos):
        a = self.doc.axes
        if a is None or self.image is None or self._pick_step is not None:
            self.view.hide_tip()
            return
        sx, sy = scene_pt.x(), scene_pt.y()
        x_lo, x_hi = sorted((a.ox, a.x1_px))
        y_lo, y_hi = sorted((a.oy, a.y1_px))
        if not (x_lo <= sx <= x_hi and y_lo <= sy <= y_hi):
            self.view.hide_tip()
            return
        dec_v = reading_decimals(a=a.x0, b=a.x1)
        dec_i = reading_decimals(a=a.y0, b=a.y1)
        text = f"{fmt_fixed(v=a.px_to_x(sx), decimals=dec_v)} V,  {fmt_fixed(v=a.py_to_y(sy), decimals=dec_i)} mA"
        self.view.show_tip(text=text, vp_pos=vp_pos)

    def _resistor_line_points(self):
        """Scene endpoints of the resistor-loaded line: (0 V, B+/Ra mA) to (B+ V, 0 mA)."""
        a = self.doc.axes
        ra, b = self.doc.load_line["ra_kohm"], self.doc.load_line["b_plus_v"]
        return QPointF(a.x_to_px(0.0), a.y_to_py(b / ra)), QPointF(a.x_to_px(b), a.y_to_py(0.0))

    # ------------------------------------------------------ Max power curve
    def graph_max_power_curve(self):
        if self.state != State.TEMPLATE_EDIT or self.image is None or self.doc.axes is None:
            return
        vals = ask_numbers(
            parent=self,
            title="Graph max power curve",
            fields=[("Max plate dissipation (watts):", "")],
            positive=True,
        )
        if vals is None:
            return
        watts = vals[0]
        self.doc.power_watts = watts  # only one max power curve at a time; replaces any existing one
        self.doc.power_visible = True
        self._commit(message=f"Max power curve set to {watts:g} W.")

    def clear_power_curves(self):
        if self.state != State.TEMPLATE_EDIT or self.doc.power_watts is None:
            return
        self.doc.power_watts = None
        self.doc.power_visible = True
        self._commit()

    def toggle_axes_visible(self):
        """Right-click menu: show or hide the axes (and their ticks and labels)."""
        if self.state == State.EMPTY or self.doc.axes is None:
            return
        self.doc.axes_visible = not self.doc.axes_visible
        self._commit(message="Axes shown." if self.doc.axes_visible else "Axes hidden.")

    def toggle_power_visible(self):
        """Right-click menu: show or hide the max power curve."""
        if self.state == State.EMPTY or self.doc.power_watts is None:
            return
        self.doc.power_visible = not self.doc.power_visible
        self._commit(
            message="Max power curve shown." if self.doc.power_visible else "Max power curve hidden."
        )

    def _show_context_menu(self, global_pos):
        """Right-click menu, available anywhere on the image. Show / hide are offered in both
        TemplateEdit and LoadLineEdit; defining and removing only in TemplateEdit."""
        if self.state == State.EMPTY or self.image is None or self._pick_step is not None:
            return
        d = self.doc
        menu = QMenu(self)
        if d.axes is not None:
            self._add_action(
                menu=menu, text="Hide axes" if d.axes_visible else "Show axes",
                slot=self.toggle_axes_visible,
            )
        if d.power_watts is not None:
            self._add_action(
                menu=menu, text="Hide max power curve" if d.power_visible else "Show max power curve",
                slot=self.toggle_power_visible,
            )
        if self.state == State.TEMPLATE_EDIT:
            if not menu.isEmpty():
                menu.addSeparator()
            if d.axes is None:
                self._add_action(menu=menu, text="Define Axes", slot=self.start_define_axes)
            else:
                self._add_action(menu=menu, text="Remove Axes", slot=self.remove_axis_definitions)
                if d.power_watts is None:
                    self._add_action(
                        menu=menu, text="Graph max power curve", slot=self.graph_max_power_curve
                    )
                else:
                    self._add_action(
                        menu=menu, text="Remove max power curve", slot=self.clear_power_curves
                    )
        if not menu.isEmpty():
            menu.exec(global_pos)

    def clear_load_line(self):
        if self.state != State.LOAD_LINE_EDIT or self.doc.load_line is None:
            return
        self.doc.load_line = None
        self._commit(message="DC load line cleared.")

    # ------------------------------------------------------- DC load lines
    def _enter_load_line_edit(self):
        """Drawing a load line moves TemplateEdit -> LoadLineEdit (before any dialog is shown).
        Returns False if a load line can't be drawn in the current state."""
        if self.state == State.EMPTY or self.image is None or self.doc.axes is None:
            return False
        if self.state == State.TEMPLATE_EDIT and not self._leave_template_edit():
            return False
        return True

    def _leave_template_edit(self):
        """TemplateEdit -> LoadLineEdit. Offers to save a modified template first; from then on
        the document is an untitled load line graph until it is saved. Returns False if the
        user cancelled (or cancelled the save), in which case nothing changes."""
        unsaved = self.doc.modified
        if unsaved:
            answer = QMessageBox.question(
                self,
                "Save template?",
                f"{self.doc.title_name} has been modified.\n"
                "Do you want to save it as a template before drawing a load line?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                return False
            if answer == QMessageBox.StandardButton.Save:
                self.save()
                if self.doc.modified:
                    return False  # the save was cancelled or failed
                unsaved = False
            else:
                self.doc.base_template = None  # the saved template (if any) no longer matches
        self.doc.title_name = UNTITLED_GRAPH
        self._set_state(State.LOAD_LINE_EDIT)
        # Template changes that weren't saved are carried into the new load line graph
        self._set_modified(unsaved)
        return True

    def _ask_and_set_load_line(self, title, fields, make_line, message):
        """Shared by both load line commands: enter LoadLineEdit, ask for the values, store the
        line built by make_line(values), and report message(values)."""
        if not self._enter_load_line_edit():
            return
        vals = ask_numbers(parent=self, title=title, fields=fields, positive=True)
        if vals is None:
            return
        self.doc.load_line = make_line(vals)
        self._commit(message=message(vals))

    def draw_resistor_load_line(self):
        self._ask_and_set_load_line(
            title="Resistor Loaded DC Load Line",
            fields=[(f"Ra (k{OHM}):", ""), ("B+ voltage (V):", "")],
            make_line=lambda v: {"kind": "resistor", "ra_kohm": v[0], "b_plus_v": v[1]},
            message=lambda v: f"DC load line drawn: Ra = {v[0]:g} k{OHM}, B+ = {v[1]:g} V.",
        )

    def draw_constant_current_load_line(self):
        self._ask_and_set_load_line(
            title="Constant Current DC Load Line",
            fields=[("Current (mA):", "")],
            make_line=lambda v: {"kind": "current", "current_ma": v[0]},
            message=lambda v: f"Constant current load line drawn at {v[0]:g} mA.",
        )

    # ------------------------------------------------------------- Drawing
    def _font_px(self):
        if self.image is None:
            return 12
        return max(10, int(min(self.image.width(), self.image.height()) / 45))

    def _font(self, bold=False):
        f = QFont()
        f.setPixelSize(self._font_px())
        f.setBold(bold)
        return f

    @staticmethod
    def _cosmetic_pen(color, width):
        pen = QPen(color)
        pen.setCosmetic(True)  # constant on-screen width at any zoom
        pen.setWidthF(width)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        return pen

    def _overlay_text(self, text, color=AXIS_COLOR, bold=False):
        t = QGraphicsSimpleTextItem(text)
        t.setFont(self._font(bold))
        t.setBrush(QBrush(color))
        t.setZValue(3)
        self.scene.addItem(t)
        self._overlay_items.append(t)
        return t

    def _overlay_line(self, x1, y1, x2, y2, pen):
        item = self.scene.addLine(x1, y1, x2, y2, pen)
        item.setZValue(2)
        self._overlay_items.append(item)
        return item

    def redraw_overlays(self):
        """Rebuild every overlay from the document state."""
        for it in self._overlay_items:
            if it.scene() is not None:
                self.scene.removeItem(it)
        self._overlay_items.clear()
        if self.image is None or self.doc.axes is None:
            return
        if self.doc.power_watts is not None and self.doc.power_visible:
            self._draw_power_curve(self.doc.power_watts)
        if self.doc.load_line is not None:
            self._draw_load_line()
        if self.doc.axes_visible:
            self._draw_axes()

    def _draw_axes(self):
        a = self.doc.axes
        pen = self._cosmetic_pen(color=AXIS_COLOR, width=1.5)
        self._overlay_line(x1=a.ox, y1=a.oy, x2=a.x1_px, y2=a.oy, pen=pen)
        self._overlay_line(x1=a.ox, y1=a.oy, x2=a.ox, y2=a.y1_px, pen=pen)

        fpx = self._font_px()
        tick = fpx * 0.45
        pad = fpx * 0.3

        # X ticks hang below the axis, labels centered under them; Y ticks stick out to the
        # left, labels right-aligned against them.
        x_label_h = self._draw_ticks(
            values=tick_values(a=a.x0, b=a.x1),
            geometry=lambda v, br: (
                (a.x_to_px(v), a.oy, a.x_to_px(v), a.oy + tick),
                (a.x_to_px(v) - br.width() / 2, a.oy + tick + pad),
            ),
            extent=lambda br: br.height(),
            pen=pen,
        )
        y_label_w = self._draw_ticks(
            values=tick_values(a=a.y0, b=a.y1),
            geometry=lambda v, br: (
                (a.ox - tick, a.y_to_py(v), a.ox, a.y_to_py(v)),
                (a.ox - tick - pad - br.width(), a.y_to_py(v) - br.height() / 2),
            ),
            extent=lambda br: br.width(),
            pen=pen,
        )

        t = self._overlay_text(text=X_UNITS, bold=True)
        br = t.boundingRect()
        t.setPos((a.ox + a.x1_px) / 2 - br.width() / 2, a.oy + tick + pad + x_label_h + pad)

        t = self._overlay_text(text=Y_UNITS, bold=True)
        br = t.boundingRect()
        cx = a.ox - tick - pad - y_label_w - pad - br.height() / 2
        cy = (a.oy + a.y1_px) / 2
        t.setRotation(-90)  # rotates about the item's top-left corner
        t.setPos(cx - br.height() / 2, cy + br.width() / 2)

    def _add_clipped(self, clip, z, make_child, pen):
        """Add an overlay item (made by make_child(parent)) that is clipped to the rectangle
        `clip`: an invisible rectangle with "clips children" set, holding the item as its child."""
        clip_item = QGraphicsRectItem(clip)
        clip_item.setPen(QPen(Qt.PenStyle.NoPen))
        clip_item.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        clip_item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemClipsChildrenToShape, True)
        clip_item.setZValue(z)
        child = make_child(clip_item)
        child.setPen(pen)
        self.scene.addItem(clip_item)
        self._overlay_items.append(clip_item)
        return clip_item

    def _overlay_label(self, text, color, position):
        """Add a text label at position(label_rect) -> (x, y). Labels are not clipped to the
        axes rectangle; they are only kept on the image."""
        t = self._overlay_text(text=text, color=color)
        br = t.boundingRect()
        x, y = position(br)
        w, h = self.image.width(), self.image.height()
        t.setPos(max(0.0, min(x, w - br.width())), max(0.0, min(y, h - br.height())))
        return t

    def _draw_ticks(self, values, geometry, extent, pen):
        """Draw a tick and its number label for each value. geometry(v, label_rect) gives the
        tick line (x1, y1, x2, y2) and the label position (x, y). Returns the largest
        extent(label_rect) among the labels."""
        biggest = 0.0
        for v in values:
            t = self._overlay_text(text=f"{v:.10g}")
            br = t.boundingRect()
            line, pos = geometry(v, br)
            self._overlay_line(*line, pen)
            t.setPos(*pos)
            biggest = max(biggest, extent(br))
        return biggest

    def _plot_clip_rect(self):
        """The rectangle defined by the points clicked when defining the axes (origin and the
        X and Y reference points). Load lines and max power curves are clipped to it."""
        a = self.doc.axes
        return QRectF(QPointF(a.ox, a.oy), QPointF(a.x1_px, a.y1_px)).normalized()

    def _draw_load_line(self):
        """Draw the DC load line, clipped to the axes rectangle."""
        a = self.doc.axes
        ll = self.doc.load_line
        clip = self._plot_clip_rect()
        if clip.isEmpty():
            return
        if ll["kind"] == "resistor":
            # Ohm's law: I(mA) = (B+ - V) / Ra(kOhm), from (0 V, B+/Ra) to (B+ V, 0 mA)
            p1, p2 = self._resistor_line_points()
        else:
            y = a.y_to_py(ll["current_ma"])
            p1 = QPointF(clip.left(), y)
            p2 = QPointF(clip.right(), y)

        self._add_clipped(
            clip=clip, z=2, make_child=lambda parent: QGraphicsLineItem(QLineF(p1, p2), parent),
            pen=self._cosmetic_pen(color=LOAD_LINE_COLOR, width=LOAD_LINE_WIDTH),
        )

        # Label (not clipped to the axes rectangle; only kept on the image)
        seg = clip_segment(
            x1=p1.x(), y1=p1.y(), x2=p2.x(), y2=p2.y(), left=clip.left(), top=clip.top(), right=clip.right(), bottom=clip.bottom()
        )
        if seg is None:
            return  # no part of the line is inside the axes rectangle
        pad = self._font_px() * 0.3
        if ll["kind"] == "resistor":
            # just above and to the right of the midpoint of the visible part of the line
            self._overlay_label(
                text=f"Rp = {ll['ra_kohm']:g} k{OHM}", color=LOAD_LINE_COLOR,
                position=lambda br: ((seg[0] + seg[2]) / 2 + pad, (seg[1] + seg[3]) / 2 - pad - br.height()),
            )
        else:
            # above the right-hand end of the line
            self._overlay_label(
                text=f"Ip = {ll['current_ma']:g} mA", color=LOAD_LINE_COLOR,
                position=lambda br: (seg[2] - br.width() - pad, seg[3] - pad - br.height()),
            )

    def _draw_power_curve(self, watts):
        """Draw I(mA) = 1000 * P / V, clipped to the axes rectangle (the label is not clipped)."""
        a = self.doc.axes
        w, h = self.image.width(), self.image.height()
        clip = self._plot_clip_rect()
        if clip.isEmpty():
            return

        limit = 20.0 * max(w, h)
        path = QPainterPath()
        started = False
        last_visible = None
        x = clip.left()
        step = 0.5
        while x <= clip.right() + step:
            v = a.px_to_x(x)
            if v > 0:
                py = max(-limit, min(limit, a.y_to_py(1000.0 * watts / v)))
                if not started:
                    path.moveTo(x, py)
                    started = True
                else:
                    path.lineTo(x, py)
                if clip.contains(QPointF(x, py)):
                    last_visible = (x, py)
            else:
                started = False
            x += step

        self._add_clipped(
            clip=clip, z=1, make_child=lambda parent: QGraphicsPathItem(path, parent),
            pen=self._cosmetic_pen(color=POWER_CURVE_COLOR, width=POWER_CURVE_WIDTH),
        )

        if last_visible is not None:
            pad = self._font_px() * 0.3
            self._overlay_label(
                text=f"{watts:g} W max", color=QColor(150, 150, 150),
                position=lambda br: (last_visible[0] - br.width() - pad, last_visible[1] + pad),
            )

    # ------------------------------------------------------------ Templates
    def _save_kind(self):
        """The kind of file the current state saves: a template in TemplateEdit, a load line
        graph in LoadLineEdit."""
        return TEMPLATE_FILE if self.state == State.TEMPLATE_EDIT else GRAPH_FILE

    def save(self):
        """File > Save: write to the file this document already has a name for, without asking;
        an untitled document asks for a name first (like Save As)."""
        if not self._can_save():
            return
        path = self.doc.file_paths.get(self._save_kind().key)
        if path:
            self._save_to(path=path)
        else:
            self.save_as()

    def save_as(self):
        """File > Save As: ask for a file name (warning before replacing an existing file)."""
        if not self._can_save_as():
            return
        kind = self._save_kind()
        default = self.doc.file_paths.get(kind.key, "")
        path, _ = QFileDialog.getSaveFileName(self, kind.save_title, default, kind.file_filter)
        if not path:
            return
        if not path.lower().endswith(kind.ext):
            # The dialog only checked for the name as typed, so check the final name here
            path += kind.ext
            if os.path.exists(path) and not self._confirm_replace(path=path):
                return
        self._save_to(path=path)

    def _confirm_replace(self, path):
        answer = QMessageBox.question(
            self,
            "Save As",
            f"{os.path.basename(path)} already exists.\nDo you want to replace it?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _save_to(self, path):
        kind = self._save_kind()
        if not self._write_json(path=path, data=self.doc.to_dict(kind), what=kind.key):
            return
        self.doc.file_paths[kind.key] = path
        self.doc.title_name = os.path.basename(path)  # the file saved last is shown in the title
        if kind is TEMPLATE_FILE:
            self.doc.base_template = os.path.abspath(path)  # later .pcg files are based on it
        self._add_recent(path)  # a file you just saved goes on the recent list too
        self._set_modified(False)
        self.statusBar().showMessage(f"Saved: {path}")

    def _write_json(self, path, data, what):
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
        except OSError as exc:
            QMessageBox.warning(self, "Save failed", f"Could not save {what}:\n{exc}")
            return False
        return True

    def _load_referenced_image(self, data):
        """Load the image a template / .pcg file refers to, from exactly the stored path, and
        check it against the stored checksum.
        Returns (path, sha256, QImage), or None if the image is missing or the checksum differs
        (the user has been told). Raises OSError / ValueError for unreadable files."""
        stored = str(data["image_path"])
        expected = str(data["image_sha256"])
        if not os.path.isfile(stored):
            QMessageBox.warning(self, "Image not found", f"The graph image was not found:\n{stored}")
            return None
        actual = file_sha256(stored)
        if actual.lower() != expected.lower():
            QMessageBox.warning(
                self,
                "Image checksum failure",
                "The image file doesn't match the one this file was created with "
                "(its SHA-256 checksum is different; the image has been changed or replaced):\n"
                f"{stored}\n\n"
                f"checksum stored in file: {expected}\n"
                f"checksum of image file:  {actual}",
            )
            return None
        return stored, actual, read_image_file(stored)

    def _open_saved(self, kind, path):
        """Open a template or a .pcg graph file (kind says which)."""

        def fail(detail):
            QMessageBox.warning(
                self, "Open failed", f"Could not open {kind.key}:\n{path}\n\n{detail}"
            )

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except OSError as exc:
            fail(f"The file could not be read: {exc}")
            return
        except ValueError as exc:  # includes JSON syntax errors and bad UTF-8
            fail(f"The file is not valid JSON: {exc}")
            return

        problems = validate_document(data=data, kind=kind)
        if problems:
            fail("The file is invalid:\n" + "\n".join(f"  - {p}" for p in problems))
            return

        try:
            located = self._load_referenced_image(data)
            if located is None:
                return  # image missing or checksum failure (already reported)
            _, image_sha, img = located
            doc = Document.from_dict(data=data, kind=kind, path=path)
            doc.image_sha256 = image_sha  # the checksum as computed (lower case)
        except (OSError, ValueError) as exc:
            fail(f"The file's data could not be used: {exc}")
            return
        except Exception as exc:  # a bug in the program, not a bad file: say where
            frame = traceback.extract_tb(exc.__traceback__)[-1]
            fail(
                f"Unexpected program error: {type(exc).__name__}: {exc}\n"
                f"(in {frame.name}, line {frame.lineno})"
            )
            return
        if not self._maybe_save():  # offer to save the file being replaced
            return

        try:
            self.doc = doc
            self._set_image(img)  # the title shows the file just opened
            self.redraw_overlays()
            self._set_state(kind.open_state)  # templates and .pcg files open into LoadLineEdit
            self._add_recent(path)
            self.statusBar().showMessage(f"{kind.key.capitalize()} opened: {path}")
        except Exception as exc:  # a bug in the program, not a bad file: say where
            frame = traceback.extract_tb(exc.__traceback__)[-1]
            fail(
                f"Unexpected program error while displaying the file: {type(exc).__name__}: {exc}\n"
                f"(in {frame.name}, line {frame.lineno})"
            )


def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
