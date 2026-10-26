"""The modes of the main window: what the program does in each mode.

`EmptyMode` (no file open), `TemplateMode` (a graphic file is being turned into a template) and
`LoadLineMode` (a template or .pcg file is open, or a load line is being drawn) both build on
`ImageMode`, which has what they share. The window asks its current mode what is allowed and what
to do (saving, the right-click menu, the pointer, Esc, the commands); nothing else in the program
has to compare modes. The mode is created by `mode_for(mode_id, host)` when it is entered and
`leave()` is called when it is left. A mode owns the tools that only make sense in that mode:
`TemplateMode.axis_tool` (an `AxisTool`) and `LoadLineMode.load_lines` (a `LoadLineTool`), which exist
only while that mode is the current one. The mode also says which menus the menu bar has and which of
their items are enabled (`menu_state()`).

The host is the main window. The modes use its attributes doc, image, view and scene and the methods
save(), set_mode(mode_id), set_modified(modified) and commit(message=)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

from PySide6.QtCore import QPoint, QPointF
from PySide6.QtWidgets import QMessageBox

from .axis_calibration import AXIS_POINT_NAMES
from .axis_tool import AxisTool
from .dialogs import ask_numbers, ask_save_template_first
from .display import Background
from .electrical_limits import ELECTRICAL_LIMITS, ElectricalLimit
from .filekinds import GRAPH_FILE, TEMPLATE_FILE, FileKind
from . import labels, text
from .gauge_geometry import Gauge
from .geometry import axis_value_decimals, fmt_fixed
from .graph_data import graph_data_text
from .grid_tool import GridState, GridTool
from .labels import DATA_LABEL, LOAD_LINE_LABEL, LabelRef, limit_label
from .limit_geometry import nearest_limit
from .load_line_tool import LoadLineTool
from .mode_id import ModeId
from .style import NEAR_LIMIT_PIXELS

if TYPE_CHECKING:
    from .main_window import MainWindow

# Window title name of a template made from an imported image that has been changed
# Window title name of a load line graph that has not been saved yet


class SaveProblem(NamedTuple):
    """Why a document can't be saved now."""

    reason: str  # ends the sentence "This file can't be saved ..."
    hint: str  # what to do about it


# A load line graph is not saved without a load line
NO_LOAD_LINE_TO_SAVE = SaveProblem(
        reason=text.SAVE_REASON_NO_LOAD_LINE,
        hint=text.SAVE_HINT_NO_LOAD_LINE)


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
    can_draw: bool = False  # Load Line > Draw DC Load Line
    clear_load_line: bool = False
    select_operating_point: bool = False  # Load Line > Select operating point
    set_operating_by_current: bool = False  # Load Line > Set operating point by current
    remove_operating_point: bool = False
    grid_labels: bool = False  # Load Line > Show grid tangent labels is there (the line has grid tangents)
    grid_labels_checked: bool = False  # ... and checked
    remove_grid_tangents: bool = False  # Load Line > Remove grid tangents
    mark_grid: bool = False  # Load Line > Mark grid tangents... is there (a load line exists, nothing is being marked)
    marking_grid: bool = False  # ... replaced by Done / Cancel marking grid tangents while they are marked
    busy: bool = False  # a grid session runs: only View, Help, Done / Cancel and Quit work
    close: bool = False  # File > Close


class EmptyMode:
    """No file is open: nothing can be done. The base class answers "no" to everything."""

    mode_id = ModeId.EMPTY

    def __init__(self, host: MainWindow) -> None:
        self.host = host

    def reset(self) -> None:
        """Drop whatever this mode has in progress or in the scene (a point being picked, a circle
        near a point). Called before the scene is cleared and when the mode is left."""

    def leave(self) -> None:
        self.reset()

    def menu_state(self) -> MenuState:
        return MenuState(menus=("file", "help"))

    # ---- saving
    def can_save_as(self) -> bool:
        return False

    def save_kind(self) -> FileKind | None:
        """The kind of file this mode saves (None if it saves nothing)."""
        return None

    def save_problem(self) -> SaveProblem | None:
        """Why the document can't be saved now, or None if it can. (Saving stays available in the menus; the
        window tells the user instead of saving.)"""
        return None

    def document_modified(self) -> None:
        """The document was just marked as modified."""

    # ---- input
    def on_click(self, pt: QPointF) -> None:
        """A click on the image at scene position `pt` (sent only while a point is being picked)."""

    def on_drag(self, pt: QPointF) -> None:
        """The pointer moved to scene position `pt` with the left button down after such a click."""

    def pointer_left_viewport(self) -> None:
        """The pointer left the view (but not for a context menu)."""

    def axes_forced(self) -> bool:
        """True if the axes are to be drawn even if they are hidden."""
        return False

    def load_line_highlighted(self) -> bool:
        """True if the load line is to be drawn brighter (the pointer is on it)."""
        return False

    def operating_preview(self) -> float | None:
        """Where the operating point would go if the pointer clicked now (None when no point is being chosen)."""
        return None

    def handle_escape(self) -> bool:
        """Esc was pressed. Returns True if it was used."""
        return False

    def can_edit_labels(self) -> bool:
        """True if a label can be moved with the mouse now."""
        return False

    def handle_enter(self, finish: bool = False) -> bool:
        """Enter was pressed (`finish`: with Ctrl / Cmd). Returns True if it was used."""
        return False

    def operating_hidden(self) -> bool:
        """True if the operating point dot is not to be drawn (grid tangents are being marked)."""
        return False

    def grid_labels_forced(self) -> bool:
        """True if the grid tangent labels are to be drawn even if the load line hides them."""
        return False

    def grid_gauge(self) -> Gauge | None:
        """The tangent gauge to draw (None when no grid tangent is being picked)."""
        return None

    def gauge_step(self, kind: str, direction: int, fast: bool) -> bool:
        """An arrow key or panel button that slides or turns the tangent gauge. Returns True if it was used."""
        return False

    def gauge_wheel(self, notches: float) -> bool:
        """Space + scroll: turns the tangent gauge. Returns True if it was used."""
        return False

    def hover(self, scene_pt: QPointF) -> str | None:
        """The pointer moved over the image. Returns the tooltip text, or None for no tooltip."""
        return None

    def graph_menu_entries(self) -> list[MenuEntry | None]:
        """The items of the Graph menu (MenuEntry, None for a separator). The general right-click menu
        is the same list."""
        return []

    def context_menu_entries(self, global_pos: QPoint) -> list[MenuEntry | None]:
        """The right-click menu as a list of MenuEntry, with None for a separator."""
        return []

    # ---- commands
    def start_define_axes(self) -> None:
        pass

    def toggle_axes_visible(self) -> None:
        pass

    def define_limit(self, limit: ElectricalLimit) -> None:
        pass

    def remove_limit(self, limit: ElectricalLimit) -> None:
        pass

    def toggle_limit_visible(self, limit: ElectricalLimit) -> None:
        pass

    def set_all_label_backgrounds(self, background: Background) -> None:
        pass

    def start_load_line(self) -> bool:
        """Called before a DC load line is drawn: moves to Load Line mode if needed.
        Returns False if a load line can't be drawn now (nothing has changed then)."""
        return False

    def draw_resistor_load_line(self) -> None:
        pass

    def draw_constant_current_load_line(self) -> None:
        pass

    def clear_load_line(self) -> None:
        pass

    def select_operating_point(self) -> None:
        pass

    def set_operating_point_by_current(self) -> None:
        pass

    def remove_operating_point(self) -> None:
        pass

    def toggle_grid_labels(self) -> None:
        pass

    def remove_grid_tangents(self) -> None:
        pass

    def mark_grid_tangents(self) -> None:
        pass

    def finish_marking_grid(self) -> None:
        pass

    def cancel_marking_grid(self) -> None:
        pass


class ImageMode(EmptyMode):
    """What the two modes with an image have in common."""

    def can_save_as(self) -> bool:
        return self.host.image is not None

    def can_edit_labels(self) -> bool:
        return self.host.image is not None and not self._menu_blocked()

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
        dec_v = axis_value_decimals(a=a.x0, b=a.x1)
        dec_i = axis_value_decimals(a=a.y0, b=a.y1)
        return text.POINT_READING.format(
                volts=text.volts(fmt_fixed(v=volts, decimals=dec_v)),
                ma=text.milliamps(fmt_fixed(v=ma, decimals=dec_i)))

    def hover(self, scene_pt: QPointF) -> str | None:
        return self._voltage_current_tooltip_text(scene_pt)

    def _axes_entries(self) -> list[MenuEntry]:
        """The Graph menu item for the axes: a checkable Show (Template mode adds Define)."""
        d = self.host.doc
        if d.axes is None:
            return []

        return [MenuEntry(text.AXES_SHOW, self.toggle_axes_visible, checked=d.axes.visible)]

    def graph_menu_entries(self) -> list[MenuEntry | None]:
        """The Graph menu: the axes item, then for each electrical limit Define or Remove and a checkable
        Show (grayed out until the limit is defined), in groups separated by lines."""
        d = self.host.doc
        groups = [group for group in (self._axes_entries(),) if group]
        for limit in ELECTRICAL_LIMITS:
            if limit.value(d) is None:
                first = MenuEntry(
                        limit.define_text,
                        lambda limit=limit: self.define_limit(limit),
                        enabled=d.axes is not None)
            else:
                first = MenuEntry(limit.remove_text, lambda limit=limit: self.remove_limit(limit))

            show = MenuEntry(
                    limit.show_text,
                    lambda limit=limit: self.toggle_limit_visible(limit),
                    enabled=limit.value(d) is not None,
                    checked=limit.visible(d))
            groups.append([first, show])
        if d.axes is not None:
            groups.append([*self._graph_data_entries(), self._label_backgrounds_entry()])
        entries: list[MenuEntry | None] = []
        for group in groups:
            if entries:
                entries.append(None)
            entries += group
        return entries

    def _background_entry(self, background: Background) -> MenuEntry:
        return MenuEntry(
                text.background_name(value=background.value, capital=True),
                lambda: self.set_all_label_backgrounds(background))

    def _label_backgrounds_entry(self) -> MenuEntry:
        """The Graph menu item with the submenu that gives every label the same background."""
        return MenuEntry(
                text.LABELS_ALL_BACKGROUNDS,
                None,
                items=tuple(self._background_entry(background) for background in Background))

    def _graph_data_entries(self) -> list[MenuEntry]:
        """The Graph menu item that shows or hides the graph data label (only where there is one)."""
        return []

    def _menu_blocked(self) -> bool:
        """True while something is being picked: there is no right-click menu then."""
        return False

    def _element_menu_entries(self, global_pos: QPoint) -> list[MenuEntry | None] | None:
        """The right-click menu of the element of the mode (an axis point, the load line) at this screen
        position, or None if there is none there."""
        return None

    def _limit_at(self, global_pos: QPoint) -> ElectricalLimit | None:
        """The shown limit curve / line the screen position is on, if any."""
        view = self.host.view
        return nearest_limit(
                doc=self.host.doc,
                to_viewport=view.viewport_point,
                here=view.viewport_point_of_global(global_pos),
                tolerance=NEAR_LIMIT_PIXELS)

    def context_menu_entries(self, global_pos: QPoint) -> list[MenuEntry | None]:
        """The right-click menu, by what is under the pointer. First match wins: a label, an element of the mode
        (an axis point, the load line), a limit curve / line, else the general menu (exactly the Graph menu)."""
        host = self.host
        if host.image is None or self._menu_blocked():
            return []

        ref = host.overlay.label_at(host.view.scene_point_of_global(global_pos))
        if ref is not None:
            return self.label_menu_entries(ref)

        entries = self._element_menu_entries(global_pos)
        if entries is not None:
            return entries

        limit = self._limit_at(global_pos)
        if limit is not None:
            return self.limit_menu_entries(limit)

        return self.graph_menu_entries()

    def label_menu_entries(self, ref: LabelRef) -> list[MenuEntry | None]:
        """The menu of a label: hide it (not the axis titles, which follow the axes) and choose its background."""
        entries: list[MenuEntry | None] = []
        if labels.can_hide(ref):
            entries.append(MenuEntry(text.LABEL_HIDE, lambda: self.set_label_shown(ref=ref, shown=False)))
        current = labels.background(doc=self.host.doc, ref=ref)
        entries.append(
                MenuEntry(
                        text.LABEL_BACKGROUND,
                        None,
                        items=self._label_background_entries(ref=ref, current=current)))
        return entries

    def _label_background_entries(self, ref: LabelRef, current: Background) -> tuple[MenuEntry, ...]:
        """The background choices for one label, the current one checked."""
        return tuple(self._label_background_entry(ref=ref, background=b, current=current) for b in Background)

    def _label_background_entry(self, ref: LabelRef, background: Background, current: Background) -> MenuEntry:
        return MenuEntry(
                text.background_name(value=background.value, capital=True),
                lambda: self.set_label_background(ref=ref, background=background),
                checked=background is current)

    def limit_menu_entries(self, limit: ElectricalLimit) -> list[MenuEntry | None]:
        """The menu of a limit curve / line: hide it, show or hide its label, remove it."""
        ref = limit_label(limit.key)
        return [MenuEntry(limit.hide_text, lambda: self.toggle_limit_visible(limit)),
                MenuEntry(
                        text.LIMIT_SHOW_LABEL.format(name=limit.name),
                        lambda: self.toggle_label_shown(ref),
                        checked=labels.is_shown(doc=self.host.doc, ref=ref)),
                MenuEntry(limit.remove_text, lambda: self.remove_limit(limit))]

    def toggle_axes_visible(self) -> None:
        """Show or hide the axes (and their ticks and labels)."""
        host = self.host
        if host.doc.axes is None:
            return

        host.doc.axes.visible = not host.doc.axes.visible
        host.commit(message=text.AXES_MSG_SHOWN if host.doc.axes.visible else text.AXES_MSG_HIDDEN)

    def define_limit(self, limit: ElectricalLimit) -> None:
        """Ask for the value of a max power / voltage / current and draw it (replacing any earlier one).
        The popup refuses a value that would be completely off the graph."""
        host = self.host
        axes = host.doc.axes
        if host.image is None or axes is None:
            return

        vals = ask_numbers(
                parent=host,
                title=limit.define_text,
                fields=[(limit.field_label, "")],
                positive=True,
                check=lambda values: limit.problem(axes=axes, value=values[0]))
        if vals is None:
            return

        limit.define(host.doc, vals[0])
        host.commit(
                message=text.LIMIT_MSG_SET.format(
                        description=limit.description,
                        value=text.quantity(vals[0], limit.unit)))

    def remove_limit(self, limit: ElectricalLimit) -> None:
        host = self.host
        if limit.value(host.doc) is None:
            return

        limit.remove(host.doc)
        host.commit(message=text.LIMIT_MSG_REMOVED.format(description=limit.description))

    def toggle_limit_visible(self, limit: ElectricalLimit) -> None:
        """Show or hide a limit."""
        host = self.host
        if limit.value(host.doc) is None:
            return

        limit.toggle_visible(host.doc)
        done = text.LIMIT_MSG_SHOWN if limit.visible(host.doc) else text.LIMIT_MSG_HIDDEN
        host.commit(message=done.format(description=limit.description))

    def set_label_shown(self, ref: LabelRef, shown: bool) -> None:
        """Show or hide one label (not an axis title)."""
        host = self.host
        if not labels.can_hide(ref) or labels.is_shown(doc=host.doc, ref=ref) == shown:
            return

        labels.set_shown(doc=host.doc, ref=ref, shown=shown)
        done = text.LABEL_MSG_SHOWN if shown else text.LABEL_MSG_HIDDEN
        host.commit(message=done.format(label=labels.name(ref)))

    def toggle_label_shown(self, ref: LabelRef) -> None:
        self.set_label_shown(ref=ref, shown=not labels.is_shown(doc=self.host.doc, ref=ref))

    def set_label_background(self, ref: LabelRef, background: Background) -> None:
        """Choose the background of one label."""
        host = self.host
        if labels.background(doc=host.doc, ref=ref) is background:
            return

        labels.set_background(doc=host.doc, ref=ref, new=background)
        name = text.background_name(value=background.value, capital=False)
        host.commit(message=text.LABEL_MSG_BACKGROUND.format(label=labels.name(ref), background=name))

    def set_all_label_backgrounds(self, background: Background) -> None:
        """Give every label the same background."""
        host = self.host
        if host.doc.axes is None:
            return

        name = text.background_name(value=background.value, capital=False)
        if host.doc.set_label_backgrounds(background):
            host.commit(message=text.LABELS_MSG_BACKGROUNDS_SET.format(background=name))
        else:
            host.show_message(text.LABELS_MSG_BACKGROUNDS_ALREADY.format(background=name))

    def start_load_line(self) -> bool:
        return self.host.image is not None and self.host.doc.axes is not None

    def _load_line_tool(self) -> LoadLineTool:
        """The drawing tool of Load Line mode (which start_load_line() has moved to)."""
        mode = self.host.mode
        assert isinstance(mode, LoadLineMode)
        return mode.load_lines

    def draw_resistor_load_line(self) -> None:
        if self.start_load_line():  # may move to Load Line mode: its tool does the drawing
            self._load_line_tool().draw_resistor()

    def draw_constant_current_load_line(self) -> None:
        if self.start_load_line():
            self._load_line_tool().draw_constant_current()


class TemplateMode(ImageMode):
    """A graphic file was opened: define and edit the axes, and mark the electrical limits."""

    mode_id = ModeId.TEMPLATE

    def __init__(self, host: MainWindow) -> None:
        super().__init__(host)
        self.axis_tool = AxisTool(view=host.view, scene=host.scene, host=host)

    def reset(self) -> None:
        self.axis_tool.cancel(message=None)  # a point being picked, the circle near a point

    def menu_state(self) -> MenuState:
        d = self.host.doc
        # The Load Line menu (drawing a load line needs axes) appears once the axes are defined
        if d.axes is None:
            return MenuState(
                    menus=("file",
                           "graph",
                           "view",
                           "help"),
                    close=True)

        return MenuState(
                menus=("file",
                       "graph",
                       "load_line",
                       "view",
                       "help"),
                can_draw=True,
                close=True)

    def can_save_as(self) -> bool:
        return super().can_save_as() and self.host.doc.axes is not None  # a template needs its axes

    def save_kind(self) -> FileKind:
        return TEMPLATE_FILE

    def document_modified(self) -> None:
        doc = self.host.doc
        if TEMPLATE_FILE.key not in doc.file_paths:
            # Changes to a freshly imported image: from now on this is an unsaved template
            doc.title_name = text.TITLE_UNTITLED_TEMPLATE

    def on_click(self, pt: QPointF) -> None:
        self.axis_tool.on_click(pt)

    def pointer_left_viewport(self) -> None:
        self.axis_tool.set_near(None)

    def axes_forced(self) -> bool:
        return self.axis_tool.near_point is not None

    def handle_escape(self) -> bool:
        return self.axis_tool.handle_escape()

    def hover(self, scene_pt: QPointF) -> str | None:
        tool = self.axis_tool
        tool.update_near(scene_pt)
        if tool.picking:
            tool.on_pick_hover(scene_pt)
            return None

        return super().hover(scene_pt)

    def _axes_entries(self) -> list[MenuEntry]:
        if self.host.doc.axes is None:
            return [MenuEntry(text.AXES_DEFINE, self.start_define_axes)]

        return super()._axes_entries()

    def _menu_blocked(self) -> bool:
        return self.axis_tool.picking

    def _element_menu_entries(self, global_pos: QPoint) -> list[MenuEntry | None] | None:
        """On an axis point: only the commands for that point."""
        tool = self.axis_tool
        near = tool.axis_point_near(global_pos) if self.host.doc.axes is not None else None
        if near is None:
            return None

        name = AXIS_POINT_NAMES[near]
        return [MenuEntry(text.AXIS_EDIT.format(name=name), lambda: tool.edit_axis_point(near)),
                MenuEntry(text.AXIS_SELECT_NEW.format(name=name), lambda: tool.select_new_axis_point(near))]

    def start_define_axes(self) -> None:
        self.axis_tool.start_define()

    def start_load_line(self) -> bool:
        """Template mode -> Load Line mode. Offers to save a modified template first; from then on
        the document is an untitled load line graph until it is saved. Returns False if a load line
        can't be drawn or the user cancelled (or cancelled the save), in which case nothing changes."""
        if not super().start_load_line():
            return False

        host = self.host
        doc = host.doc
        unsaved = doc.modified
        if unsaved:
            answer = ask_save_template_first(parent=host, name=doc.title_name)
            if answer == QMessageBox.StandardButton.Cancel:
                return False

            if answer == QMessageBox.StandardButton.Save:
                host.save()
                if doc.modified:
                    return False  # the save was cancelled or failed

                unsaved = False
            else:
                doc.base_template = None  # the saved template (if any) no longer matches
        doc.title_name = text.TITLE_UNTITLED
        host.set_mode(ModeId.LOAD_LINE)
        # Template changes that weren't saved are carried into the new load line graph
        host.set_modified(unsaved)
        return True


class LoadLineMode(ImageMode):
    """A template or .pcg file is open: draw, save and clear a DC load line. The axes are fixed."""

    mode_id = ModeId.LOAD_LINE

    def __init__(self, host: MainWindow) -> None:
        super().__init__(host)
        assert host.doc.axes is not None  # a template or .pcg file always has axes (see validate_document)
        self.load_lines = LoadLineTool(host)
        self.grid_tool = GridTool(host, self.load_lines)

    def reset(self) -> None:
        self.load_lines.reset()  # a operating point being chosen
        self.grid_tool.reset()  # grid tangents being marked

    def can_save_as(self) -> bool:
        return super().can_save_as() and not self.grid_tool.active

    def menu_state(self) -> MenuState:
        d = self.host.doc
        line = d.load_line
        if self.grid_tool.active:  # only View, Help and Quit, and Done / Cancel while marking
            return MenuState(
                    menus=("file",
                           "graph",
                           "load_line",
                           "view",
                           "help"),
                    marking_grid=self.grid_tool.state is GridState.MARKING,
                    busy=True)

        shown = line is not None and d.axes is not None and line.is_visible(d.axes)
        return MenuState(
                menus=("file",
                       "graph",
                       "load_line",
                       "view",
                       "help"),
                can_draw=True,
                clear_load_line=line is not None,
                select_operating_point=shown,
                set_operating_by_current=shown and line is not None and not line.is_constant_current(),
                remove_operating_point=line is not None and line.operating_point_plate_V is not None,
                grid_labels=line is not None and bool(line.grid_tangents),
                grid_labels_checked=line is not None and line.grid_labels_shown,
                remove_grid_tangents=line is not None and bool(line.grid_tangents),
                mark_grid=line is not None,
                close=True)

    def save_kind(self) -> FileKind:
        return GRAPH_FILE

    def save_problem(self) -> SaveProblem | None:
        if self.host.doc.load_line is None:
            return NO_LOAD_LINE_TO_SAVE

        return None

    def on_drag(self, pt: QPointF) -> None:
        if self.grid_tool.active:
            self.grid_tool.on_drag(self.host.view.viewport_point(pt.x(), pt.y()))

    def on_click(self, pt: QPointF) -> None:
        here = self.host.view.viewport_point(pt.x(), pt.y())
        if self.grid_tool.active:
            self.grid_tool.on_click(here)
        elif self.load_lines.picking:
            self.load_lines.on_pick_click(here)

    def _menu_blocked(self) -> bool:
        # (no menu while the operating point is being chosen or grid tangents are marked)
        return self.load_lines.picking or self.grid_tool.active

    def _graph_data_entries(self) -> list[MenuEntry]:
        d = self.host.doc
        return [
                MenuEntry(
                        text.GRAPH_DATA_SHOW,
                        lambda: self.toggle_label_shown(DATA_LABEL),
                        enabled=graph_data_text(d) is not None,
                        checked=d.data_label.shown)]

    def _element_menu_entries(self, global_pos: QPoint) -> list[MenuEntry | None] | None:
        """On the load line: set the operating point there, remove it (on the operating point), show or hide the line's
        label, delete the line."""
        tool = self.load_lines
        here = self.host.view.viewport_point_of_global(global_pos)
        grid = self.grid_tool
        tick = grid.nearest_point(here)
        if tick is not None:  # on a grid tangent: its commands (and the operating point's, if it is there too)
            entries: list[MenuEntry | None] = []
            if tool.near_operating_point(here):
                entries += [MenuEntry(text.MENU_OPERATING_REMOVE, self.remove_operating_point), None]
            entries += [
                    MenuEntry(text.MENU_GRID_MOVE, lambda: grid.start_move(tick)),
                    MenuEntry(text.MENU_GRID_REMOVE, lambda: grid.remove_point(tick))]
            return entries

        if not tool.near(here):
            return None

        entries = [MenuEntry(text.MENU_OPERATING_SET, lambda: tool.set_operating_here(here))]
        if tool.near_operating_point(here):
            entries.append(MenuEntry(text.MENU_OPERATING_REMOVE, self.remove_operating_point))
        line = self.host.doc.load_line
        if line is None or not line.grid_tangents:  # (one point at a time only once there are points to add to)
            entries.append(MenuEntry(text.MENU_GRID_MARK, self.mark_grid_tangents))
        else:
            entries.append(MenuEntry(text.MENU_GRID_ADD, lambda: grid.start_add(here)))
            entries.append(
                    MenuEntry(
                            text.MENU_GRID_LABELS,
                            self.toggle_grid_labels,
                            checked=line.grid_labels_shown))

        entries.append(
                MenuEntry(
                        text.MENU_LOAD_LINE_LABEL,
                        lambda: self.toggle_label_shown(LOAD_LINE_LABEL),
                        checked=labels.is_shown(doc=self.host.doc, ref=LOAD_LINE_LABEL)))
        entries.append(MenuEntry(text.MENU_DELETE_LOAD_LINE, self.clear_load_line))
        return entries

    def hover(self, scene_pt: QPointF) -> str | None:
        tool = self.load_lines
        here = self.host.view.viewport_point(scene_pt.x(), scene_pt.y())
        if self.grid_tool.active:
            return None  # (the pointer does nothing then: a press pins the gauge, see on_click / on_drag)

        if tool.picking:
            tool.on_pick_hover(here)
            return None

        tool.update_near(here)
        return tool.operating_tooltip(here) or super().hover(scene_pt)

    def pointer_left_viewport(self) -> None:
        self.load_lines.update_near(None)
        self.load_lines.pointer_left()

    def load_line_highlighted(self) -> bool:
        return self.load_lines.highlighted

    def operating_preview(self) -> float | None:
        return self.load_lines.preview

    def handle_escape(self) -> bool:
        return self.grid_tool.handle_escape() or self.load_lines.cancel_pick(message=text.OPERATING_MSG_NOT_CHANGED)

    def handle_enter(self, finish: bool = False) -> bool:
        return self.grid_tool.handle_enter(finish=finish)

    def operating_hidden(self) -> bool:
        return self.grid_tool.busy

    def grid_labels_forced(self) -> bool:
        return self.grid_tool.busy

    def grid_gauge(self) -> Gauge | None:
        return self.grid_tool.gauge()

    def gauge_step(self, kind: str, direction: int, fast: bool) -> bool:
        return self.grid_tool.step(kind, direction, fast)

    def gauge_wheel(self, notches: float) -> bool:
        return self.grid_tool.wheel(notches)

    def mark_grid_tangents(self) -> None:
        self.grid_tool.start_marking()

    def finish_marking_grid(self) -> None:
        self.grid_tool.finish()

    def cancel_marking_grid(self) -> None:
        self.grid_tool.cancel()

    def clear_load_line(self) -> None:
        if self.host.doc.load_line is not None:
            self.load_lines.clear()

    def select_operating_point(self) -> None:
        self.load_lines.start_pick()

    def set_operating_point_by_current(self) -> None:
        self.load_lines.ask_operating_by_current()

    def remove_operating_point(self) -> None:
        self.load_lines.remove_operating_point()

    def toggle_grid_labels(self) -> None:
        self.load_lines.toggle_grid_labels()

    def remove_grid_tangents(self) -> None:
        self.load_lines.remove_grid_tangents()


_MODES = {mode.mode_id: mode for mode in (EmptyMode, TemplateMode, LoadLineMode)}


def mode_for(mode_id: ModeId, host: MainWindow) -> EmptyMode:
    """A new mode object for this mode."""
    return _MODES[mode_id](host)
