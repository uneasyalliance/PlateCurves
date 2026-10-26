"""The DC load line commands: drawing a load line, clearing it, and choosing its operating point. It belongs to
`GraphMode`, which checks that the commands are allowed.

`LoadLineTool(host)`: the host (the main window) is also the parent of the dialogs and provides
`doc`, `view`, `commit(message=)`, `show_status_message(text)`, `show_prompt(text)`, `clear_prompt()` and
`redraw_overlays()`. The view tells where scene points
are in its viewport (`viewport_point(x, y)`, as (x, y) in pixels) and shows the cross-hair pointer
(`set_picking(on=, small_cursor=)`).

Positions given to the tool are viewport pixels, (x, y). The operating point is always on the load line: a position is
turned into the nearest point of the part of the line inside the plot rectangle."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from . import STR
from .aliases import Point
from . import grid_rules
from .dialogs import ask_numbers, show_notice
from .geometry import point_segment_distance, segment_fraction
from .load_line_model import LoadLine
from .style import OPERATING_HIT_PIXELS, LOAD_LINE_GLOW_REACH, LOAD_LINE_WIDTH

if TYPE_CHECKING:
    from .main_window import MainWindow

# How close (screen pixels from the middle of the line) the pointer must be to count as on the load line:
# as far as the glow shown around the line reaches
NEAR_LINE_PIXELS = LOAD_LINE_WIDTH / 2 + LOAD_LINE_GLOW_REACH


class LoadLineTool:
    def __init__(self, host: MainWindow) -> None:
        self.host = host
        self.highlighted = False  # the pointer is on the load line: it is drawn brighter
        self.picking = False  # the operating point is being chosen with the pointer
        self.preview: float | None = None  # plate voltage where a click would put the operating point

    def _line(self) -> LoadLine | None:
        return self.host.doc.load_line

    def reset(self) -> None:
        """Drop a operating point being chosen (called before the scene is cleared and when the mode is left)."""
        if self.picking:
            self.picking = False
            self.preview = None
            self.host.view.set_picking(on=False)
            self.host.clear_prompt()
            self.host.update_menus()

    def clear(self) -> None:
        self.highlighted = False
        self.reset()
        self.host.doc.load_line = None
        self.host.commit(message=STR.LOAD_LINE_MSG_DELETED)

    # ---- the pointer and the line
    def update_near(self, here: Point | None) -> None:
        """The pointer moved to viewport position `here` ((x, y) in pixels; None = it left the view):
        show the glow around the load line while it is within NEAR_LINE_PIXELS of it, which is also when the
        right-click menu is the load line's."""
        on_line = here is not None and self.near(here)
        if on_line != self.highlighted:
            self.highlighted = on_line
            self.host.redraw_overlays()

    def _viewport_part(self) -> tuple[Point, Point] | None:
        """The ends, in viewport pixels, of the part of the load line inside the plot rectangle (None if the
        line is not there or none of it is inside)."""
        doc, view = self.host.doc, self.host.view
        line, axes = doc.load_line, doc.axes
        if line is None or axes is None:
            return None

        part = line.visible_part(axes)
        if part is None:
            return None

        (v1, i1), (v2, i2) = part
        return (view.viewport_point(*axes.to_image(volts=v1, ma=i1)),
                view.viewport_point(*axes.to_image(volts=v2, ma=i2)))

    def viewport_ends(self) -> tuple[Point, Point] | None:
        """The ends, in viewport pixels, of the part of the load line inside the plot rectangle (None if none)."""
        return self._viewport_part()

    def near(self, here: Point) -> bool:
        """True if the viewport position `here` ((x, y) in pixels) is within NEAR_LINE_PIXELS of the part
        of the load line that is drawn (the part inside the plot rectangle)."""
        ends = self._viewport_part()
        if ends is None:
            return False

        return point_segment_distance(point=here, start=ends[0], end=ends[1]) <= NEAR_LINE_PIXELS

    # ---- the operating point
    def snapped(self, here: Point) -> float | None:
        """The plate voltage of the point of the visible part of the load line nearest to the viewport position
        `here`."""
        ends = self._viewport_part()
        line, axes = self._line(), self.host.doc.axes
        if ends is None or line is None or axes is None:
            return None

        fraction = segment_fraction(point=here, start=ends[0], end=ends[1])
        return line.volts_at_fraction(axes=axes, fraction=fraction)

    def near_operating_point(self, here: Point) -> bool:
        """True if the viewport position `here` is within OPERATING_HIT_PIXELS of the operating point's dot."""
        line, axes = self._line(), self.host.doc.axes
        if line is None or line.operating_point_plate_V is None or axes is None:
            return False

        plate_V = line.operating_point_plate_V
        dot = self.host.view.viewport_point(*axes.to_image(volts=plate_V, ma=line.current_at(plate_V)))
        return abs(here[0] - dot[0]) <= OPERATING_HIT_PIXELS and abs(here[1] - dot[1]) <= OPERATING_HIT_PIXELS

    def operating_tooltip(self, here: Point) -> str | None:
        """The readout shown while the pointer is on the operating point's dot (None elsewhere)."""
        line, axes = self._line(), self.host.doc.axes
        plate_V = line.operating_point_plate_V if line is not None else None
        if line is None or plate_V is None or axes is None or not self.near_operating_point(here):
            return None

        return STR.OPERATING_TOOLTIP.format(reading=line.text(axes=axes, plate_V=plate_V))

    def start_pick(self) -> None:
        """Select operating point: the pointer becomes a cross-hair and the next click chooses the point."""
        if self._viewport_part() is None:
            return  # no load line, or none of it is in the plot

        self.picking = True
        self.highlighted = False
        self.host.view.set_picking(on=True, small_cursor=True)
        self.host.show_prompt(STR.OPERATING_PICK_PROMPT)
        self.host.update_menus()

    def cancel_pick(self, message: str | None) -> bool:
        """Esc (or another command) while picking. Returns False if nothing was being picked."""
        if not self.picking:
            return False

        self.reset()
        self.host.redraw_overlays()
        if message:
            self.host.show_status_message(message)
        return True

    def on_pick_hover(self, here: Point) -> None:
        """The pointer moved while picking: show where the point would go."""
        self._set_preview(self.snapped(here))

    def pointer_left(self) -> None:
        """The pointer left the view while picking: the preview goes."""
        if self.picking:
            self._set_preview(None)

    def _set_preview(self, preview: float | None) -> None:
        if preview != self.preview:
            self.preview = preview
            self.host.redraw_overlays()

    def on_pick_click(self, here: Point) -> None:
        """A click at viewport position `here` while picking: the operating point goes to the nearest point of the
        line."""
        plate_V = self.snapped(here)
        if plate_V is None:
            return

        self.reset()
        self.set_operating_point(plate_V)

    def set_operating_here(self, here: Point) -> None:
        """Right-click menu: the operating point goes to the point of the line nearest to viewport position `here`."""
        plate_V = self.snapped(here)
        if plate_V is not None:
            self.set_operating_point(plate_V)

    def set_operating_point(self, plate_V: float) -> None:
        """Make the point of the load line at plate voltage `plate_V` the operating point, replacing any earlier
        one."""
        line, axes = self._line(), self.host.doc.axes
        if line is None or axes is None:
            return

        line.operating_point_plate_V = plate_V
        self.host.commit(message=STR.OPERATING_MSG_SET.format(reading=line.text(axes=axes, plate_V=plate_V)))
        if grid_rules.operating_misplaced(line):
            show_notice(parent=self.host, title=STR.GRID_POPUP_TITLE, message=STR.GRID_OPERATING_BETWEEN)

    def ask_operating_by_current(self) -> None:
        """Ask for the plate current and put the operating point at that current on the (resistor) load line. The
        current has to be one the visible part of the line passes through."""
        line, axes = self._line(), self.host.doc.axes
        if line is None or axes is None or line.is_constant_current():
            return

        span = line.visible_ma_range(axes)
        if span is None:
            return

        low, high = span

        def reachable(v: list[float]) -> str | None:
            if low <= v[0] <= high:
                return None

            return STR.OPERATING_BY_CURRENT_RANGE.format(low=low, high=high, unit=STR.UNIT_MILLIAMP)

        vals = ask_numbers(
                parent=self.host,
                title=STR.OPERATING_BY_CURRENT_TITLE,
                fields=[(STR.OPERATING_BY_CURRENT_FIELD.format(unit=STR.UNIT_MILLIAMP), "")],
                positive=True,
                check=reachable)
        if vals is None:
            return

        self.set_operating_point(line.volts_at_ma(plate_mA=vals[0]))

    def remove_operating_point(self) -> None:
        line = self._line()
        if line is None or line.operating_point_plate_V is None:
            return

        line.operating_point_plate_V = None
        self.host.commit(message=STR.OPERATING_MSG_REMOVED)

    # ---- the grid tangents
    def toggle_grid_labels(self) -> None:
        """Show or hide the grid tangent labels next to the ticks."""
        line = self._line()
        if line is None or not line.grid_tangents:
            return

        line.grid_labels_shown = not line.grid_labels_shown
        shown = line.grid_labels_shown
        self.host.commit(message=STR.GRID_MSG_LABELS_SHOWN if shown else STR.GRID_MSG_LABELS_HIDDEN)

    def remove_grid_tangents(self) -> None:
        """Remove every grid tangent."""
        line = self._line()
        if line is None or not line.grid_tangents:
            return

        line.grid_tangents = []
        line.grid_labels_shown = True  # (back to the default)
        self.host.commit(message=STR.GRID_MSG_REMOVED)

    # ---- drawing the line
    def _off_graph_problem(self, line: LoadLine) -> str | None:
        """The warning for a load line that would not show on the graph (None if it would)."""
        axes = self.host.doc.axes
        assert axes is not None
        if line.is_visible(axes):
            return None

        if line.is_constant_current():
            _, low, _, high = axes.data_range()
            return STR.LOAD_LINE_OFF_GRAPH_CURRENT.format(low=low, high=high, unit=STR.UNIT_MILLIAMP)

        return STR.LOAD_LINE_OFF_GRAPH

    def draw_resistor(self) -> None:
        self._ask_and_set(
                title=STR.LOAD_LINE_RESISTOR_TITLE,
                fields=[(STR.LOAD_LINE_RESISTOR_RA.format(unit=STR.UNIT_KILOHM), ""),
                        (STR.LOAD_LINE_RESISTOR_B_PLUS.format(unit=STR.UNIT_VOLT), "")],
                make_line=lambda v: LoadLine.resistor(ra_kohm=v[0], b_plus_v=v[1]),
                message=lambda v: STR.LOAD_LINE_RESISTOR_DRAWN.format(ra=STR.kilohms(v[0]), b_plus=STR.volts(v[1])))

    def draw_constant_current(self) -> None:
        self._ask_and_set(
                title=STR.LOAD_LINE_CONSTANT_TITLE,
                fields=[(STR.LOAD_LINE_CONSTANT_CURRENT.format(unit=STR.UNIT_MILLIAMP), "")],
                make_line=lambda v: LoadLine.constant_current(current_ma=v[0]),
                message=lambda v: STR.LOAD_LINE_CONSTANT_DRAWN.format(current=STR.milliamps(v[0])))

    def _ask_and_set(
            self,
            title: str,
            fields: list[tuple[str, str]],  # (label, default text) of each box
            make_line: Callable[[list[float]], LoadLine],
            message: Callable[[list[float]], str]) -> None:
        """Shared by both drawing commands: ask for the values, store the
        line built by make_line(values), and report message(values). A new line has no operating point."""
        vals = ask_numbers(
                parent=self.host,
                title=title,
                fields=fields,
                positive=True,
                check=lambda values: self._off_graph_problem(make_line(values)))
        if vals is None:
            return

        self.reset()
        self.host.doc.load_line = make_line(vals)
        self.host.commit(message=message(vals))
