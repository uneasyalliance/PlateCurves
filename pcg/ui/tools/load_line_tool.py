#
#  load_line_tool.py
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
from typing import TYPE_CHECKING, NamedTuple

from ... import strings as STR
from ...core import grid_rules, operating_params
from ...core.aliases import DataPoint, Segment, ViewportPoint
from ...core.ac_load_line import AcLoadLine
from ..dialogs import NumberField, OneOfField, ask_numbers, ask_numbers_or_extra, ask_one_of, show_notice
from ...core.geometry import point_segment_distance, segment_fraction
from ...core.load_line_model import LoadLine
from ...core.operating_params import Span
from ...core.tangent_line import LoadLineKind, TangentLine, tangent_line_of, tangent_lines
from ...calc.swing_limits import dynamic_line, maximum_swing_plate_V
from ...calc.tube_calc import small_signal
from ...presentation import distortion_data
from ...presentation.graph_data import distortion_estimate, distortion_possible
from ..level_dialog import ask_signal_level
from ..style import OPERATING_HIT_PIXELS, LOAD_LINE_GLOW_REACH, LOAD_LINE_WIDTH

if TYPE_CHECKING:
    from ..main_window import MainWindow

# How close (screen pixels from the middle of the line) the pointer must be to count as on the load line:
# as far as the glow shown around the line reaches
NEAR_LINE_PIXELS = LOAD_LINE_WIDTH / 2 + LOAD_LINE_GLOW_REACH

# Where the DC and the AC line are both within NEAR_LINE_PIXELS of the pointer, and their distances from it differ by
# less than this (the width of a line), they are drawn on top of each other there: the pointer is on both
SAME_PLACE_PIXELS = LOAD_LINE_WIDTH


class OperatingParameter(NamedTuple):
    """One of the things the operating point can be set by, with how its popup box is written."""
    parameter: operating_params.Parameter
    label: str  # the box's label, with a {unit} place
    unit: str
    show: Callable[[float], str]  # a value with its unit, scaled
    present: float | None  # its value at the operating point now (in `unit`)


class LoadLineTool:
    def __init__(self, host: MainWindow) -> None:
        self._host = host
        self.highlighted = False  # the pointer is on the DC load line: it is drawn brighter
        self.ac_highlighted = False  # the pointer is on the AC load line
        self.picking = False  # the operating point is being chosen with the pointer
        self.preview: float | None = None  # plate voltage where a click would put the operating point

    def _line(self) -> LoadLine | None:
        return self._host.doc.load_line

    def operating_locked(self) -> bool:
        """True while an AC load line goes through the operating point (see `LoadLine.operating_locked`)."""
        line = self._line()
        return line is not None and line.operating_locked()

    def operating_chosen(self) -> bool:
        """True if there is a line whose operating point the user chooses (a line with a cathode resistor has a
        calculated one)."""
        line = self._line()
        return line is not None and not line.has_cathode_resistor()

    def reset(self) -> None:
        """Drop an operating point being chosen (called before the scene is cleared and when the mode is exited)."""
        if self.picking:
            self.picking = False
            self.preview = None
            self._host.view.set_picking(on=False)
            self._host.clear_prompt()
            self._host.update_menus()

    def clear(self) -> None:
        self.highlighted = self.ac_highlighted = False
        self.reset()
        self._host.doc.load_line = None
        self._host.commit(message=STR.LINE_MSG_REMOVED.format(line=STR.LINE_DC))

    # ---- the pointer and the line
    def update_near(self, here: ViewportPoint | None) -> None:
        """The pointer moved to viewport position `here` ((x, y) in pixels; None = it left the view):
        show the glow around the load line (or lines: `lines_at`) the pointer is on, which are also the lines the
        right-click menu is for."""
        on_lines = () if here is None else self.lines_at(here)
        dc, ac = LoadLineKind.DC in on_lines, LoadLineKind.AC in on_lines
        if (dc, ac) != (self.highlighted, self.ac_highlighted):
            self.highlighted, self.ac_highlighted = dc, ac
            self._host.redraw_overlays()

    def _viewport_part(self) -> Segment[ViewportPoint] | None:
        """The ends, in viewport pixels, of the part of the load line inside the plot rectangle (None if the
        line is not there or none of it is inside)."""
        line = self._line()
        if line is None:
            return None

        return self.ends_on(tangent_lines(line)[0])

    def ends_on(self, line: TangentLine) -> Segment[ViewportPoint] | None:
        """The ends, in viewport pixels, of the part of this line (the DC or the AC load line) inside the plot
        rectangle (None if none of it is inside)."""
        doc, view = self._host.doc, self._host.view
        axes = doc.axes
        if axes is None:
            return None

        part = line.visible_part(axes)
        if part is None:
            return None

        return Segment(
                start=view.viewport_point(axes.to_image(part.start)),
                end=view.viewport_point(axes.to_image(part.end)))

    def lines_at(self, here: ViewportPoint) -> tuple[LoadLineKind, ...]:
        """The load lines the viewport position `here` ((x, y) in pixels) is on: a line counts when `here` is within
        NEAR_LINE_PIXELS of the part of it that is drawn (the part inside the plot rectangle; a hidden line is not there
        to point at). Where both do, the one that is nearer, or both when neither is nearer by SAME_PLACE_PIXELS. So
        the result is empty, the DC line, the AC line, or the DC and the AC line."""
        distances = {kind: self._distance_to(kind=kind, here=here) for kind in (LoadLineKind.DC, LoadLineKind.AC)}
        near = {kind: distance for kind, distance in distances.items() if distance is not None
                and distance <= NEAR_LINE_PIXELS}
        if len(near) < 2:
            return tuple(near)

        if abs(near[LoadLineKind.DC] - near[LoadLineKind.AC]) < SAME_PLACE_PIXELS:
            return (LoadLineKind.DC, LoadLineKind.AC)

        return (min(near, key=lambda kind: near[kind]),)

    def _distance_to(self, kind: LoadLineKind, here: ViewportPoint) -> float | None:
        """How far (viewport pixels) `here` is from the drawn part of the DC or the AC line (None: not drawn)."""
        line = tangent_line_of(line=self._line(), kind=kind)
        if line is None or not line.line_visible():
            return None

        ends = self.ends_on(line)
        if ends is None:
            return None

        return point_segment_distance(point=here, start=ends.start, end=ends.end)

    # ---- the operating point
    def _snapped(self, here: ViewportPoint) -> float | None:
        """The plate voltage of the point of the visible part of the load line nearest to the viewport position
        `here`."""
        line = self._line()
        if line is None:
            return None

        return self.snapped_on(line=tangent_lines(line)[0], here=here)

    def snapped_on(self, line: TangentLine, here: ViewportPoint) -> float | None:
        """The plate voltage of the point of the visible part of this line (the DC or the AC load line) nearest to
        the viewport position `here`."""
        ends, axes = self.ends_on(line), self._host.doc.axes
        if ends is None or axes is None:
            return None

        fraction = segment_fraction(point=here, start=ends[0], end=ends[1])
        return line.volts_at_fraction(axes=axes, fraction=fraction)

    def _on_dot(self, here: ViewportPoint, line: LoadLine, plate_V: float) -> bool:
        """RI#22: True if the viewport position `here` is within OPERATING_HIT_PIXELS (across and up or down) of where
        the operating point's dot is drawn at `plate_V` on `line` (the one test of both hit tests below)."""
        axes = self._host.doc.axes
        assert axes is not None
        dot = self._host.view.viewport_point(axes.to_image(DataPoint(x=plate_V, y=line.current_at(plate_V))))
        return abs(here[0] - dot[0]) <= OPERATING_HIT_PIXELS and abs(here[1] - dot[1]) <= OPERATING_HIT_PIXELS

    def near_operating_point(self, here: ViewportPoint) -> bool:
        """True if the viewport position `here` is within OPERATING_HIT_PIXELS of the operating point's dot."""
        line, axes = self._line(), self._host.doc.axes
        plate_V = None if line is None else line.operating_V()
        if line is None or plate_V is None or axes is None or not line.operating_point_visible:
            return False

        return self._on_dot(here=here, line=line, plate_V=plate_V)  # RI#22

    def on_operating_point(self, here: ViewportPoint) -> bool:
        """True if the viewport position `here` is on the operating point's dot (see near_operating_point), or, with
        the dot hidden, where it would be while both the DC and the AC load line are shown (the point is then the
        place where they cross, and still has its menu)."""
        line = self._line()
        if line is None or line.operating_point_visible:
            return self.near_operating_point(here)

        ac = line.ac_load_line
        if not line.line_visible or ac is None or not ac.visibility.element_shown():
            return False

        axes, plate_V = self._host.doc.axes, line.operating_V()
        if axes is None or plate_V is None:
            return False

        return self._on_dot(here=here, line=line, plate_V=plate_V)  # RI#22

    def operating_tooltip(self, here: ViewportPoint) -> str | None:
        """The readout shown while the pointer is on the operating point's dot (None elsewhere)."""
        line, axes = self._line(), self._host.doc.axes
        plate_V = line.operating_V() if line is not None else None
        if line is None or plate_V is None or axes is None or not self.near_operating_point(here):
            return None

        grid_V = operating_params.grid_bias_at(line=line, plate_V=plate_V)
        if grid_V is None and line.has_cathode_resistor():
            grid_V = -line.rk_kohm * line.current_at(plate_V)
        text = STR.OPERATING_TOOLTIP.format(reading=line.text(plate_V=plate_V))
        if grid_V is not None:
            text += STR.OPERATING_TOOLTIP_GRID.format(grid=STR.volts(grid_V))
        return text

    def start_pick(self) -> None:
        """Select operating point: the pointer becomes a cross-hair and the next click chooses the point."""
        if self._viewport_part() is None or not self.operating_chosen() or self.operating_locked():
            return  # no load line, none of it is in the plot, its operating point is calculated, or it is locked

        self.picking = True
        self.highlighted = self.ac_highlighted = False
        self._host.view.set_picking(on=True, small_cursor=True)
        self._host.show_prompt(STR.OPERATING_PICK_PROMPT)
        self._host.update_menus()

    def cancel_pick(self, message: str | None) -> bool:
        """Esc (or another command) while picking. Returns False if nothing was being picked."""
        if not self.picking:
            return False

        self.reset()
        self._host.redraw_overlays()
        if message:
            self._host.show_status_message(message)
        return True

    def on_pick_hover(self, here: ViewportPoint) -> None:
        """The pointer moved while picking: show where the point would go."""
        self._set_preview(self._snapped(here))

    def pointer_exited(self) -> None:
        """The pointer left the view while picking: the preview goes."""
        if self.picking:
            self._set_preview(None)

    def _set_preview(self, preview: float | None) -> None:
        if preview != self.preview:
            self.preview = preview
            self._host.redraw_overlays()

    def on_pick_click(self, here: ViewportPoint) -> None:
        """A click at viewport position `here` while picking: the operating point goes to the nearest point of the
        line."""
        plate_V = self._snapped(here)
        if plate_V is None or self._plate_V_too_low(plate_V):
            return  # (still choosing after a refusal)

        self.reset()
        self._set_operating_point(plate_V)

    def set_operating_here(self, here: ViewportPoint) -> None:
        """Right-click menu: the operating point goes to the point of the line nearest to viewport position `here`."""
        plate_V = self._snapped(here)
        if plate_V is not None and not self._plate_V_too_low(plate_V):
            self._set_operating_point(plate_V)

    def _plate_V_too_low(self, plate_V: float) -> bool:
        """True (after saying why in a notice) if the operating point can't go at this plate voltage: its grid voltage
        would not be negative."""
        if not operating_params.plate_V_too_low(line=self._line(), plate_V=plate_V):
            return False

        show_notice(parent=self._host, title=STR.GRID_POPUP_TITLE, message=STR.OPERATING_GRID_NEGATIVE)
        return True

    def maximum_swing_V(self) -> float | None:
        """The plate voltage that gives the largest symmetric swing (halfway between the ends of the swing, see
        calc/swing_limits.py), or None if the line's grid tangents don't give one, or the operating point can't be
        chosen (a line with a cathode resistor has a calculated one, an AC load line locks it)."""
        line = self._line()
        if line is None or not self.operating_chosen() or self.operating_locked():
            return None

        dynamic = dynamic_line(line)
        if dynamic is None:
            return None

        plate_V = maximum_swing_plate_V(dynamic=dynamic, onset_V=self._host.doc.grid_current_onset_V())
        if plate_V is None:
            return None

        return operating_params.allowed_plate_V(line=line, plate_V=plate_V)

    def set_operating_for_maximum_swing(self) -> None:
        """Put the operating point where the swing is largest (the same as choosing it there)."""
        plate_V = self.maximum_swing_V()
        if plate_V is not None:
            self._set_operating_point(plate_V=plate_V, message=STR.OPERATING_MSG_MAX_SWING)

    def distortion_available(self) -> bool:
        """True if the distortion can be estimated (the grid tangents of the dynamic line, and the operating point)."""
        return distortion_possible(self._host.doc)

    def ask_distortion_level(self) -> None:
        """Ask for the level of the test signal of the distortion estimate (input or output, peak or RMS), starting
        from the one in use (there is no default level). "Remove level" removes it (no estimate then). A changed level
        is stored in the document."""
        doc = self._host.doc
        if not distortion_possible(doc):
            return

        answer = ask_signal_level(
                parent=self._host,
                title=STR.DIST_TITLE,
                note=STR.DIST_NOTE,
                start=doc.distortion_level,
                describe=lambda level: distortion_data.level_boxes(distortion_estimate(doc=doc, level=level)))
        if answer is None or answer.level == doc.distortion_level:
            return

        doc.distortion_level = answer.level
        if answer.level is None:
            message = STR.DIST_MSG_REMOVED
        else:
            message = STR.DIST_MSG_SET.format(level=distortion_data.level_label(answer.level))

        self._host.commit(message=message)

    def _set_operating_point(self, plate_V: float, message: str = STR.OPERATING_MSG_SET) -> None:
        """Make the point of the load line at plate voltage `plate_V` the operating point, replacing any earlier
        one (`message` is the status message, with the point's reading in it)."""
        line, axes = self._line(), self._host.doc.axes
        if line is None or axes is None or not self.operating_chosen() or line.operating_locked():
            return

        line.operating_point_plate_V = plate_V
        self._host.commit(message=message.format(reading=line.text(plate_V=plate_V)))
        if grid_rules.operating_misplaced(line):
            show_notice(parent=self._host, title=STR.GRID_POPUP_TITLE, message=STR.GRID_OPERATING_BETWEEN)

    def ask_operating_by_parameters(self) -> None:
        """Ask for one of the cathode resistor, plate current or grid voltage and put the operating point where the
        load line has that value. The value has to be one the line has between its outermost grid tangents, with a
        negative grid voltage. The boxes show the ranges and the operating point's present values."""
        line = self._line()
        if (line is not None
                and self.operating_chosen()
                and not line.operating_locked()
                and operating_params.may_be_defined(line)):
            self._ask_operating(line)

    def _ask_operating(self, line: LoadLine) -> None:
        """The popup of ask_operating_by_parameters for `line`, and the move of the operating point it asks for."""

        def outside(index: int, value: float) -> str | None:
            item = parameters[index]
            if operating_params.plate_V_for(line=line, parameter=item.parameter, value=value) is not None:
                return None

            span = operating_params.value_range(line=line, parameter=item.parameter)
            assert span is not None
            return STR.OPERATING_PARAM_OUTSIDE.format(range=self._range_hint(span=span, show=item.show))

        def results(index: int, value: float) -> list[str]:
            """What every box would show if box `index` had this value."""
            plate_V = operating_params.plate_V_for(line=line, parameter=parameters[index].parameter, value=value)
            grid_V = None if plate_V is None else operating_params.grid_bias_at(line=line, plate_V=plate_V)
            if plate_V is None or grid_V is None:
                return [field.start for field in fields]

            current = line.current_at(plate_V)
            rk = -grid_V / current if current > 0 else None
            return [fields[position].start if number is None else STR.significant(number)
                    for position, number in enumerate((rk, current, grid_V))]

        present = None
        if line.operating_point_plate_V is not None:
            present = small_signal(line=line, plate_V=line.operating_point_plate_V)

        parameters = [
                OperatingParameter(
                        parameter=operating_params.Parameter.CATHODE_RESISTOR,
                        label=STR.OPERATING_PARAM_Rk,
                        unit=STR.UNIT_KILOHM,
                        show=STR.kilohms,
                        present=None if present is None else present.cathode_resistance_kohm),
                OperatingParameter(
                        parameter=operating_params.Parameter.PLATE_CURRENT,
                        label=STR.OPERATING_PARAM_Ib,
                        unit=STR.UNIT_MILLIAMP,
                        show=STR.milliamps,
                        present=None if present is None else present.current_mA),
                OperatingParameter(
                        parameter=operating_params.Parameter.GRID_VOLTAGE,
                        label=STR.GRID_VOLTAGE_FIELD,
                        unit=STR.UNIT_VOLT,
                        show=STR.volts,
                        present=None if present is None else present.grid_bias_V)]
        fields = []
        for item in parameters:
            span = operating_params.value_range(line=line, parameter=item.parameter)
            hint = ""
            if span is not None:
                hint = self._range_hint(span=span, show=item.show)

            start = ""
            if item.present is not None:
                start = STR.significant(item.present)  # (in the unit of the label)

            fields.append(OneOfField(
                    label=item.label.format(unit=item.unit),
                    hint=hint,
                    usable=span is not None,
                    start=start))

        answer = ask_one_of(
                parent=self._host,
                title=STR.OPERATING_PARAMS_TITLE,
                note=STR.OPERATING_PARAMS_NOTE,
                fields=fields,
                check=outside,
                others=results)
        if answer is None:
            return

        plate_V = operating_params.plate_V_for(
                line=line,
                parameter=parameters[answer.box].parameter,
                value=answer.value)
        if plate_V is not None:
            self._set_operating_point(plate_V)

    @staticmethod
    def _range_hint(
            span: Span,
            show: Callable[[float], str]) -> str:
        """The values a parameter can have, like "-4 V to -2.5 mV"."""
        return STR.OPERATING_PARAM_RANGE.format(low=show(span.low), high=show(span.high))

    # ---- dragging the operating point (press-and-hold on its dot, see operating_drag.py)
    def drag_to(self, here: ViewportPoint) -> None:
        """While the dot is dragged: it follows the pointer along the line, staying where the grid voltage is
        negative."""
        plate_V = self._snapped(here)
        if plate_V is not None:
            self._set_preview(operating_params.allowed_plate_V(line=self._line(), plate_V=plate_V))

    def finish_drag(self) -> None:
        """The button was released: the point stays where the dot is."""
        plate_V = self.preview
        self.preview = None
        line = self._line()
        if plate_V is None or line is None or plate_V == line.operating_point_plate_V:
            self._host.redraw_overlays()
            return

        self._set_operating_point(plate_V)

    def cancel_drag(self) -> None:
        """Esc: the dot goes back."""
        self.preview = None
        self._host.redraw_overlays()

    def remove_operating_point(self) -> None:
        line = self._line()
        if line is None or line.operating_point_plate_V is None or line.operating_locked():
            return

        line.operating_point_plate_V = None
        self._host.commit(message=STR.OPERATING_MSG_REMOVED)

    # ---- the AC load line
    def ask_ac_load_line(self) -> None:
        """Ask for the load RL (and, for a line with a cathode resistor, whether Rk is bypassed) and set the AC load
        line through the operating point. Without an operating point there is nothing to go through."""
        line = self._line()
        if line is None or line.operating_V() is None or line.ac_load_line is not None:
            return  # (one AC load line: remove it to set another)

        has_rk = line.has_cathode_resistor()
        note = STR.AC_LOAD_LINE_NOTE
        if not line.is_constant_current():  # (a current source needs RL)
            note += " " + STR.AC_LOAD_LINE_NOTE_NO_LOAD
        if has_rk:
            note += "\n" + STR.AC_LOAD_LINE_NOTE_RK
        answer = ask_numbers_or_extra(
                parent=self._host,
                title=STR.AC_LOAD_LINE_TITLE,
                fields=[NumberField(
                        label=STR.AC_LOAD_LINE_RL.format(unit=STR.UNIT_KILOHM),
                        text="")],
                positive=True,
                extra_button=STR.AC_LOAD_LINE_UNBYPASSED if has_rk else None,
                note=note,
                toggle=None if line.is_constant_current() else STR.AC_LOAD_LINE_NO_LOAD)
        if answer is None:
            return

        line.ac_load_line = AcLoadLine(
                rl_kohm=None if answer.toggled else answer.numbers[0],
                rk_bypassed=not answer.used_extra)
        rac = line.ac_rac_kohm()
        assert rac is not None
        self._host.commit(message=STR.AC_LOAD_LINE_MSG_SET.format(rac=STR.kilohms(rac)))

    def remove_ac_load_line(self) -> None:
        line = self._line()
        if line is None or line.ac_load_line is None:
            return

        line.ac_load_line = None
        self._host.commit(message=STR.LINE_MSG_REMOVED.format(line=STR.LINE_AC))

    # ---- the grid tangents
    def ac_tangents(self) -> bool:
        """True if the AC load line has grid voltage tangents."""
        line = self._line()
        return line is not None and line.ac_load_line is not None and bool(line.ac_load_line.tangents.points)

    def remove_grid_tangents(self, kind: LoadLineKind = LoadLineKind.DC) -> None:
        """Remove every grid tangent of the DC (or the AC) load line."""
        line = tangent_line_of(line=self._line(), kind=kind)
        if line is None or not line.tangents():
            return

        dc = self._line()
        if kind is LoadLineKind.DC and dc is not None and dc.dc_tangents_locked():
            return

        line.set_tangents([])
        line.set_labels_visible(True)  # (back to the default)
        self._host.commit(message=STR.GRID_MSG_REMOVED)

    # ---- drawing the line
    def _off_graph_problem(self, line: LoadLine) -> str | None:
        """The warning for a load line that would not show on the graph (None if it would)."""
        axes = self._host.doc.axes
        assert axes is not None
        if line.is_visible(axes):
            return None

        if line.is_constant_current():
            plot = axes.data_rect()
            return STR.LOAD_LINE_OFF_GRAPH_CURRENT.format(low=STR.milliamps(plot.top), high=STR.milliamps(plot.bottom))

        return STR.LOAD_LINE_OFF_GRAPH

    def draw_resistor(self) -> None:
        self._ask_and_set(
                title=STR.LOAD_LINE_RESISTOR_TITLE,
                fields=[NumberField(label=STR.LOAD_LINE_RESISTOR_B_PLUS.format(unit=STR.UNIT_VOLT), text=""),
                        NumberField(label=STR.LOAD_LINE_RESISTOR_RA.format(unit=STR.UNIT_KILOHM), text="")],
                make_line=lambda v: LoadLine.resistor(ra_kohm=v[1], b_plus_V=v[0]),
                message=lambda v: STR.LOAD_LINE_RESISTOR_DRAWN.format(ra=STR.kilohms(v[1]), b_plus=STR.volts(v[0])))

    def draw_resistor_cathode(self) -> None:
        """A resistor line with a cathode resistor: its operating point is calculated from the grid tangents."""
        self._ask_and_set(
                title=STR.LOAD_LINE_RK_TITLE,
                fields=[NumberField(label=STR.LOAD_LINE_RESISTOR_B_PLUS.format(unit=STR.UNIT_VOLT), text=""),
                        NumberField(label=STR.LOAD_LINE_RESISTOR_RA.format(unit=STR.UNIT_KILOHM), text=""),
                        NumberField(label=STR.LOAD_LINE_RESISTOR_RK.format(unit=STR.UNIT_KILOHM), text="")],
                make_line=lambda v: LoadLine.resistor(ra_kohm=v[1], b_plus_V=v[0], rk_kohm=v[2]),
                message=lambda v: STR.LOAD_LINE_RESISTOR_RK_DRAWN.format(
                        ra=STR.kilohms(v[1]),
                        rk=STR.kilohms(v[2]),
                        b_plus=STR.volts(v[0])),
                note=STR.LOAD_LINE_RK_NOTE)

    def draw_constant_current(self) -> None:
        self._ask_and_set(
                title=STR.LOAD_LINE_CONSTANT_TITLE,
                fields=[NumberField(label=STR.LOAD_LINE_CONSTANT_CURRENT.format(unit=STR.UNIT_MILLIAMP), text="")],
                make_line=lambda v: LoadLine.constant_current(current_mA=v[0]),
                message=lambda v: STR.LOAD_LINE_CONSTANT_DRAWN.format(current=STR.milliamps(v[0])))

    def _ask_and_set(
            self,
            title: str,
            fields: list[NumberField],
            make_line: Callable[[list[float]], LoadLine],
            message: Callable[[list[float]], str],
            note: str | None = None) -> None:
        """Shared by both drawing commands: ask for the values, store the
        line built by make_line(values), and report message(values). A new line has no operating point. There is
        only one load line: with one on the graph nothing is asked (remove it first)."""
        if self._line() is not None:
            return

        vals = ask_numbers(
                parent=self._host,
                title=title,
                fields=fields,
                positive=True,
                check=lambda values: self._off_graph_problem(make_line(values)),
                note=note)
        if vals is None:
            return

        self.reset()
        self._host.doc.load_line = make_line(vals)
        self._host.commit(message=message(vals))

