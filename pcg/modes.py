"""The modes of the main window: what the program does in each state.

`EmptyMode` (no file open), `TemplateMode` (a graphic file is being turned into a template) and
`LoadLineMode` (a template or .pcg file is open, or a load line is being drawn) both build on
`ImageMode`, which has what they share. The window asks its current mode what is allowed and what
to do (saving, the right-click menu, the pointer, Esc, the commands); nothing else in the program
has to compare states. The mode is created by `mode_for(state, host)` when the state is entered and
`leave()` is called when it is left. A mode owns the tools that only make sense in its state:
`TemplateMode.axis_tool` (an `AxisTool`) and `LoadLineMode.load_lines` (a `LoadLineTool`), which exist
only while that mode is the current one. The mode also says which menus the menu bar has and which of
their items are enabled (`menu_state()`).

The host is the main window. The modes use its attributes doc, image, view and scene and the methods
save(), set_state(state), set_modified(modified) and commit(message=)."""
from dataclasses import dataclass

from PySide6.QtWidgets import QMessageBox

from .axis_calibration import AXIS_POINT_NAMES
from .axis_tool import AxisTool
from .dialogs import ask_numbers
from .filekinds import GRAPH_FILE, TEMPLATE_FILE
from .geometry import axis_value_decimals, fmt_fixed
from .load_line_tool import LoadLineTool
from .state import State

# Window title name of a template made from an imported image that has been changed
UNTITLED_TEMPLATE = "(Untitled template)"
# Window title name of a load line graph that has not been saved yet
UNTITLED_GRAPH = "(Untitled load line graph)"


@dataclass(frozen=True)
class MenuState:
    """The menu bar for a mode: `menus` are the top-level menus present, in order ("file", "template",
    "load_line", "view", "help"); the other fields say which items are enabled."""

    menus: tuple
    define_axes: bool = False
    max_power: bool = False
    clear_power: bool = False
    can_draw: bool = False  # Load Line > Draw DC Load Line
    clear_load_line: bool = False
    close: bool = False  # File > Close


class EmptyMode:
    """No file is open: nothing can be done. The base class answers "no" to everything."""

    state = State.EMPTY

    def __init__(self, host):
        self.host = host

    def reset(self):
        """Drop whatever this mode has in progress or in the scene (a point being picked, a circle
        near a point). Called before the scene is cleared and when the mode is left."""

    def leave(self):
        self.reset()

    def menu_state(self):
        return MenuState(menus=("file", "help"))

    # ---- saving
    def can_save_as(self):
        return False

    def save_kind(self):
        """The kind of file this mode saves (None if it saves nothing)."""
        return None

    def document_modified(self):
        """The document was just marked as modified."""

    # ---- input
    def on_click(self, pt):
        """A click on the image (the view only sends it while a point is being picked)."""

    def pointer_left_viewport(self):
        """The pointer left the view (but not for a context menu)."""

    def axes_forced(self):
        """True if the axes are to be drawn even if they are hidden."""
        return False

    def handle_escape(self):
        """Esc was pressed. Returns True if it was used."""
        return False

    def hover(self, scene_pt):
        """The pointer moved over the image. Returns the tooltip text, or None for no tooltip."""
        return None

    def context_menu_entries(self, global_pos):
        """The right-click menu as a list of (text, slot), with None for a separator."""
        return []

    # ---- commands
    def start_define_axes(self):
        pass

    def graph_max_power_curve(self):
        pass

    def clear_power_curves(self):
        pass

    def toggle_axes_visible(self):
        pass

    def toggle_power_visible(self):
        pass

    def start_load_line(self):
        """Called before a DC load line is drawn: moves to the load line state if needed.
        Returns False if a load line can't be drawn now (nothing has changed then)."""
        return False

    def draw_resistor_load_line(self):
        pass

    def draw_constant_current_load_line(self):
        pass

    def clear_load_line(self):
        pass


class ImageMode(EmptyMode):
    """What the two modes with an image have in common."""

    def can_save_as(self):
        return self.host.image is not None

    def _voltage_current_tooltip_text(self, scene_pt):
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
        return f"{fmt_fixed(v=volts, decimals=dec_v)} V,  {fmt_fixed(v=ma, decimals=dec_i)} mA"

    def hover(self, scene_pt):
        return self._voltage_current_tooltip_text(scene_pt)

    def _visibility_entries(self):
        """Show / hide the axes and the max power curve (in the right-click menu)."""
        d = self.host.doc
        entries = []
        if d.axes is not None:
            entries.append(("Hide axes" if d.axes_visible else "Show axes", self.toggle_axes_visible))
        if d.power_watts is not None:
            entries.append((
                "Hide max power curve" if d.power_visible else "Show max power curve",
                self.toggle_power_visible))
        return entries

    def context_menu_entries(self, global_pos):
        return self._visibility_entries() if self.host.image is not None else []

    def toggle_axes_visible(self):
        """Right-click menu: show or hide the axes (and their ticks and labels)."""
        host = self.host
        if host.doc.axes is None:
            return
        host.doc.axes_visible = not host.doc.axes_visible
        host.commit(message="Axes shown." if host.doc.axes_visible else "Axes hidden.")

    def toggle_power_visible(self):
        """Right-click menu: show or hide the max power curve."""
        host = self.host
        if host.doc.power_watts is None:
            return
        host.doc.power_visible = not host.doc.power_visible
        host.commit(
            message="Max power curve shown." if host.doc.power_visible else "Max power curve hidden.")

    def start_load_line(self):
        return self.host.image is not None and self.host.doc.axes is not None

    def draw_resistor_load_line(self):
        if self.start_load_line():  # may move to the load line state: its tool does the drawing
            self.host.mode.load_lines.draw_resistor()

    def draw_constant_current_load_line(self):
        if self.start_load_line():
            self.host.mode.load_lines.draw_constant_current()


class TemplateMode(ImageMode):
    """A graphic file was opened: define the axes, edit them, graph the max power curve."""

    state = State.TEMPLATE_EDIT

    def __init__(self, host):
        super().__init__(host)
        self.axis_tool = AxisTool(view=host.view, scene=host.scene, host=host)

    def reset(self):
        self.axis_tool.cancel(message=None)  # a point being picked, the circle near a point

    def menu_state(self):
        d = self.host.doc
        return MenuState(
            menus=("file", "template", "load_line", "view", "help"),
            define_axes=d.axes is None, max_power=d.axes is not None, clear_power=d.power_watts is not None,
            can_draw=d.axes is not None, close=True)

    def can_save_as(self):
        return super().can_save_as() and self.host.doc.axes is not None  # a template needs its axes

    def save_kind(self):
        return TEMPLATE_FILE

    def document_modified(self):
        doc = self.host.doc
        if TEMPLATE_FILE.key not in doc.file_paths:
            # Changes to a freshly imported image: from now on this is an unsaved template
            doc.title_name = UNTITLED_TEMPLATE

    def on_click(self, pt):
        self.axis_tool.on_click(pt)

    def pointer_left_viewport(self):
        self.axis_tool.set_near(None)

    def axes_forced(self):
        return self.axis_tool.near_point is not None

    def handle_escape(self):
        return self.axis_tool.handle_escape()

    def hover(self, scene_pt):
        tool = self.axis_tool
        tool.update_near(scene_pt)
        if tool.picking:
            tool.on_pick_hover(scene_pt)
            return None
        return super().hover(scene_pt)

    def context_menu_entries(self, global_pos):
        tool = self.axis_tool
        if self.host.image is None or tool.picking:
            return []
        d = self.host.doc
        entries = self._visibility_entries()
        if entries:
            entries.append(None)
        if d.axes is None:
            entries.append(("Define Axes", self.start_define_axes))
            return entries
        near = tool.axis_point_near(global_pos)
        if near is not None:
            name = AXIS_POINT_NAMES[near]
            entries.append((f"Edit {name}", lambda: tool.edit_axis_point(near)))
            entries.append((f"Select new {name}", lambda: tool.select_new_axis_point(near)))
        entries.append(None)
        if d.power_watts is None:
            entries.append(("Graph max power curve", self.graph_max_power_curve))
        else:
            entries.append(("Remove max power curve", self.clear_power_curves))
        return entries

    def start_define_axes(self):
        self.axis_tool.start_define()

    def graph_max_power_curve(self):
        host = self.host
        if host.image is None or host.doc.axes is None:
            return
        vals = ask_numbers(
            parent=host,
            title="Graph max power curve",
            fields=[("Max plate dissipation (watts):", "")],
            positive=True)
        if vals is None:
            return
        watts = vals[0]
        host.doc.power_watts = watts  # only one max power curve at a time; replaces any existing one
        host.doc.power_visible = True
        host.commit(message=f"Max power curve set to {watts:g} W.")

    def clear_power_curves(self):
        host = self.host
        if host.doc.power_watts is None:
            return
        host.doc.power_watts = None
        host.doc.power_visible = True
        host.commit()

    def start_load_line(self):
        """TemplateEdit -> LoadLineEdit. Offers to save a modified template first; from then on
        the document is an untitled load line graph until it is saved. Returns False if a load line
        can't be drawn or the user cancelled (or cancelled the save), in which case nothing changes."""
        if not super().start_load_line():
            return False
        host = self.host
        doc = host.doc
        unsaved = doc.modified
        if unsaved:
            answer = QMessageBox.question(
                host,
                "Save template?",
                f"{doc.title_name} has been modified.\n"
                "Do you want to save it as a template before drawing a load line?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Save)
            if answer == QMessageBox.StandardButton.Cancel:
                return False
            if answer == QMessageBox.StandardButton.Save:
                host.save()
                if doc.modified:
                    return False  # the save was cancelled or failed
                unsaved = False
            else:
                doc.base_template = None  # the saved template (if any) no longer matches
        doc.title_name = UNTITLED_GRAPH
        host.set_state(State.LOAD_LINE_EDIT)
        # Template changes that weren't saved are carried into the new load line graph
        host.set_modified(unsaved)
        return True


class LoadLineMode(ImageMode):
    """A template or .pcg file is open: draw, save and clear a DC load line. The axes are fixed."""

    state = State.LOAD_LINE_EDIT

    def __init__(self, host):
        super().__init__(host)
        self.load_lines = LoadLineTool(host)

    def menu_state(self):
        d = self.host.doc
        return MenuState(
            menus=("file", "load_line", "view", "help"),
            can_draw=d.axes is not None, clear_load_line=d.load_line is not None, close=True)

    def save_kind(self):
        return GRAPH_FILE

    def clear_load_line(self):
        if self.host.doc.load_line is not None:
            self.load_lines.clear()


_MODES = {mode.state: mode for mode in (EmptyMode, TemplateMode, LoadLineMode)}


def mode_for(state, host):
    """A new mode object for this state."""
    return _MODES[state](host)
