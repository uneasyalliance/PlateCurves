#
#  modes.py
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

"""The modes of the main window: what the program does in each mode.

`EmptyMode` (no file open) and `GraphMode` (a graph is open: from an image, a template or a .pcg file). The window asks
its current mode what is allowed and what to do (the menus, the right-click menu, the pointer, Esc, the commands);
nothing else in the program has to compare modes. The mode is created by `mode_for(mode_id, host)` when it is entered
and `leave()` is called when it is exited. `GraphMode` owns the tools: `_axis_tool` (an `AxisTool`), `_load_lines` (a
`LoadLineTool`) and `_grid_tool` (a `GridTool`). What can be done follows from what the document has (axes, a load
line, grid tangents), not from a stage the work is in. The mode also says which menus the menu bar has and which of
their items are enabled (`menu_state()`).

The host is the main window. The modes use its attributes doc, image, view and scene and the methods
set_modified(modified) and commit(message=)."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING


from ...core.activity import Activity, AllowedOperations, allowed_operations
from ...core.axis_calibration import AXIS_POINT_NAMES, AxisPoint
from ...core.constants import DEFAULT_GRID_CURRENT_V
from .axis_tool import AxisTool
from ..dialogs import NumberField, ask_anyway, ask_optional_numbers, show_notice
from ...core.filekinds import GRAPH_FILE
from ...core.electrical_limits import ELECTRICAL_LIMITS, ElectricalLimit
from ... import strings as STR
from ...core import operating_params
from ...core.aliases import GlobalPoint, ImagePoint, ViewportPoint
from ...calc.gauge_geometry import Gauge, StepKind
from .grid_tool import GridTool, TangentHit
from ...core.tangent_line import LoadLineKind
from ...presentation.visibility_items import Section
from .visibility_tool import VisibilityTool
from ..graph_labels import LabelSpec
from ..menu_entry import MenuEntry
from ...calc.limit_geometry import nearest_limit, on_or_outside_axes
from .load_line_tool import LoadLineTool
from ...core.mode_id import ModeId
from ..style import NEAR_LIMIT_PIXELS

if TYPE_CHECKING:
    from ..main_window import MainWindow


def _box_text(value: float | None) -> str:
    """What a number box starts with: the value exactly, or nothing (an empty box) where there is none."""
    if value is None:
        return ""

    return STR.exact(value)


def _separated(groups: Sequence[Sequence[MenuEntry | None]]) -> list[MenuEntry | None]:
    """The menu items of these groups, with a separator between one group and the next; an empty group is left out."""
    entries: list[MenuEntry | None] = []
    for group in groups:
        if group:
            if entries:
                entries.append(None)
            entries.extend(group)

    return entries


@dataclass(frozen=True)
class MenuState:
    """The menu bar for a mode: `menus` are the top-level menus present, in order ("file", "graph",
    "load_line", "view", "help"); the other fields say what is enabled in the File menu and the Graph menu. (The
    contents of the Graph and Load Line menus come from `graph_menu_entries()` and `load_line_menu_entries()`.)"""

    menus: tuple
    busy: bool = False  # a tool runs: only View, Help, its own Load Line items and Quit work
    close: bool = False  # File > Close


class EmptyMode:
    """No file is open: nothing can be done. The base class answers "no" to everything."""

    mode_id = ModeId.EMPTY

    def __init__(self, host: MainWindow) -> None:
        self.host = host

    def reset(self) -> None:
        """Drop whatever this mode has in progress or in the scene (a point being picked, a circle
        near a point). Called before the scene is cleared and when the mode is exited."""

    def leave(self) -> None:
        self.reset()

    def menu_state(self) -> MenuState:
        return MenuState(menus=("file", "help"))

    def activity(self) -> Activity:
        """What is underway (nothing, with no file open)."""
        return Activity.IDLE

    # ---- saving
    def can_save_as(self) -> bool:
        return False

    def document_modified(self) -> None:
        """The document was just marked as modified."""

    # ---- input
    def on_click(self, pt: ImagePoint) -> None:
        """A click on the image at scene position `pt` (sent only while a point is being picked)."""

    def on_drag(self, pt: ImagePoint) -> None:
        """The pointer moved to scene position `pt` with the left button down after such a click."""

    def pointer_exited_viewport(self) -> None:
        """The pointer left the view (but not for a context menu)."""

    def axes_forced(self) -> bool:
        """True if the axes are to be drawn even if they are hidden."""
        return False

    def load_line_highlighted(self) -> bool:
        """True if the DC load line is to be drawn brighter (the pointer is on it)."""
        return False

    def ac_line_highlighted(self) -> bool:
        """True if the AC load line is to be drawn brighter (the pointer is on it)."""
        return False

    def operating_preview(self) -> float | None:
        """Where the operating point would go if the pointer clicked now (None when no point is being chosen)."""
        return None

    def can_drag_operating(self, viewport_pt: ViewportPoint) -> bool:
        """True if a press at this viewport position can start dragging the operating point."""
        return False

    def drag_operating_to(self, viewport_pt: ViewportPoint) -> None:
        pass

    def finish_operating_drag(self) -> None:
        pass

    def cancel_operating_drag(self) -> None:
        pass

    def handle_escape(self) -> bool:
        """Esc was pressed. Returns True if it was used."""
        return False

    def can_edit_labels(self) -> bool:
        """True if a label can be moved with the mouse now."""
        return False

    def handle_enter(self, finish: bool = False) -> bool:
        """Enter was pressed (`finish`: with Ctrl / Cmd). Returns True if it was used."""
        return False

    def grid_labels_forced(self) -> bool:
        """True if the grid tangent labels are to be drawn even if the load line hides them."""
        return False

    def grid_hidden_line(self) -> LoadLineKind | None:
        """The load line (DC or AC) that is left out of the drawing while tangents are marked on the other one."""
        return None

    def grid_gauge(self) -> Gauge | None:
        """The tangent gauge to draw (None when no grid tangent is being picked)."""
        return None

    def gauge_step(self, kind: StepKind, direction: int, fast: bool) -> bool:
        """An arrow key or panel button that slides or turns the tangent gauge. Returns True if it was used."""
        return False

    def gauge_wheel(self, notches: float, fast: bool = False) -> bool:
        """Space + scroll: turns the tangent gauge. Returns True if it was used."""
        return False

    def zoom_pivot(self) -> ImagePoint | None:
        """The scene point the menu and keyboard zoom commands keep still (None: the pointer, as for the wheel)."""
        return None

    def hover(self, scene_pt: ImagePoint) -> str | None:
        """The pointer moved over the image. Returns the tooltip text, or None for no tooltip."""
        return None

    def graph_menu_entries(self, add_label: MenuEntry | None = None) -> list[MenuEntry | None]:
        """The items of the Graph menu (MenuEntry, None for a separator). The general right-click menu is the same
        list, with `add_label` (Add label here...) above the label backgrounds."""
        return []

    def load_line_menu_entries(self) -> list[MenuEntry | None]:
        """The items of the Load Line menu (MenuEntry, None for a separator)."""
        return []

    def context_menu_entries(self, global_pos: GlobalPoint) -> list[MenuEntry | None]:
        """The right-click menu as a list of MenuEntry, with None for a separator."""
        return []

    # ---- commands
    def _start_define_axes(self) -> None:
        pass

    def _edit_visibility(self, section: Section | None = None, near: GlobalPoint | None = None) -> None:
        pass

    def _edit_limits(self) -> None:
        pass

    def _remove_limit(self, limit: ElectricalLimit) -> None:
        pass


class GraphMode(EmptyMode):
    """A graph is open: define and edit the axes, mark the electrical limits, draw a DC load line, mark grid tangents
    and choose the operating point, in whatever order the document allows. The tools are all here; a command that needs
    something the document lacks (a load line needs axes, grid tangents need a load line) is simply not offered."""

    mode_id = ModeId.GRAPH

    def __init__(self, host: MainWindow) -> None:
        super().__init__(host)
        self._axis_tool = AxisTool(view=host.view, scene=host.scene, host=host)
        self._load_lines = LoadLineTool(host)
        self._grid_tool = GridTool(host=host, line_tool=self._load_lines)
        self._visibility = VisibilityTool(host)

    def reset(self) -> None:
        self._axis_tool.cancel(message=None)  # a point being picked, the circle near a point
        self._load_lines.reset()  # an operating point being chosen
        self._grid_tool.reset()  # grid tangents being marked
        self._visibility.reset()  # the visibility popup (counts as Cancel)

    def activity(self) -> Activity:
        """What is underway, from the tools (they own their own states)."""
        if self._visibility.active:
            return Activity.EDITING_VISIBILITY

        if self._grid_tool.active:
            return Activity.GRID_SESSION

        if self._load_lines.picking:
            return Activity.CHOOSING_OPERATING_POINT

        if self._axis_tool.picking:
            return Activity.PICKING_AXES

        return Activity.IDLE

    def _allowed_operations(self) -> AllowedOperations:
        """What may be done now: from the document and from what is underway (see `activity.py`)."""
        return allowed_operations(doc=self.host.doc, image_open=self.host.image is not None, activity=self.activity())

    def menu_state(self) -> MenuState:
        can = self._allowed_operations()
        busy = self.activity() is not Activity.IDLE
        if self.host.doc.axes is None:  # (the Load Line menu appears once there are axes to draw on)
            return MenuState(
                    menus=("file",
                           "graph",
                           "view",
                           "help"),
                    busy=busy,
                    close=can.close)

        return MenuState(
                menus=("file",
                       "graph",
                       "load_line",
                       "view",
                       "help"),
                busy=busy,
                close=can.close)

    # ---- saving
    def can_save_as(self) -> bool:
        """A graph without axes can't be saved (a file without them would be useless); nor while anything is
        underway."""
        return self._allowed_operations().save

    def document_modified(self) -> None:
        doc = self.host.doc
        if GRAPH_FILE.key not in doc.file_paths:
            # Changes to a freshly imported image or an opened template: from now on this is an unsaved graph
            doc.title_name = STR.TITLE_UNTITLED

    def _voltage_current_tooltip_text(self, scene_pt: ImagePoint) -> str | None:
        """The tooltip text for the pointer at `scene_pt`: the graph's volts and milliamps at that
        spot, like "200.0 V,  46.2 mA". None when the pointer is not inside the plot rectangle
        or the axes are not defined yet (no tooltip then)."""
        a = self.host.doc.axes
        if a is None or self.host.image is None:
            return None

        if not a.contains(scene_pt):
            return None

        volts, ma = a.to_data(scene_pt)
        return STR.POINT_READING.format(volts=STR.volts(volts), ma=STR.milliamps(ma))

    def hover(self, scene_pt: ImagePoint) -> str | None:
        here = self.host.view.viewport_point(scene_pt)
        activity = self.activity()
        if activity is Activity.EDITING_VISIBILITY:
            return None

        if activity is Activity.GRID_SESSION:
            return None  # (the pointer does nothing then: a press pins the gauge, see on_click / on_drag)

        if activity is Activity.CHOOSING_OPERATING_POINT:
            self._load_lines.on_pick_hover(here)
            return None

        tool = self._axis_tool
        tool.update_near(scene_pt)
        if activity is Activity.PICKING_AXES:
            tool.on_pick_hover(scene_pt)
            return None

        self._load_lines.update_near(here)
        return self._load_lines.operating_tooltip(here) or self._voltage_current_tooltip_text(scene_pt)

    def _axes_entries(self) -> list[MenuEntry]:
        """The Graph menu item for the axes: Define until they are defined, then "Visibility..."."""
        d = self.host.doc
        if d.axes is None:
            return [MenuEntry(STR.AXES_DEFINE, self._start_define_axes)]

        return [MenuEntry(STR.VISIBILITY_MENU, self._edit_visibility)]

    def graph_menu_entries(self, add_label: MenuEntry | None = None) -> list[MenuEntry | None]:
        """The Graph menu: the axes item ("Visibility..."), then "Electrical limits...", then the label backgrounds
        (below "Add label here..." in the right-click menu, which passes it), in groups separated by lines."""
        d = self.host.doc
        groups = [group for group in (self._axes_entries(),) if group]
        limit_entries = [MenuEntry(STR.LIMITS_EDIT, self._edit_limits, enabled=d.axes is not None)]
        groups.append(limit_entries)
        if d.axes is not None:
            label_entries = [self.host.graph_labels.all_backgrounds_entry()]
            if add_label is not None:
                label_entries.insert(0, add_label)
            groups.append(label_entries)
        return [entry for group in groups for entry in group]

    def load_line_menu_entries(self) -> list[MenuEntry | None]:
        """The Load Line menu (nothing without axes, when it is not on the menu bar), in groups separated by lines. For
        the DC and the AC load line and for the grid tangents of each there is only an Add item while the thing is
        absent, or only a Remove item while it is there; an item is grayed out when it can't be done for another
        reason."""
        doc = self.host.doc
        if doc.axes is None:
            return []

        line = doc.load_line
        tool = self._load_lines
        can = self._allowed_operations()
        commands = can.load_line_commands
        shown = line is not None and line.is_visible(doc.axes)
        locked = tool.operating_locked()  # (an AC load line goes through the operating point)
        # (the operating point of a line with Rk is calculated, not chosen)
        movable = commands and shown and tool.operating_chosen() and not locked
        marking = self._grid_tool.marking
        tangents_locked = line is not None and line.dc_tangents_locked()

        dc: list[MenuEntry] = []
        if can.draw_load_line:
            dc.append(
                    MenuEntry(
                            STR.MENU_DRAW_LOAD_LINE,
                            None,
                            items=(MenuEntry(STR.MENU_DRAW_RESISTOR, self._draw_resistor_load_line),
                                   MenuEntry(STR.MENU_DRAW_RESISTOR_RK, self._draw_resistor_cathode_load_line),
                                   MenuEntry(STR.MENU_DRAW_CONSTANT_CURRENT, self._draw_constant_current_load_line))))
        elif line is None:
            dc.append(MenuEntry(STR.MENU_DRAW_LOAD_LINE, lambda: None, enabled=False))

        if line is not None:
            dc.append(
                    MenuEntry(
                            STR.MENU_REMOVE_LINE.format(line=STR.LINE_DC),
                            self._clear_load_line,
                            enabled=commands and not locked))

        operating = [
                MenuEntry(STR.MENU_OPERATING_SELECT, self._select_operating_point, enabled=movable),
                MenuEntry(
                        STR.MENU_OPERATING_BY_PARAMETERS,
                        self._set_operating_point_by_parameters,
                        enabled=movable and operating_params.may_be_defined(line)),
                MenuEntry(
                        STR.MENU_OPERATING_MAX_SWING,
                        self._set_operating_point_for_maximum_swing,
                        enabled=commands and shown and tool.maximum_swing_V() is not None),
                MenuEntry(
                        STR.MENU_OPERATING_REMOVE,
                        self._remove_operating_point,
                        enabled=commands and line is not None and line.operating_point_plate_V is not None
                        and not locked)]

        if line is None or line.ac_load is None:
            ac_line = MenuEntry(
                    STR.MENU_AC_LOAD,
                    self._set_ac_load_line,
                    enabled=commands and line is not None and line.operating_V() is not None)
        else:
            ac_line = MenuEntry(
                    STR.MENU_REMOVE_LINE.format(line=STR.LINE_AC),
                    self._remove_ac_load_line,
                    enabled=commands)

        distortion = MenuEntry(
                STR.MENU_DISTORTION_LEVEL,
                self._set_distortion_level,
                enabled=commands and shown and tool.distortion_available())

        dc_grid: list[MenuEntry] = []
        if line is not None and not line.grid_tangents and not marking:
            dc_grid.append(
                    MenuEntry(
                            STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_DC),
                            self._mark_grid_tangents,
                            enabled=commands and not tangents_locked))

        if marking:
            dc_grid += [
                    MenuEntry(STR.MENU_GRID_DONE, self._finish_marking_grid, enabled=self._grid_tool.can_finish()),
                    MenuEntry(STR.MENU_GRID_CANCEL, self._cancel_marking_grid, enabled=self._grid_tool.can_cancel())]

        if line is not None and line.grid_tangents:
            dc_grid.append(
                    MenuEntry(
                            STR.MENU_GRID_REMOVE_ALL.format(kind=STR.LINE_KIND_DC),
                            self._remove_grid_tangents,
                            enabled=commands and not tangents_locked))

        ac_grid: list[MenuEntry] = []
        if tool.ac_tangents():
            ac_grid.append(
                    MenuEntry(
                            STR.MENU_GRID_REMOVE_ALL.format(kind=STR.LINE_KIND_AC),
                            self._remove_ac_grid_tangents,
                            enabled=commands))
        elif line is not None and not marking:
            ac_grid.append(
                    MenuEntry(
                            STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_AC),
                            self._mark_ac_grid_tangents,
                            enabled=commands and line.ac_load is not None))

        return _separated([dc, operating, [ac_line, distortion], dc_grid, ac_grid])

    def can_edit_labels(self) -> bool:
        return self._allowed_operations().context_menu

    def _element_menu_entries(self, global_pos: GlobalPoint) -> list[MenuEntry | None] | None:
        """The right-click menu of the element under the pointer (an axis point, a grid tangent, the load line), or
        None if there is none there."""
        here = self.host.view.viewport_point_of_global(global_pos)
        tick = self._grid_tool.nearest_point(here)
        if tick is not None:  # on a grid tangent: its commands win over the rest
            return self._grid_tangent_entries(here=here, tick=tick)

        entries = self._axis_point_entries(global_pos)
        if entries is not None:
            return entries

        lines = self._load_lines.lines_at(here)
        if len(lines) == 2:  # (the lines are drawn on top of each other here)
            return self._both_lines_entries(here=here, global_pos=global_pos)

        if lines == (LoadLineKind.AC,):
            return self._ac_load_line_entries(here=here, global_pos=global_pos)

        if lines == (LoadLineKind.DC,):
            return self._dc_load_line_entries(here=here, global_pos=global_pos)

        return None

    def _axis_point_entries(self, global_pos: GlobalPoint) -> list[MenuEntry | None] | None:
        """On an axis point: only the commands for that point."""
        tool = self._axis_tool
        near = tool.axis_point_near(global_pos) if self.host.doc.axes is not None else None
        if near is None:
            return None

        name = AXIS_POINT_NAMES[near]
        return [MenuEntry(STR.AXIS_EDIT.format(name=name), lambda: self._edit_axis_point(near)),
                MenuEntry(STR.AXIS_SELECT_NEW.format(name=name), lambda: self._select_new_axis_point(near)),
                None,
                self._visibility_entry(section=Section.AXES, global_pos=global_pos)]

    def _axis_points_locked(self) -> bool:
        """True (after telling the user why) if the axis points can't be changed now."""
        reason = self._allowed_operations().axis_points_lock_reason
        if reason is None:
            return False

        show_notice(parent=self.host, title=STR.AXES_LOCKED_TITLE, message=reason)
        return True

    def _edit_axis_point(self, which: AxisPoint) -> None:
        if not self._axis_points_locked():
            self._axis_tool.edit_axis_point(which)

    def _select_new_axis_point(self, which: AxisPoint) -> None:
        if not self._axis_points_locked():
            self._axis_tool.select_new_axis_point(which)

    def _limit_at(self, global_pos: GlobalPoint) -> ElectricalLimit | None:
        """The shown limit curve / line the screen position is on, if any."""
        view = self.host.view
        return nearest_limit(
                doc=self.host.doc,
                to_viewport=view.viewport_point,
                here=view.viewport_point_of_global(global_pos),
                tolerance=NEAR_LIMIT_PIXELS)

    def context_menu_entries(self, global_pos: GlobalPoint) -> list[MenuEntry | None]:
        """The right-click menu, by what is under the pointer. First match wins: the operating point (the commands of
        both load lines), a label, an element of the mode
        (a grid tangent, an axis point, a load line), the axes (on an axis line or outside the plot rectangle), a limit
        curve / line, else the general menu (the Graph menu with "Add label here...")."""
        host = self.host
        if not self._allowed_operations().context_menu:
            return []

        here = host.view.viewport_point_of_global(global_pos)
        if self._load_lines.on_operating_point(here):  # (the operating point comes before everything else)
            return self._operating_point_entries(here=here, global_pos=global_pos)

        label = host.graph_labels.label_at(host.view.scene_point_of_global(global_pos))
        if label is not None:
            return self._label_menu_entries(label=label, global_pos=global_pos)

        entries = self._element_menu_entries(global_pos)
        if entries is not None:
            return entries

        if host.doc.axes is None:
            return self.graph_menu_entries()

        at = host.view.scene_point_of_global(global_pos)
        add_label = host.graph_labels.add_entry(at)
        if on_or_outside_axes(
                doc=host.doc,
                to_viewport=host.view.viewport_point,
                here=host.view.viewport_point_of_global(global_pos),
                tolerance=NEAR_LIMIT_PIXELS):
            return [self._visibility_entry(section=Section.AXES, global_pos=global_pos),
                    add_label,
                    host.graph_labels.all_backgrounds_entry()]

        limit = self._limit_at(global_pos)
        if limit is not None:
            return self._limit_menu_entries(limit=limit, global_pos=global_pos)

        return self.graph_menu_entries(add_label=add_label)

    def _label_menu_entries(self, label: LabelSpec, global_pos: GlobalPoint) -> list[MenuEntry | None]:
        """The right-click menu of a label: its own items, and (not for the user's own labels) "Visibility..." for
        the group it belongs to."""
        entries = self.host.graph_labels.menu_entries(label)
        if label.group is not None:
            entries.append(None)
            entries.append(self._visibility_entry(section=label.group, global_pos=global_pos))
        return entries

    def _limit_menu_entries(self, limit: ElectricalLimit, global_pos: GlobalPoint) -> list[MenuEntry | None]:
        """The menu of a limit curve / line: remove it, and "Visibility..." for the limits."""
        return [MenuEntry(limit.remove_text, lambda: self._remove_limit(limit)),
                None,
                self._visibility_entry(section=Section.LIMITS, global_pos=global_pos)]

    def _edit_visibility(self, section: Section | None = None, near: GlobalPoint | None = None) -> None:
        """Open the visibility popup (see visibility_tool.py): show or hide groups and items of the overlay, live. From
        a right-click menu it has only `section` (the axes, the DC or the AC load line), near the click."""
        if self.host.doc.axes is None or not self._allowed_operations().context_menu:
            return

        self._visibility.start(section=section, near=near)

    def _visibility_entry(self, section: Section, global_pos: GlobalPoint) -> MenuEntry:
        """The right-click item that opens the popup for one section, near the click."""
        return MenuEntry(STR.VISIBILITY_MENU, lambda: self._edit_visibility(section=section, near=global_pos))

    def _edit_limits(self) -> None:
        """Ask for the three electrical limits in one popup (an empty box is no limit) and apply what changed: a new or
        changed value is defined (and shown), a cleared box removes the limit, an unchanged one is left as it is. If a
        new or changed limit would be completely off the graph the user is warned, and can go back to the popup or set
        it anyway. One status message tells what was done."""
        host = self.host
        axes = host.doc.axes
        if host.image is None or axes is None:
            return

        shown = [*[limit.value(host.doc) for limit in ELECTRICAL_LIMITS], host.doc.grid_current_V]
        while True:
            entered = ask_optional_numbers(
                    parent=host,
                    title=STR.LIMITS_TITLE,
                    note=STR.LIMITS_NOTE.format(default=STR.volts(DEFAULT_GRID_CURRENT_V)),
                    fields=[*[NumberField(label=limit.field_label, text=_box_text(value))
                              for limit, value in zip(ELECTRICAL_LIMITS, shown)],
                            NumberField(
                                    label=STR.GRID_CURRENT_FIELD.format(unit=STR.UNIT_VOLT),
                                    text=_box_text(shown[-1]),
                                    below_zero=True)])
            if entered is None:
                return

            *limit_values, grid_current = entered
            changes = [(limit, value) for limit, value in zip(ELECTRICAL_LIMITS, limit_values)
                       if value != limit.value(host.doc)]
            off_graph = [
                    STR.LIMIT_OFF_GRAPH_ITEM.format(description=limit.description, problem=problem)
                    for limit, value in changes
                    if value is not None and (problem := limit.problem(axes=axes, value=value)) is not None]
            if not off_graph or ask_anyway(
                    parent=host,
                    title=STR.LIMIT_OFF_GRAPH_TITLE,
                    message=STR.LIMIT_OFF_GRAPH_MESSAGE.format(items="\n".join(off_graph)),
                    anyway=STR.LIMIT_OFF_GRAPH_ANYWAY,
                    keep=STR.LIMIT_OFF_GRAPH_BACK):
                break

            shown = entered  # (back to the popup with what was entered)
        messages = []
        if grid_current != host.doc.grid_current_V:
            host.doc.grid_current_V = grid_current
            if grid_current is None:
                message = STR.GRID_CURRENT_MSG_DEFAULT.format(value=STR.volts(DEFAULT_GRID_CURRENT_V))
            else:
                message = STR.GRID_CURRENT_MSG_SET.format(value=STR.volts(grid_current))

            messages.append(message)
        for limit, value in changes:
            if value is None:
                limit.remove(host.doc)
                messages.append(STR.LIMIT_MSG_REMOVED.format(description=limit.description))
            else:
                limit.define(doc=host.doc, value=value)
                messages.append(STR.LIMIT_MSG_SET.format(
                        description=limit.description,
                        value=STR.scaled(value, limit.unit)))
        if messages:
            host.commit(message=" ".join(messages))

    def _remove_limit(self, limit: ElectricalLimit) -> None:
        host = self.host
        if limit.value(host.doc) is None:
            return

        limit.remove(host.doc)
        host.commit(message=STR.LIMIT_MSG_REMOVED.format(description=limit.description))

    def _draw_resistor_load_line(self) -> None:
        if self._allowed_operations().draw_load_line:
            self._load_lines.draw_resistor()

    def _draw_resistor_cathode_load_line(self) -> None:
        if self._allowed_operations().draw_load_line:
            self._load_lines.draw_resistor_cathode()

    def _draw_constant_current_load_line(self) -> None:
        if self._allowed_operations().draw_load_line:
            self._load_lines.draw_constant_current()

    def _start_define_axes(self) -> None:
        if self._allowed_operations().define_axes:
            self._axis_tool.start_define()

    # ---- the pointer
    def on_drag(self, pt: ImagePoint) -> None:
        if self._grid_tool.active:
            self._grid_tool.on_drag(self.host.view.viewport_point(pt))

    def on_click(self, pt: ImagePoint) -> None:
        here = self.host.view.viewport_point(pt)
        activity = self.activity()
        if activity is Activity.EDITING_VISIBILITY:
            return

        if activity is Activity.GRID_SESSION:
            self._grid_tool.on_click(here)
        elif activity is Activity.CHOOSING_OPERATING_POINT:
            self._load_lines.on_pick_click(here)
        else:  # (picking axes, or idle: a click on an axis point)
            self._axis_tool.on_click(pt)

    def pointer_exited_viewport(self) -> None:
        self._axis_tool.set_near(None)
        self._load_lines.update_near(None)
        self._load_lines.pointer_exited()

    def axes_forced(self) -> bool:
        return self._axis_tool.near_point is not None

    def load_line_highlighted(self) -> bool:
        return self._load_lines.highlighted

    def ac_line_highlighted(self) -> bool:
        return self._load_lines.ac_highlighted

    def operating_preview(self) -> float | None:
        return self._load_lines.preview

    def can_drag_operating(self, viewport_pt: ViewportPoint) -> bool:
        return (self._allowed_operations().context_menu and not self._load_lines.picking
                and self._load_lines.operating_chosen() and not self._load_lines.operating_locked()
                and self._load_lines.near_operating_point(viewport_pt))

    def drag_operating_to(self, viewport_pt: ViewportPoint) -> None:
        self._load_lines.drag_to(viewport_pt)

    def finish_operating_drag(self) -> None:
        self._load_lines.finish_drag()

    def cancel_operating_drag(self) -> None:
        self._load_lines.cancel_drag()

    def handle_escape(self) -> bool:
        activity = self.activity()
        if activity is Activity.EDITING_VISIBILITY:
            return self._visibility.handle_escape()

        if activity is Activity.GRID_SESSION:
            return self._grid_tool.handle_escape()

        if activity is Activity.CHOOSING_OPERATING_POINT:
            return self._load_lines.cancel_pick(message=STR.OPERATING_MSG_NOT_CHANGED)

        if activity is Activity.PICKING_AXES:
            return self._axis_tool.handle_escape()

        return False

    def handle_enter(self, finish: bool = False) -> bool:
        if self._visibility.active:
            return self._visibility.handle_enter()

        return self._grid_tool.handle_enter(finish=finish)

    def grid_labels_forced(self) -> bool:
        return self._grid_tool.active

    def grid_hidden_line(self) -> LoadLineKind | None:
        return self._grid_tool.hidden_kind()

    def grid_gauge(self) -> Gauge | None:
        return self._grid_tool.gauge()

    def gauge_step(self, kind: StepKind, direction: int, fast: bool) -> bool:
        return self._grid_tool.step(kind=kind, direction=direction, fast=fast)

    def gauge_wheel(self, notches: float, fast: bool = False) -> bool:
        return self._grid_tool.wheel(notches=notches, fast=fast)

    def zoom_pivot(self) -> ImagePoint | None:
        return self._grid_tool.zoom_pivot()

    # ---- the load line and what hangs on it
    def _grid_tangent_entries(self, here: ViewportPoint, tick: TangentHit) -> list[MenuEntry | None]:
        """On a grid tangent: its commands (and the operating point's, if it is there too)."""
        grid = self._grid_tool
        free = not grid.locked(tick.kind)
        entries: list[MenuEntry | None] = []
        if (self._load_lines.operating_chosen() and not self._load_lines.operating_locked()
                and self._load_lines.near_operating_point(here)):
            entries += [MenuEntry(STR.MENU_OPERATING_REMOVE, self._remove_operating_point), None]
        entries += [
                MenuEntry(
                        STR.MENU_GRID_EDIT_VOLTAGE,
                        lambda: grid.edit_voltage(tangent=tick.tangent, kind=tick.kind),
                        enabled=free),
                MenuEntry(
                        STR.MENU_GRID_ADJUST,
                        lambda: grid.start_adjust(tangent=tick.tangent, kind=tick.kind),
                        enabled=free),
                MenuEntry(
                        STR.MENU_GRID_REMOVE,
                        lambda: grid.remove_point(tangent=tick.tangent, kind=tick.kind),
                        enabled=free)]
        return entries

    def _set_operating_entries(self, here: ViewportPoint) -> list[MenuEntry]:
        """Right-click items that move a chosen operating point: to the click, and (once the grid tangents give it) to
        where the swing is largest."""
        tool = self._load_lines
        entries = [MenuEntry(STR.MENU_OPERATING_SET, lambda: tool.set_operating_here(here))]
        if tool.maximum_swing_V() is not None:
            entries.append(MenuEntry(STR.MENU_OPERATING_MAX_SWING, self._set_operating_point_for_maximum_swing))

        return entries

    def _grid_entries(self, here: ViewportPoint, kind: LoadLineKind) -> list[MenuEntry]:
        """Right-click menu items for the grid tangents of this kind of load line: mark them (only if there are none,
        as marking replaces points; it starts at the click) and add one. Both are disabled while they are locked."""
        line = self._grid_tool.line_of(kind)
        name = STR.LINE_KIND_DC if kind is LoadLineKind.DC else STR.LINE_KIND_AC
        free = not self._grid_tool.locked(kind)
        entries: list[MenuEntry] = []
        if line is None or not line.tangents():
            entries.append(
                    MenuEntry(
                            STR.MENU_GRID_MARK.format(kind=name),
                            lambda: self._mark_grid_tangents_at(here=here, kind=kind),
                            enabled=free))
        entries.append(
                MenuEntry(
                        STR.MENU_GRID_ADD.format(kind=name),
                        lambda: self._grid_tool.start_add(here=here, kind=kind),
                        enabled=free))
        return entries

    def _dc_line_entries(self, here: ViewportPoint) -> list[MenuEntry]:
        """Right-click items for the DC load line itself: those of its grid tangents, and remove it (disabled while the
        operating point is locked)."""
        entries = self._grid_entries(here=here, kind=LoadLineKind.DC)
        entries.append(
                MenuEntry(
                        STR.MENU_REMOVE_LINE.format(line=STR.LINE_DC),
                        self._clear_load_line,
                        enabled=not self._load_lines.operating_locked()))
        return entries

    def _ac_line_entries(self, here: ViewportPoint) -> list[MenuEntry]:
        """Right-click items for an AC load line that is there: those of its grid tangents, and remove it."""
        entries = self._grid_entries(here=here, kind=LoadLineKind.AC)
        entries.append(MenuEntry(STR.MENU_REMOVE_LINE.format(line=STR.LINE_AC), self._remove_ac_load_line))
        return entries

    def _dc_load_line_entries(self, here: ViewportPoint, global_pos: GlobalPoint) -> list[MenuEntry | None]:
        """On the DC load line: set the operating point there, edit or remove it (on the operating point), mark or add
        grid tangents, remove the line."""
        tool = self._load_lines
        entries: list[MenuEntry | None] = []
        if tool.operating_chosen() and tool.operating_locked():
            entries.append(MenuEntry(STR.MENU_OPERATING_LOCKED, lambda: None, enabled=False))
        elif tool.operating_chosen():
            entries += self._set_operating_entries(here)

        if tool.operating_chosen() and not tool.operating_locked() and tool.near_operating_point(here):
            entries.append(
                    MenuEntry(
                            STR.MENU_OPERATING_EDIT,
                            self._set_operating_point_by_parameters,
                            enabled=operating_params.may_be_defined(self.host.doc.load_line)))
            entries.append(MenuEntry(STR.MENU_OPERATING_REMOVE, self._remove_operating_point))

        entries += self._dc_line_entries(here)
        entries.append(None)
        entries.append(self._visibility_entry(section=Section.DC, global_pos=global_pos))
        return entries

    def _operating_point_entries(self, here: ViewportPoint, global_pos: GlobalPoint) -> list[MenuEntry | None]:
        """On the operating point: the operating point's commands, then those of both load lines
        (`_both_lines_entries`)."""
        tool = self._load_lines
        operating: list[MenuEntry | None] = []
        if tool.operating_chosen() and not tool.operating_locked():
            operating += self._set_operating_entries(here)
            if operating_params.may_be_defined(self.host.doc.load_line):
                operating.append(MenuEntry(STR.MENU_OPERATING_EDIT, self._set_operating_point_by_parameters))
            operating.append(MenuEntry(STR.MENU_OPERATING_REMOVE, self._remove_operating_point))

        return self._both_lines_entries(here=here, global_pos=global_pos, operating=operating)

    def _both_lines_entries(
            self,
            here: ViewportPoint,
            global_pos: GlobalPoint,
            operating: Sequence[MenuEntry | None] = ()) -> list[MenuEntry | None]:
        """The commands of both load lines in one menu, in groups (`operating`, the DC load line, the AC load line) with
        what could not be done left out, and one "Visibility..." for both lines. Used on the operating point and where
        the two lines are drawn on top of each other."""
        line = self.host.doc.load_line
        assert line is not None  # RI#9: on the operating point, or where both lines are: there is a load line

        dc = [entry for entry in self._dc_line_entries(here) if entry.enabled]

        if line.ac_load is None:
            ac = [MenuEntry(STR.MENU_AC_LOAD, self._set_ac_load_line)]
        else:
            ac = self._ac_line_entries(here)

        return _separated(
                [operating,
                 dc,
                 ac,
                 [self._visibility_entry(section=Section.LOAD_LINES, global_pos=global_pos)]])

    def _ac_load_line_entries(self, here: ViewportPoint, global_pos: GlobalPoint) -> list[MenuEntry | None]:
        """On the AC load line: mark or add its grid tangents, remove the line (with its tangents)."""
        return [*self._ac_line_entries(here),
                None,
                self._visibility_entry(section=Section.AC, global_pos=global_pos)]

    def _mark_grid_tangents(self) -> None:
        if self._allowed_operations().load_line_commands:
            self._grid_tool.start_marking()

    def _mark_ac_grid_tangents(self) -> None:
        if self._allowed_operations().load_line_commands:
            self._grid_tool.start_marking(kind=LoadLineKind.AC)

    def _remove_ac_grid_tangents(self) -> None:
        if self._allowed_operations().load_line_commands:
            self._load_lines.remove_grid_tangents(kind=LoadLineKind.AC)

    def _mark_grid_tangents_at(self, here: ViewportPoint, kind: LoadLineKind) -> None:
        """Mark grid tangents... chosen from the right-click menu: the first pin starts where the click was."""
        if self._allowed_operations().load_line_commands:
            self._grid_tool.start_marking(here=here, kind=kind)

    def _finish_marking_grid(self) -> None:
        self._grid_tool.finish()

    def _cancel_marking_grid(self) -> None:
        self._grid_tool.request_cancel()

    def _clear_load_line(self) -> None:
        if (self._allowed_operations().load_line_commands  # RI#10
                and self.host.doc.load_line is not None
                and not self._load_lines.operating_locked()):
            self._load_lines.clear()

    def _select_operating_point(self) -> None:
        if self._allowed_operations().load_line_commands:
            self._load_lines.start_pick()

    def _set_operating_point_by_parameters(self) -> None:
        if self._allowed_operations().load_line_commands:  # RI#10
            self._load_lines.ask_operating_by_parameters()

    def _set_operating_point_for_maximum_swing(self) -> None:
        if self._allowed_operations().load_line_commands:
            self._load_lines.set_operating_for_maximum_swing()

    def _set_distortion_level(self) -> None:
        if self._allowed_operations().load_line_commands:
            self._load_lines.ask_distortion_level()

    def _remove_operating_point(self) -> None:
        if self._allowed_operations().load_line_commands:  # RI#10
            self._load_lines.remove_operating_point()

    def _set_ac_load_line(self) -> None:
        if self._allowed_operations().load_line_commands:
            self._load_lines.ask_ac_load()

    def _remove_ac_load_line(self) -> None:
        if self._allowed_operations().load_line_commands:
            self._load_lines.remove_ac_load()

    def _remove_grid_tangents(self) -> None:
        if self._allowed_operations().load_line_commands:  # RI#10
            self._load_lines.remove_grid_tangents()


_MODES = {mode.mode_id: mode for mode in (EmptyMode, GraphMode)}


def mode_for(mode_id: ModeId, host: MainWindow) -> EmptyMode:
    """A new mode object for this mode."""
    return _MODES[mode_id](host)
