"""The DC load line commands: drawing a load line and clearing it. It belongs to `LoadLineMode`, which
checks that the commands are allowed (and moves to Load Line mode from Template mode first).

`LoadLineTool(host)`: the host (the main window) is also the parent of the dialogs and provides
`doc`, `view`, `commit(message=)` and `redraw_overlays()`. The view tells where scene points are in its
viewport (`viewport_point(x, y)`, as (x, y) in pixels)."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from .aliases import Point
from .constants import OHM
from .dialogs import ask_numbers
from .geometry import clip_segment, point_segment_distance
from .style import LOAD_LINE_GLOW_REACH, LOAD_LINE_WIDTH

if TYPE_CHECKING:
    from .main_window import MainWindow

# How close (screen pixels from the middle of the line) the pointer must be to count as on the load line:
# as far as the glow shown around the line reaches
NEAR_LINE_PIXELS = LOAD_LINE_WIDTH / 2 + LOAD_LINE_GLOW_REACH


class LoadLineTool:
    def __init__(self, host: MainWindow) -> None:
        self.host = host
        self.highlighted = False  # the pointer is on the load line: it is drawn brighter

    def clear(self) -> None:
        self.highlighted = False
        self.host.doc.load_line = None
        self.host.commit(message="DC load line deleted.")

    def update_near(self, here: Point | None) -> None:
        """The pointer moved to viewport position `here` ((x, y) in pixels; None = it left the view):
        show the glow around the load line while it is within NEAR_LINE_PIXELS of it, which is also when the
        right-click menu is the load line's."""
        on_line = here is not None and self.near(here)
        if on_line != self.highlighted:
            self.highlighted = on_line
            self.host.redraw_overlays()

    def near(self, here: Point) -> bool:
        """True if the viewport position `here` ((x, y) in pixels) is within NEAR_LINE_PIXELS of the part
        of the load line that is drawn (the part inside the plot rectangle)."""
        doc, view = self.host.doc, self.host.view
        if doc.load_line is None or doc.axes is None:
            return False

        axes = doc.axes
        (v1, i1), (v2, i2) = doc.load_line_data_ends()
        x_lo, y_lo, x_hi, y_hi = axes.data_range()
        seg = clip_segment(
                x1=v1,
                y1=i1,
                x2=v2,
                y2=i2,
                left=x_lo,
                top=y_lo,
                right=x_hi,
                bottom=y_hi)
        if seg is None:
            return False

        start = view.viewport_point(*axes.to_image(volts=seg[0], ma=seg[1]))
        end = view.viewport_point(*axes.to_image(volts=seg[2], ma=seg[3]))
        return point_segment_distance(point=here, start=start, end=end) <= NEAR_LINE_PIXELS

    def draw_resistor(self) -> None:
        self._ask_and_set(
                title="Resistor Loaded DC Load Line",
                fields=[(f"Ra (k{OHM}):", ""), ("B+ voltage (V):", "")],
                make_line=lambda v: {"kind": "resistor", "ra_kohm": v[0], "b_plus_v": v[1]},
                message=lambda v: f"DC load line drawn: Ra = {v[0]:g} k{OHM}, B+ = {v[1]:g} V.")

    def draw_constant_current(self) -> None:
        self._ask_and_set(
                title="Constant Current DC Load Line",
                fields=[("Current (mA):", "")],
                make_line=lambda v: {"kind": "current", "current_ma": v[0]},
                message=lambda v: f"Constant current load line drawn at {v[0]:g} mA.")

    def _ask_and_set(
            self,
            title: str,
            fields: list[tuple[str, str]],  # (label, default text) of each box
            make_line: Callable[[list[float]], dict],
            message: Callable[[list[float]], str]) -> None:
        """Shared by both drawing commands: ask for the values, store the
        line built by make_line(values), and report message(values)."""
        vals = ask_numbers(
                parent=self.host,
                title=title,
                fields=fields,
                positive=True)
        if vals is None:
            return

        self.host.doc.load_line = make_line(vals)
        self.host.commit(message=message(vals))
