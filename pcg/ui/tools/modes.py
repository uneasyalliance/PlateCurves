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
and `leave()` is called when it is exited. `GraphMode` owns the tools: `axis_tool` (an `AxisTool`), `load_lines` (a
`LoadLineTool`) and `grid_tool` (a `GridTool`). What can be done follows from what the document has (axes, a load
line, grid tangents), not from a stage the work is in. The mode also says which menus the menu bar has and which of
their items are enabled (`menu_state()`).

The host is the main window. The modes use its attributes doc, image, view and scene and the methods
set_modified(modified) and commit(message=)."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

from PySide6.QtCore import QPoint, QPointF

from ...core.activity import Activity, AllowedOperations, allowed_operations
from ...core.axis_calibration import AXIS_POINT_NAMES
from ...core.constants import DEFAULT_GRID_CURRENT_V
from .axis_tool import AxisTool
from ..dialogs import NumberField, ask_anyway, ask_optional_numbers, ask_text, show_notice
from ...core.display import Background
from ...core.filekinds import GRAPH_FILE
from ...core.free_label import FreeLabel
from ...core.electrical_limits import ELECTRICAL_LIMITS, ElectricalLimit
from ... import strings as STR
from ...core import labels, operating_params
from ...core.aliases import Point
from ...calc.gauge_geometry import Gauge
from .grid_tool import GridState, GridTool, TangentHit
from ...core.labels import AC_LOAD_LABEL, LOAD_LINE_LABEL, LabelKind, LabelRef
from ...core.tangent_line import LineKind
from ...presentation.visibility_items import Section
from .visibility_tool import VisibilityTool
from ...calc.limit_geometry import nearest_limit, on_axes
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


class MenuEntry(NamedTuple):
    """One item of a menu built from the modes' answers (the Graph menu and the right-click menus)."""

    text: str
    slot: Callable | None  # None for an item that opens a submenu
    enabled: bool = True
    checked: bool | None = None  # None = not a checkable item
    items: tuple[MenuEntry | None, ...] = ()  # the submenu (MenuEntry, None for a separator)


@dataclass(frozen=True)
class MenuState:
    """The menu bar for a mode: `menus` are the top-level menus present, in order ("file", "graph",
    "load_line", "view", "help"); the other fields say which items are enabled. (The contents of the
    Graph menu come from `graph_menu_entries()`.)"""

    menus: tuple
    can_draw: bool = False  # Load Line > Draw DC Load Line is enabled (shown while there is no DC load line)
    has_load_line: bool = False  # the DC load line is there: Remove DC load line is shown, not Draw
    clear_load_line: bool = False  # Load Line > Remove DC load line is enabled
    select_operating_point: bool = False  # Load Line > Select operating point
    set_operating_by_parameters: bool = False  # Load Line > Set operating point by parameters (2+ grid tangents)
    set_operating_max_swing: bool = False  # Load Line > Set operating point for maximum swing (grid tangents give it)
    set_distortion_level: bool = False  # Load Line > Distortion test level... (the distortion can be estimated)
    remove_operating_point: bool = False
    set_ac_load: bool = False  # Load Line > AC load line... is enabled (shown while there is no AC load line)
    has_ac_load: bool = False  # the AC load line is there: Remove AC load line is shown, not AC load line...
    remove_ac_load: bool = False  # Load Line > Remove AC load line is enabled
    mark_grid: bool = False  # Load Line > Mark DC grid tangents... is enabled (shown while there are none)
    has_grid_tangents: bool = False  # the DC load line has grid tangents: Remove is shown, not Mark
    remove_grid_tangents: bool = False  # Load Line > Remove DC grid tangents is enabled
    mark_ac_grid: bool = False  # Load Line > Mark AC grid tangents... is enabled (shown while there are none)
    has_ac_grid_tangents: bool = False  # the AC load line has grid tangents: Remove is shown, not Mark
    remove_ac_grid_tangents: bool = False  # Load Line > Remove AC grid tangents is enabled
    done_grid: bool = False  # Done marking is enabled (there are enough points) ...
    cancel_grid: bool = False  # ... Cancel marking is (always, while marking)
    marking_grid: bool = False  # ... replaced by Done marking grid tangents while they are marked
    busy: bool = False  # a grid session runs: only View, Help, Done / Cancel and Quit work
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
    def on_click(self, pt: QPointF) -> None:
        """A click on the image at scene position `pt` (sent only while a point is being picked)."""

    def on_drag(self, pt: QPointF) -> None:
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

    def can_drag_operating(self, viewport_pt: Point) -> bool:
        """True if a press at this viewport position can start dragging the operating point."""
        return False

    def drag_operating_to(self, viewport_pt: Point) -> None:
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

    def grid_hidden_line(self) -> LineKind | None:
        """The load line (DC or AC) that is left out of the drawing while tangents are marked on the other one."""
        return None

    def grid_gauge(self) -> Gauge | None:
        """The tangent gauge to draw (None when no grid tangent is being picked)."""
        return None

    def gauge_step(self, kind: str, direction: int, fast: bool) -> bool:
        """An arrow key or panel button that slides or turns the tangent gauge. Returns True if it was used."""
        return False

    def gauge_wheel(self, notches: float, fast: bool = False) -> bool:
        """Space + scroll: turns the tangent gauge. Returns True if it was used."""
        return False

    def zoom_pivot(self) -> Point | None:
        """The scene point the menu and keyboard zoom commands keep still (None: the pointer, as for the wheel)."""
        return None

    def hover(self, scene_pt: QPointF) -> str | None:
        """The pointer moved over the image. Returns the tooltip text, or None for no tooltip."""
        return None

    def graph_menu_entries(self, add_label: MenuEntry | None = None) -> list[MenuEntry | None]:
        """The items of the Graph menu (MenuEntry, None for a separator). The general right-click menu is the same
        list, with `add_label` (Add label here...) above the label backgrounds."""
        return []

    def context_menu_entries(self, global_pos: QPoint) -> list[MenuEntry | None]:
        """The right-click menu as a list of MenuEntry, with None for a separator."""
        return []

    # ---- commands
    def start_define_axes(self) -> None:
        pass

    def edit_visibility(self, section: Section | None = None, near: QPoint | None = None) -> None:
        pass

    def edit_limits(self) -> None:
        pass

    def remove_limit(self, limit: ElectricalLimit) -> None:
        pass

    def set_all_label_backgrounds(self, background: Background) -> None:
        pass

    def draw_resistor_load_line(self) -> None:
        pass

    def draw_resistor_cathode_load_line(self) -> None:
        pass

    def draw_constant_current_load_line(self) -> None:
        pass

    def clear_load_line(self) -> None:
        pass

    def select_operating_point(self) -> None:
        pass

    def set_operating_point_by_parameters(self) -> None:
        pass

    def set_operating_point_for_maximum_swing(self) -> None:
        pass

    def set_distortion_level(self) -> None:
        pass

    def remove_operating_point(self) -> None:
        pass

    def set_ac_load_line(self) -> None:
        pass

    def remove_ac_load_line(self) -> None:
        pass

    def remove_grid_tangents(self) -> None:
        pass

    def mark_grid_tangents(self) -> None:
        pass

    def mark_ac_grid_tangents(self) -> None:
        pass

    def remove_ac_grid_tangents(self) -> None:
        pass

    def finish_marking_grid(self) -> None:
        pass

    def cancel_marking_grid(self) -> None:
        pass


class GraphMode(EmptyMode):
    """A graph is open: define and edit the axes, mark the electrical limits, draw a DC load line, mark grid tangents
    and choose the operating point, in whatever order the document allows. The tools are all here; a command that needs
    something the document lacks (a load line needs axes, grid tangents need a load line) is simply not offered."""

    mode_id = ModeId.GRAPH

    def __init__(self, host: MainWindow) -> None:
        super().__init__(host)
        self.axis_tool = AxisTool(view=host.view, scene=host.scene, host=host)
        self.load_lines = LoadLineTool(host)
        self.grid_tool = GridTool(host, self.load_lines)
        self.visibility = VisibilityTool(host)

    def reset(self) -> None:
        self.axis_tool.cancel(message=None)  # a point being picked, the circle near a point
        self.load_lines.reset()  # a operating point being chosen
        self.grid_tool.reset()  # grid tangents being marked
        self.visibility.reset()  # the visibility popup (counts as Cancel)

    def activity(self) -> Activity:
        """What is underway, from the tools (they own their own states)."""
        if self.visibility.active:
            return Activity.EDITING_VISIBILITY

        if self.grid_tool.active:
            return Activity.GRID_SESSION

        if self.load_lines.picking:
            return Activity.CHOOSING_OPERATING_POINT

        if self.axis_tool.picking:
            return Activity.PICKING_AXES

        return Activity.IDLE

    def allowed_operations(self) -> AllowedOperations:
        """What may be done now: from the document and from what is underway (see `activity.py`)."""
        return allowed_operations(doc=self.host.doc, image_open=self.host.image is not None, activity=self.activity())

    def menu_state(self) -> MenuState:
        d = self.host.doc
        line = d.load_line
        can = self.allowed_operations()
        busy = self.activity() is not Activity.IDLE
        if d.axes is None:  # (the Load Line menu appears once there are axes to draw on)
            return MenuState(
                    menus=(
                            "file",
                            "graph",
                            "view",
                            "help"),
                    busy=busy,
                    close=can.close)

        shown = line is not None and line.is_visible(d.axes)
        commands = can.load_line_commands
        tangents = line is not None and bool(line.grid_tangents)
        has_ac = line is not None and line.ac_load is not None
        ac_tangents = self.load_lines.ac_tangents()
        chosen = self.load_lines.operating_chosen()  # (the operating point of a line with Rk is calculated)
        locked = self.load_lines.operating_locked()  # (an AC load line goes through it)
        return MenuState(
                menus=(
                        "file",
                        "graph",
                        "load_line",
                        "view",
                        "help"),
                can_draw=can.draw_load_line,
                has_load_line=line is not None,
                clear_load_line=commands and not locked,
                select_operating_point=commands and shown and chosen and not locked,
                set_operating_by_parameters=(
                        commands and shown and chosen and not locked and operating_params.may_be_defined(line)),
                set_operating_max_swing=(
                        commands and shown and self.load_lines.maximum_swing_V() is not None),
                set_distortion_level=commands and shown and self.load_lines.distortion_available(),
                remove_operating_point=(
                        commands and line is not None and line.operating_point_plate_V is not None and not locked),
                set_ac_load=commands and line is not None and line.operating_V() is not None,
                has_ac_load=has_ac,
                remove_ac_load=commands and has_ac,
                mark_grid=commands,
                has_grid_tangents=tangents,
                remove_grid_tangents=commands and tangents,
                mark_ac_grid=commands and has_ac,
                has_ac_grid_tangents=ac_tangents,
                remove_ac_grid_tangents=commands and ac_tangents,
                marking_grid=self.grid_tool.state is GridState.MARKING,
                done_grid=self.grid_tool.can_finish(),
                cancel_grid=self.grid_tool.can_cancel(),
                busy=busy,
                close=can.close)

    # ---- saving
    def can_save_as(self) -> bool:
        """A graph without axes can't be saved (a file without them would be useless); nor while anything is
        underway."""
        return self.allowed_operations().save

    def document_modified(self) -> None:
        doc = self.host.doc
        if GRAPH_FILE.key not in doc.file_paths:
            # Changes to a freshly imported image or an opened template: from now on this is an unsaved graph
            doc.title_name = STR.TITLE_UNTITLED

    def _voltage_current_tooltip_text(self, scene_pt: QPointF) -> str | None:
        """The tooltip text for the pointer at `scene_pt`: the graph's volts and milliamps at that
        spot, like "200.0 V,  46.2 mA". None when the pointer is not inside the plot rectangle
        or the axes are not defined yet (no tooltip then)."""
        a = self.host.doc.axes
        if a is None or self.host.image is None:
            return None

        sx, sy = scene_pt.x(), scene_pt.y()
        if not a.contains(px=sx, py=sy):
            return None

        volts, ma = a.to_data(px=sx, py=sy)
        return STR.POINT_READING.format(volts=STR.volts(volts), ma=STR.milliamps(ma))

    def hover(self, scene_pt: QPointF) -> str | None:
        here = self.host.view.viewport_point(x=scene_pt.x(), y=scene_pt.y())
        activity = self.activity()
        if activity is Activity.EDITING_VISIBILITY:
            return None

        if activity is Activity.GRID_SESSION:
            return None  # (the pointer does nothing then: a press pins the gauge, see on_click / on_drag)

        if activity is Activity.CHOOSING_OPERATING_POINT:
            self.load_lines.on_pick_hover(here)
            return None

        tool = self.axis_tool
        tool.update_near(scene_pt)
        if activity is Activity.PICKING_AXES:
            tool.on_pick_hover(scene_pt)
            return None

        self.load_lines.update_near(here)
        return self.load_lines.operating_tooltip(here) or self._voltage_current_tooltip_text(scene_pt)

    def _axes_entries(self) -> list[MenuEntry]:
        """The Graph menu item for the axes: Define until they are defined, then "Visibility..."."""
        d = self.host.doc
        if d.axes is None:
            return [MenuEntry(text=STR.AXES_DEFINE, slot=self.start_define_axes)]

        return [MenuEntry(text=STR.VISIBILITY_MENU, slot=self.edit_visibility)]

    def graph_menu_entries(self, add_label: MenuEntry | None = None) -> list[MenuEntry | None]:
        """The Graph menu: the axes item ("Visibility..."), then "Electrical limits...", then the label backgrounds
        (below "Add label here..." in the right-click menu, which passes it), in groups separated by lines."""
        d = self.host.doc
        groups = [group for group in (self._axes_entries(),) if group]
        limit_entries = [MenuEntry(text=STR.LIMITS_EDIT, slot=self.edit_limits, enabled=d.axes is not None)]
        groups.append(limit_entries)
        if d.axes is not None:
            label_entries = [self._label_backgrounds_entry()]
            if add_label is not None:
                label_entries.insert(0, add_label)
            groups.append(label_entries)
        return [entry for group in groups for entry in group]

    def _background_entry(self, background: Background) -> MenuEntry:
        return MenuEntry(
                text=STR.background_name(value=background.value, capital=True),
                slot=lambda: self.set_all_label_backgrounds(background))

    def _label_backgrounds_entry(self) -> MenuEntry:
        """The Graph menu item with the submenu that gives every label the same background."""
        return MenuEntry(
                text=STR.LABELS_ALL_BACKGROUNDS,
                slot=None,
                items=tuple(self._background_entry(background) for background in Background))

    def can_edit_labels(self) -> bool:
        return self.allowed_operations().context_menu

    def _element_menu_entries(self, global_pos: QPoint) -> list[MenuEntry | None] | None:
        """The right-click menu of the element under the pointer (an axis point, a grid tangent, the load line), or
        None if there is none there."""
        here = self.host.view.viewport_point_of_global(global_pos)
        tick = self.grid_tool.nearest_point(here)
        if tick is not None:  # on a grid tangent: its commands win over the rest
            return self._grid_tangent_entries(here=here, tick=tick)

        entries = self._axis_point_entries(global_pos)
        if entries is not None:
            return entries

        lines = self.load_lines.lines_at(here)
        if len(lines) == 2:  # (the lines are drawn on top of each other here)
            return self._both_lines_entries(here=here, global_pos=global_pos)

        if lines == (LineKind.AC,):
            return self._ac_load_line_entries(here=here, global_pos=global_pos)

        if lines == (LineKind.DC,):
            return self._load_line_entries(here=here, global_pos=global_pos)

        return None

    def _axis_point_entries(self, global_pos: QPoint) -> list[MenuEntry | None] | None:
        """On an axis point: only the commands for that point."""
        tool = self.axis_tool
        near = tool.axis_point_near(global_pos) if self.host.doc.axes is not None else None
        if near is None:
            return None

        name = AXIS_POINT_NAMES[near]
        return [MenuEntry(text=STR.AXIS_EDIT.format(name=name), slot=lambda: self._edit_axis_point(near)),
                MenuEntry(text=STR.AXIS_SELECT_NEW.format(name=name), slot=lambda: self._select_new_axis_point(near)),
                None,
                self._visibility_entry(section=Section.AXES, global_pos=global_pos)]

    def _axis_points_locked(self) -> bool:
        """True (after telling the user why) if the axis points can't be changed now."""
        reason = self.allowed_operations().axis_points_lock_reason
        if reason is None:
            return False

        show_notice(parent=self.host, title=STR.AXES_LOCKED_TITLE, message=reason)
        return True

    def _edit_axis_point(self, index: str) -> None:
        if not self._axis_points_locked():
            self.axis_tool.edit_axis_point(index)

    def _select_new_axis_point(self, index: str) -> None:
        if not self._axis_points_locked():
            self.axis_tool.select_new_axis_point(index)

    def _limit_at(self, global_pos: QPoint) -> ElectricalLimit | None:
        """The shown limit curve / line the screen position is on, if any."""
        view = self.host.view
        return nearest_limit(
                doc=self.host.doc,
                to_viewport=view.viewport_point,
                here=view.viewport_point_of_global(global_pos),
                tolerance=NEAR_LIMIT_PIXELS)

    def context_menu_entries(self, global_pos: QPoint) -> list[MenuEntry | None]:
        """The right-click menu, by what is under the pointer. First match wins: the operating point (the commands of
        both load lines), a label, an element of the mode
        (a grid tangent, an axis point, a load line), the axes (on an axis line or outside the plot rectangle), a limit
        curve / line, else the general menu (the Graph menu with "Add label here...")."""
        host = self.host
        if not self.allowed_operations().context_menu:
            return []

        here = host.view.viewport_point_of_global(global_pos)
        if self.load_lines.on_operating_point(here):  # (the operating point comes before everything else)
            return self._operating_point_entries(here=here, global_pos=global_pos)

        ref = host.overlay.label_at(host.view.scene_point_of_global(global_pos))
        if ref is not None:
            return self.label_menu_entries(ref=ref, global_pos=global_pos)

        entries = self._element_menu_entries(global_pos)
        if entries is not None:
            return entries

        if host.doc.axes is None:
            return self.graph_menu_entries()

        at = host.view.scene_point_of_global(global_pos)
        add_label = MenuEntry(text=STR.LABEL_ADD, slot=lambda: self.add_label(at))
        if on_axes(
                doc=host.doc,
                to_viewport=host.view.viewport_point,
                here=host.view.viewport_point_of_global(global_pos),
                tolerance=NEAR_LIMIT_PIXELS):
            return [self._visibility_entry(section=Section.AXES, global_pos=global_pos),
                    add_label,
                    self._label_backgrounds_entry()]

        limit = self._limit_at(global_pos)
        if limit is not None:
            return self.limit_menu_entries(limit=limit, global_pos=global_pos)

        return self.graph_menu_entries(add_label=add_label)

    def label_menu_entries(self, ref: LabelRef, global_pos: QPoint) -> list[MenuEntry | None]:
        """The menu of a label: edit its text or remove it (a label of the user's own), choose its background and
        border, and (not for the user's own labels) "Visibility..." for the group it belongs to."""
        entries: list[MenuEntry | None] = []
        if labels.is_free(ref):
            entries.append(MenuEntry(text=STR.LABEL_EDIT_TEXT, slot=lambda: self.edit_label_text(ref)))
            entries.append(MenuEntry(text=STR.LABEL_REMOVE, slot=lambda: self.delete_label(ref)))
        current = labels.background(doc=self.host.doc, ref=ref)
        entries.append(
                MenuEntry(
                        text=STR.LABEL_BACKGROUND,
                        slot=None,
                        items=self._label_background_entries(ref=ref, current=current)))
        entries.append(
                MenuEntry(
                        text=STR.LABEL_BORDER,
                        slot=lambda: self.toggle_label_border(ref),
                        checked=labels.border(doc=self.host.doc, ref=ref)))
        section = self._label_section(ref)
        if section is not None:
            entries.append(None)
            entries.append(self._visibility_entry(section=section, global_pos=global_pos))
        return entries

    @staticmethod
    def _label_section(ref: LabelRef) -> Section | None:
        """The popup section a label belongs to (the axis titles, the load line labels), None for the rest."""
        if labels.is_axis_title(ref):
            return Section.AXES

        if ref.kind is LabelKind.LIMIT:
            return Section.LIMITS

        if ref == LOAD_LINE_LABEL:
            return Section.DC

        if ref == AC_LOAD_LABEL:
            return Section.AC

        return None

    def _label_background_entries(self, ref: LabelRef, current: Background) -> tuple[MenuEntry, ...]:
        """The background choices for one label, the current one checked."""
        return tuple(self._label_background_entry(ref=ref, background=b, current=current) for b in Background)

    def _label_background_entry(self, ref: LabelRef, background: Background, current: Background) -> MenuEntry:
        return MenuEntry(
                text=STR.background_name(value=background.value, capital=True),
                slot=lambda: self.set_label_background(ref=ref, background=background),
                checked=background is current)

    def limit_menu_entries(self, limit: ElectricalLimit, global_pos: QPoint) -> list[MenuEntry | None]:
        """The menu of a limit curve / line: remove it, and "Visibility..." for the limits."""
        return [MenuEntry(text=limit.remove_text, slot=lambda: self.remove_limit(limit)),
                None,
                self._visibility_entry(section=Section.LIMITS, global_pos=global_pos)]

    def edit_visibility(self, section: Section | None = None, near: QPoint | None = None) -> None:
        """Open the visibility popup (see visibility_tool.py): show or hide groups and items of the overlay, live. From
        a right-click menu it has only `section` (the axes, the DC or the AC load line), near the click."""
        if self.host.doc.axes is None or not self.allowed_operations().context_menu:
            return

        self.visibility.start(section=section, near=near)

    def _visibility_entry(self, section: Section, global_pos: QPoint) -> MenuEntry:
        """The right-click item that opens the popup for one section, near the click."""
        return MenuEntry(text=STR.VISIBILITY_MENU, slot=lambda: self.edit_visibility(section=section, near=global_pos))

    def edit_limits(self) -> None:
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
                    fields=[
                            *[NumberField(label=limit.field_label, text=_box_text(value))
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
                        value=STR.scaled(number=value, unit=limit.unit)))
        if messages:
            host.commit(message=" ".join(messages))

    def remove_limit(self, limit: ElectricalLimit) -> None:
        host = self.host
        if limit.value(host.doc) is None:
            return

        limit.remove(host.doc)
        host.commit(message=STR.LIMIT_MSG_REMOVED.format(description=limit.description))

    def add_label(self, at: Point) -> None:
        """Add a label of the user's own, starting at this place on the image (the text is asked for)."""
        host = self.host
        if host.doc.axes is None or not self.allowed_operations().context_menu:
            return

        text = ask_text(parent=host, title=STR.LABEL_NAME_FREE, prompt=STR.LABEL_TEXT_PROMPT)
        if text is None:
            return

        host.doc.free_labels.append(FreeLabel(text=text, x_px=at[0], y_px=at[1]))
        host.commit()

    def edit_label_text(self, ref: LabelRef) -> None:
        """Change the text of one of the user's own labels."""
        host = self.host
        index = labels.free_index(doc=host.doc, ref=ref)
        if index is None:
            return

        current = host.doc.free_labels[index]
        text = ask_text(
                parent=host,
                title=STR.LABEL_NAME_FREE,
                prompt=STR.LABEL_TEXT_PROMPT,
                text=current.text)
        if text is None or text == current.text:
            return

        host.doc.free_labels[index] = current.with_text(text)
        host.commit()

    def delete_label(self, ref: LabelRef) -> None:
        """Remove one of the user's own labels."""
        host = self.host
        index = labels.free_index(doc=host.doc, ref=ref)
        if index is None:
            return

        del host.doc.free_labels[index]
        host.commit()

    def set_label_background(self, ref: LabelRef, background: Background) -> None:
        """Choose the background of one label."""
        host = self.host
        if labels.background(doc=host.doc, ref=ref) is background:
            return

        labels.set_background(doc=host.doc, ref=ref, new=background)
        host.commit()

    def toggle_label_border(self, ref: LabelRef) -> None:
        """Turn the border of one label on or off."""
        host = self.host
        labels.set_border(doc=host.doc, ref=ref, new=not labels.border(doc=host.doc, ref=ref))
        host.commit()

    def set_all_label_backgrounds(self, background: Background) -> None:
        """Give every label the same background."""
        host = self.host
        if host.doc.axes is None:
            return

        if host.doc.set_label_backgrounds(background):
            host.commit()

    def draw_resistor_load_line(self) -> None:
        if self.allowed_operations().draw_load_line:
            self.load_lines.draw_resistor()

    def draw_resistor_cathode_load_line(self) -> None:
        if self.allowed_operations().draw_load_line:
            self.load_lines.draw_resistor_cathode()

    def draw_constant_current_load_line(self) -> None:
        if self.allowed_operations().draw_load_line:
            self.load_lines.draw_constant_current()

    def start_define_axes(self) -> None:
        if self.allowed_operations().define_axes:
            self.axis_tool.start_define()

    # ---- the pointer
    def on_drag(self, pt: QPointF) -> None:
        if self.grid_tool.active:
            self.grid_tool.on_drag(self.host.view.viewport_point(x=pt.x(), y=pt.y()))

    def on_click(self, pt: QPointF) -> None:
        here = self.host.view.viewport_point(x=pt.x(), y=pt.y())
        activity = self.activity()
        if activity is Activity.EDITING_VISIBILITY:
            return

        if activity is Activity.GRID_SESSION:
            self.grid_tool.on_click(here)
        elif activity is Activity.CHOOSING_OPERATING_POINT:
            self.load_lines.on_pick_click(here)
        else:  # (picking axes, or idle: a click on an axis point)
            self.axis_tool.on_click(pt)

    def pointer_exited_viewport(self) -> None:
        self.axis_tool.set_near(None)
        self.load_lines.update_near(None)
        self.load_lines.pointer_exited()

    def axes_forced(self) -> bool:
        return self.axis_tool.near_point is not None

    def load_line_highlighted(self) -> bool:
        return self.load_lines.highlighted

    def ac_line_highlighted(self) -> bool:
        return self.load_lines.ac_highlighted

    def operating_preview(self) -> float | None:
        return self.load_lines.preview

    def can_drag_operating(self, viewport_pt: Point) -> bool:
        return (self.allowed_operations().context_menu and not self.load_lines.picking
                and self.load_lines.operating_chosen() and not self.load_lines.operating_locked()
                and self.load_lines.near_operating_point(viewport_pt))

    def drag_operating_to(self, viewport_pt: Point) -> None:
        self.load_lines.drag_to(viewport_pt)

    def finish_operating_drag(self) -> None:
        self.load_lines.finish_drag()

    def cancel_operating_drag(self) -> None:
        self.load_lines.cancel_drag()

    def handle_escape(self) -> bool:
        activity = self.activity()
        if activity is Activity.EDITING_VISIBILITY:
            return self.visibility.handle_escape()

        if activity is Activity.GRID_SESSION:
            return self.grid_tool.handle_escape()

        if activity is Activity.CHOOSING_OPERATING_POINT:
            return self.load_lines.cancel_pick(message=STR.OPERATING_MSG_NOT_CHANGED)

        if activity is Activity.PICKING_AXES:
            return self.axis_tool.handle_escape()

        return False

    def handle_enter(self, finish: bool = False) -> bool:
        if self.visibility.active:
            return self.visibility.handle_enter()

        return self.grid_tool.handle_enter(finish=finish)

    def grid_labels_forced(self) -> bool:
        return self.grid_tool.busy

    def grid_hidden_line(self) -> LineKind | None:
        return self.grid_tool.hidden_kind()

    def grid_gauge(self) -> Gauge | None:
        return self.grid_tool.gauge()

    def gauge_step(self, kind: str, direction: int, fast: bool) -> bool:
        return self.grid_tool.step(kind=kind, direction=direction, fast=fast)

    def gauge_wheel(self, notches: float, fast: bool = False) -> bool:
        return self.grid_tool.wheel(notches=notches, fast=fast)

    def zoom_pivot(self) -> Point | None:
        return self.grid_tool.zoom_pivot()

    # ---- the load line and what hangs on it
    def _grid_tangent_entries(self, here: Point, tick: TangentHit) -> list[MenuEntry | None]:
        """On a grid tangent: its commands (and the operating point's, if it is there too)."""
        grid = self.grid_tool
        entries: list[MenuEntry | None] = []
        if (self.load_lines.operating_chosen() and not self.load_lines.operating_locked()
                and self.load_lines.near_operating_point(here)):
            entries += [MenuEntry(text=STR.MENU_OPERATING_REMOVE, slot=self.remove_operating_point), None]
        entries += [
                MenuEntry(
                        text=STR.MENU_GRID_EDIT_VOLTAGE,
                        slot=lambda: grid.edit_voltage(index=tick.number, kind=tick.kind)),
                MenuEntry(text=STR.MENU_GRID_ADJUST, slot=lambda: grid.start_adjust(index=tick.number, kind=tick.kind)),
                MenuEntry(text=STR.MENU_GRID_REMOVE, slot=lambda: grid.remove_point(index=tick.number, kind=tick.kind))]
        return entries

    def _load_line_entries(self, here: Point, global_pos: QPoint) -> list[MenuEntry | None]:
        """On the DC load line: set the operating point there, remove it (on the operating point), show or hide the
        line's label, remove the line."""
        tool = self.load_lines
        grid = self.grid_tool
        entries: list[MenuEntry | None] = []
        if tool.operating_chosen() and tool.operating_locked():
            entries.append(MenuEntry(text=STR.MENU_OPERATING_LOCKED, slot=lambda: None, enabled=False))
        elif tool.operating_chosen():
            entries.append(MenuEntry(text=STR.MENU_OPERATING_SET, slot=lambda: tool.set_operating_here(here)))
            if tool.maximum_swing_V() is not None:  # (only once the grid tangents give it)
                entries.append(
                        MenuEntry(text=STR.MENU_OPERATING_MAX_SWING, slot=self.set_operating_point_for_maximum_swing))
        if tool.operating_chosen() and not tool.operating_locked() and tool.near_operating_point(here):
            entries.append(
                    MenuEntry(
                            text=STR.MENU_OPERATING_EDIT,
                            slot=self.set_operating_point_by_parameters,
                            enabled=operating_params.may_be_defined(self.host.doc.load_line)))
            entries.append(MenuEntry(text=STR.MENU_OPERATING_REMOVE, slot=self.remove_operating_point))
        line = self.host.doc.load_line
        if line is None or not line.grid_tangents:  # (marking starts at the click; it replaces points, so only if none)
            entries.append(
                    MenuEntry(
                            text=STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_DC),
                            slot=lambda: self.mark_grid_tangents_at(here)))
        entries.append(
                MenuEntry(text=STR.MENU_GRID_ADD.format(kind=STR.LINE_KIND_DC), slot=lambda: grid.start_add(here)))

        entries.append(
                MenuEntry(
                        text=STR.MENU_REMOVE_LINE.format(line=STR.LINE_DC),
                        slot=self.clear_load_line,
                        enabled=not tool.operating_locked()))
        entries.append(None)
        entries.append(self._visibility_entry(section=Section.DC, global_pos=global_pos))
        return entries

    def _operating_point_entries(self, here: Point, global_pos: QPoint) -> list[MenuEntry | None]:
        """On the operating point: the operating point's commands, then those of both load lines
        (`_both_lines_entries`)."""
        tool = self.load_lines
        operating: list[MenuEntry | None] = []
        if tool.operating_chosen() and not tool.operating_locked():
            operating.append(MenuEntry(text=STR.MENU_OPERATING_SET, slot=lambda: tool.set_operating_here(here)))
            if tool.maximum_swing_V() is not None:
                operating.append(
                        MenuEntry(text=STR.MENU_OPERATING_MAX_SWING, slot=self.set_operating_point_for_maximum_swing))
            if operating_params.may_be_defined(self.host.doc.load_line):
                operating.append(MenuEntry(text=STR.MENU_OPERATING_EDIT, slot=self.set_operating_point_by_parameters))
            operating.append(MenuEntry(text=STR.MENU_OPERATING_REMOVE, slot=self.remove_operating_point))

        return self._both_lines_entries(here=here, global_pos=global_pos, operating=operating)

    def _both_lines_entries(
            self,
            here: Point,
            global_pos: QPoint,
            operating: Sequence[MenuEntry | None] = ()) -> list[MenuEntry | None]:
        """The commands of both load lines in one menu, in groups (`operating`, the DC load line, the AC load line) with
        what could not be done left out, and one "Visibility..." for both lines. Used on the operating point and where
        the two lines are drawn on top of each other."""
        tool = self.load_lines
        grid = self.grid_tool
        line = self.host.doc.load_line
        assert line is not None  # RI#9: on the operating point, or where both lines are: there is a load line

        dc: list[MenuEntry | None] = []
        if not line.grid_tangents:
            dc.append(
                    MenuEntry(
                            text=STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_DC),
                            slot=lambda: self.mark_grid_tangents_at(here)))
        dc.append(MenuEntry(text=STR.MENU_GRID_ADD.format(kind=STR.LINE_KIND_DC), slot=lambda: grid.start_add(here)))

        if not tool.operating_locked():
            dc.append(MenuEntry(text=STR.MENU_REMOVE_LINE.format(line=STR.LINE_DC), slot=self.clear_load_line))
        ac: list[MenuEntry | None] = []

        if line.ac_load is None:
            ac.append(MenuEntry(text=STR.MENU_AC_LOAD, slot=self.set_ac_load_line))
        else:
            if not tool.ac_tangents():
                ac.append(
                        MenuEntry(
                                text=STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_AC),
                                slot=lambda: self.mark_ac_grid_tangents_at(here)))
            ac.append(
                    MenuEntry(
                            text=STR.MENU_GRID_ADD.format(kind=STR.LINE_KIND_AC),
                            slot=lambda: grid.start_add(here=here, kind=LineKind.AC)))
            ac.append(MenuEntry(text=STR.MENU_REMOVE_LINE.format(line=STR.LINE_AC), slot=self.remove_ac_load_line))

        entries: list[MenuEntry | None] = []
        for group in (operating, dc, ac, [self._visibility_entry(section=Section.LOAD_LINES, global_pos=global_pos)]):
            if group:
                if entries:
                    entries.append(None)
                entries.extend(group)
        return entries

    def _ac_load_line_entries(self, here: Point, global_pos: QPoint) -> list[MenuEntry | None]:
        """On the AC load line: mark or add its grid tangents, show or hide its label, remove it (with its tangents)."""
        grid = self.grid_tool
        entries: list[MenuEntry | None] = []
        if not self.load_lines.ac_tangents():  # (marking replaces points, so only if none)
            entries.append(
                    MenuEntry(
                            text=STR.MENU_GRID_MARK.format(kind=STR.LINE_KIND_AC),
                            slot=lambda: self.mark_ac_grid_tangents_at(here)))
        entries.append(
                MenuEntry(
                        text=STR.MENU_GRID_ADD.format(kind=STR.LINE_KIND_AC),
                        slot=lambda: grid.start_add(here=here, kind=LineKind.AC)))
        entries.append(MenuEntry(text=STR.MENU_REMOVE_LINE.format(line=STR.LINE_AC), slot=self.remove_ac_load_line))
        entries.append(None)
        entries.append(self._visibility_entry(section=Section.AC, global_pos=global_pos))
        return entries

    def mark_grid_tangents(self) -> None:
        if self.allowed_operations().load_line_commands:
            self.grid_tool.start_marking()

    def mark_ac_grid_tangents(self) -> None:
        if self.allowed_operations().load_line_commands:
            self.grid_tool.start_marking(kind=LineKind.AC)

    def mark_ac_grid_tangents_at(self, here: Point) -> None:
        """Mark AC grid tangents... chosen from the right-click menu: the first pin starts where the click was."""
        if self.allowed_operations().load_line_commands:
            self.grid_tool.start_marking(here=here, kind=LineKind.AC)

    def remove_ac_grid_tangents(self) -> None:
        if self.allowed_operations().load_line_commands:
            self.load_lines.remove_grid_tangents(kind=LineKind.AC)

    def mark_grid_tangents_at(self, here: Point) -> None:
        """Mark grid tangents... chosen from the right-click menu: the first pin starts where the click was."""
        if self.allowed_operations().load_line_commands:
            self.grid_tool.start_marking(here=here)

    def finish_marking_grid(self) -> None:
        self.grid_tool.finish()

    def cancel_marking_grid(self) -> None:
        self.grid_tool.request_cancel()

    def clear_load_line(self) -> None:
        if (self.allowed_operations().load_line_commands  # RI#10
                and self.host.doc.load_line is not None
                and not self.load_lines.operating_locked()):
            self.load_lines.clear()

    def select_operating_point(self) -> None:
        if self.allowed_operations().load_line_commands:
            self.load_lines.start_pick()

    def set_operating_point_by_parameters(self) -> None:
        if self.allowed_operations().load_line_commands:  # RI#10
            self.load_lines.ask_operating_by_parameters()

    def set_operating_point_for_maximum_swing(self) -> None:
        if self.allowed_operations().load_line_commands:
            self.load_lines.set_operating_for_maximum_swing()

    def set_distortion_level(self) -> None:
        if self.allowed_operations().load_line_commands:
            self.load_lines.ask_distortion_level()

    def remove_operating_point(self) -> None:
        if self.allowed_operations().load_line_commands:  # RI#10
            self.load_lines.remove_operating_point()

    def set_ac_load_line(self) -> None:
        if self.allowed_operations().load_line_commands:
            self.load_lines.ask_ac_load()

    def remove_ac_load_line(self) -> None:
        if self.allowed_operations().load_line_commands:
            self.load_lines.remove_ac_load()

    def remove_grid_tangents(self) -> None:
        if self.allowed_operations().load_line_commands:  # RI#10
            self.load_lines.remove_grid_tangents()


_MODES = {mode.mode_id: mode for mode in (EmptyMode, GraphMode)}


def mode_for(mode_id: ModeId, host: MainWindow) -> EmptyMode:
    """A new mode object for this mode."""
    return _MODES[mode_id](host)
