#
#  test_visibility.py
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

"""Tests of the visibility panel's model (pcg/presentation/visibility_items.py), the load line's visibility flags in
the file, and the command in the graph mode."""
import json
import types
from dataclasses import replace

from qt_stubs import FakeImage  # noqa: F401  (installs the fake PySide6)

from helpers import Checks, limits

from pcg.ui.graph_labels import GraphLabels
from pcg.core.aliases import ImagePoint, ViewportPoint
from pcg.core.graph_type import GraphType
from pcg import strings as STR
from pcg.core.axis_calibration import AxisCalibration as AC
from pcg.core.display import LabeledElementVisibility
from pcg.core.document import Document
from pcg.core.electrical_limits import POWER
from pcg.core.file_validation import validate_document
from pcg.core.filekinds import GRAPH_FILE
from pcg.core.grid_tangent import GridTangent
from pcg.core.load_line_model import LoadLine
from pcg.core.mode_id import ModeId
from pcg.ui.tools.modes import mode_for
from pcg.core.activity import Activity
from pcg.presentation.visibility_items import (
    KEY_AXIS_LABELS, KEY_AXIS_LINES, KEY_AXIS_NUMBERS, KEY_GRID_INTERPOLATED, KEY_GRID_LABELS, KEY_GRID_TANGENTS,
    KEY_LOAD_LABEL, KEY_LOAD_LINE, KEY_LOAD_OPERATING, Check, Group, Key, Part, Section, VisibilityModel, leaves, rows)

check = Checks()
cal = AC(origin_x_px=50, origin_y_px=400, angle_deg=0, x_len_px=300, y_len_px=350, x0_V=0, y0_mA=0, x1_V=300, y1_mA=50)


def tangents_line():
    line = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
    line.tangents.points = [GridTangent(grid_V=-1.0, plate_V=100.0, slope_mA_per_V=0.5),
                          GridTangent(grid_V=-3.0, plate_V=200.0, slope_mA_per_V=0.1)]
    line.operating_point_plate_V = 150.0
    return line


# ---- the session in the graph mode (a fake panel stands in for the Qt one)
class FakePanel:
    def __init__(self, model, on_change, on_ok, on_cancel):
        self._model, self.on_change, self.on_ok, self.on_cancel = model, on_change, on_ok, on_cancel
        self.dismissed = False

    def dismiss(self):
        self.dismissed = True

    def click(self, key, shown):
        self._model.set_leaf(key, shown)
        self.on_change()  # (a click on the box: the graph shows it at once)


def make(doc_):
    h = types.SimpleNamespace(
        doc=doc_, committed=[], scene=None, redraws=0, menu_updates=0, focused=0,
        panels=[],  # the fake panels made
        seen=[],  # what the graph showed (numbers, voltage line) at each redraw while the panel was open
        view=types.SimpleNamespace(
            set_picking=lambda on, small_cursor=False: None, viewport_point=lambda point: ViewportPoint(*point),
            focus_view=lambda: None, zoom_scale=lambda: 1.0, viewport_point_of_global=lambda pos: ViewportPoint(*pos), scene_point_of_global=lambda pos: ImagePoint(*pos)))
    h.view.focus_view = lambda: setattr(h, "focused", h.focused + 1)
    h.image = FakeImage(450, 450)
    h.graph_labels = GraphLabels(scene=None, host=h)
    h.graph_labels.label_at = lambda pt: None

    def redraw():
        h.redraws += 1
        h.seen.append((h.doc.axes.numbers_visible, h.doc.electrical_limits["voltage"].visibility.element_shown()))

    h.redraw_overlays = redraw
    h.update_menus = lambda: setattr(h, "menu_updates", h.menu_updates + 1)
    h.commit = lambda message=None: h.committed.append(message)
    h.mode = mode_for(ModeId.GRAPH, h)

    def make_popup(model, on_change, on_ok, on_cancel, near):
        h.panels.append(FakePanel(model, on_change, on_ok, on_cancel))
        h.panels[-1].near = near
        return h.panels[-1]

    h.mode._visibility._make_popup = make_popup
    return h


def opened():
    h = make(Document(axes=replace(cal), electrical_limits=limits(voltage=200.0)))
    h.mode._edit_visibility()
    return h, h.panels[-1]


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Visibility: model, file, redraw
####################################################################################################
def test_tree_to_begin_with():
    power_line, _power_label = Key(Part.LIMIT_LINE, "power"), Key(Part.LIMIT_LABEL, "power")

    # ---- the tree: everything is visible to begin with; what is not there is grayed out and does not count
    doc = Document(axes=replace(cal))
    model = VisibilityModel(doc)
    check(model.tree.text == STR.VIS_ALL and [g.text for g in model.tree.children] == [
        STR.AXES_MENU, STR.VIS_LIMITS, STR.LINE_DC, STR.LINE_AC], "the top group holds the four groups")
    check(all(model.displayed(leaf.key) for leaf in leaves(model.tree)), "all visible by default")
    check(model.check(model.tree) is Check.ON, "so All is checked")
    check(model.enabled(KEY_AXIS_LINES) and not model.enabled(power_line) and not model.enabled(KEY_LOAD_LINE)
          and not model.enabled(KEY_GRID_TANGENTS), "the axes can be changed; limits, load line, tangents are not there")
    model.set_leaf(power_line, False)
    check(model.states[power_line] is True, "an item that is not there can't be changed")


def test_limit_label_needs_its_line():
    power_line, power_label = Key(Part.LIMIT_LINE, "power"), Key(Part.LIMIT_LABEL, "power")

    # ---- a limit: its label needs its line
    doc = Document(axes=replace(cal), electrical_limits=limits(power=5.0))
    model = VisibilityModel(doc)
    check(model.enabled(power_line) and model.enabled(power_label), "a defined limit can be changed")
    model.set_leaf(power_line, False)
    check(not model.displayed(power_label) and not model.enabled(power_label), "no line, no label: grayed out, unchecked")
    check(model.states[power_label] is True, "but the label's own setting is kept")
    model.apply(doc)
    check(doc.electrical_limits["power"].visibility is LabeledElementVisibility.HIDDEN, "hidden")
    model.set_leaf(power_line, True)
    model.set_leaf(power_label, False)
    check(model.check(model.tree.children[1]) is Check.PARTIAL, "the group of limits is partly checked")
    model.apply(doc)
    check(doc.electrical_limits["power"].visibility is LabeledElementVisibility.LABEL_HIDDEN, "the line alone")
    check(VisibilityModel(doc).states[power_label] is False and VisibilityModel(doc).states[power_line] is True,
          "read back from the document")
    model.set_leaf(power_label, True)
    model.apply(doc)
    check(doc.electrical_limits["power"].visibility is LabeledElementVisibility.SHOWN, "both")
    check(VisibilityModel(replace(doc, electrical_limits=limits(power=5.0, hidden=("power",)))).states[power_label] is True,
          "a hidden limit's label comes back with it (the document has no separate setting)")


def test_group_clicks():
    power_line, power_label = Key(Part.LIMIT_LINE, "power"), Key(Part.LIMIT_LABEL, "power")

    # ---- groups: a click sets everything in the group, also what is grayed out for now
    doc = Document(axes=replace(cal), electrical_limits=limits(power=5.0, voltage=200.0, current=20.0), load_line=tangents_line())
    model = VisibilityModel(doc)
    limits_group = model.tree.children[1]
    model.set_leaf(power_line, False)
    check(model.check(limits_group) is Check.PARTIAL, "partly checked")
    model.set_group(limits_group, True)
    check(model.check(limits_group) is Check.ON and model.displayed(power_label), "checked: all of them")
    model.set_group(model.tree, False)
    check(model.check(model.tree) is Check.OFF
          and not any(model.displayed(leaf.key) for leaf in leaves(model.tree) if leaf.settable),
          "All unchecked: everything is hidden")
    model.set_leaf(KEY_AXIS_LINES, True)
    check(model.check(model.tree) is Check.PARTIAL and model.check(model.tree.children[0]) is Check.PARTIAL,
          "one item on: All and its group are partly checked")
    model.apply(doc)
    axes = doc.axes
    check((axes.lines_visible, axes.numbers_visible, axes.titles_visible) == (True, False, False), "axes written")
    check(all(not doc.electrical_limits[key].visibility.element_shown() for key in ("power", "voltage", "current")), "limits written")
    line = doc.load_line
    check((line.visibility, line.operating_point_visible, line.tangents.visible,
            line.interpolated_tangent_visible) == (
        LabeledElementVisibility.HIDDEN, False, False, False) and line.tangents.labels_visible is False,
          "load line written")
    back = VisibilityModel(doc)
    check(not back.displayed(KEY_LOAD_LINE) and back.displayed(KEY_AXIS_LINES), "and read back")


def test_labels_need_their_items():
    # ---- the load line label needs the line; the grid labels need the tangents or the interpolated tangent
    model = VisibilityModel(Document(axes=replace(cal), load_line=tangents_line()))
    model.set_leaf(KEY_LOAD_LINE, False)
    check(not model.displayed(KEY_LOAD_LABEL) and model.displayed(KEY_LOAD_OPERATING), "no line: no label; the dot stays")
    model.set_leaf(KEY_GRID_TANGENTS, False)
    check(model.enabled(KEY_GRID_LABELS), "the interpolated tangent still has a label")
    model.set_leaf(KEY_GRID_INTERPOLATED, False)
    check(not model.enabled(KEY_GRID_LABELS) and not model.displayed(KEY_GRID_LABELS), "neither: no labels")
    model.set_leaf(KEY_GRID_TANGENTS, True)
    check(model.displayed(KEY_GRID_LABELS), "tangents back: the labels' own setting returns")
    # a pentode graph has no interpolated tangent: no item for it, and the labels need the tangents alone
    pentode_doc = Document(axes=replace(cal), load_line=tangents_line(), graph_type=GraphType.PENTODE)
    pentode_model = VisibilityModel(pentode_doc)
    check(KEY_GRID_INTERPOLATED not in [leaf.key for leaf in leaves(pentode_model.tree)], "pentode: no such item")
    check(pentode_model.enabled(KEY_GRID_TANGENTS), "pentode: the tangents are there")
    pentode_model.apply(pentode_doc)
    check(pentode_doc.load_line.interpolated_tangent_visible, "pentode: its stored flag is left alone")
    pentode_model.set_leaf(KEY_GRID_TANGENTS, False)
    check(not pentode_model.enabled(KEY_GRID_LABELS), "pentode: no tangents, no labels")
    triode_model = VisibilityModel(Document(axes=replace(cal), load_line=tangents_line(), graph_type=GraphType.TRIODE))
    check(triode_model.enabled(KEY_GRID_INTERPOLATED), "triode: the item is there")


def test_tree_without_tangents():
    # a load line without tangents: the grid items are not there, and apply leaves their flags alone
    bare = Document(axes=replace(cal), load_line=LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0))
    model = VisibilityModel(bare)
    check(not model.enabled(KEY_GRID_TANGENTS) and model.enabled(KEY_LOAD_LINE), "no tangents: their items are grayed out")
    check(not model.enabled(KEY_LOAD_OPERATING) and not model.enabled(KEY_GRID_INTERPOLATED),
          "no operating point: its items are grayed out")
    withop = LoadLine.resistor(ra_kohm=2.0, b_plus_V=250.0)
    withop.operating_point_plate_V = 100.0
    model = VisibilityModel(Document(axes=replace(cal), load_line=withop))
    check(not model.enabled(KEY_GRID_LABELS), "no tangents: no grid labels either")
    check(model.enabled(KEY_LOAD_OPERATING) and not model.enabled(KEY_GRID_INTERPOLATED),
          "an operating point but no tangents: the dot can be set, the tangent can't")
    model.set_group(model.tree, False)
    model.apply(bare)
    check(bare.load_line.tangents.visible and bare.load_line.visibility is LabeledElementVisibility.HIDDEN, "their flags are left alone")


def test_saved_in_the_file():
    # ---- the file: written only when something is hidden, read back, checked
    line = tangents_line()
    d = Document(image_path="/x.png", image_sha256="ab", graph_type=GraphType.TRIODE, axes=replace(cal), load_line=line)
    check(all(key not in d.to_dict(GRAPH_FILE)["load_line"] for key in (
        "operating_point_visible", "grid_tangents_visible", "interpolated_tangent_visible")),
          "default: nothing written")
    check(d.to_dict(GRAPH_FILE)["load_line"]["visibility"] == "shown", "the line's visibility is always written")
    line.visibility, line.interpolated_tangent_visible = LabeledElementVisibility.HIDDEN, False
    data = json.loads(json.dumps(d.to_dict(GRAPH_FILE)))
    check(data["load_line"]["visibility"] == "hidden" and data["load_line"]["interpolated_tangent_visible"] is False
          and "operating_point_visible" not in data["load_line"], "only what is hidden is written")
    check(validate_document(data, GRAPH_FILE) == [], "valid")
    again = Document.from_dict(data, GRAPH_FILE, "/tmp/a.pcg").load_line
    check((again.visibility, again.interpolated_tangent_visible, again.operating_point_visible,
            again.tangents.visible) == (
        LabeledElementVisibility.HIDDEN, False, True, True), "read back")
    data["load_line"]["grid_tangents_visible"] = "no"
    field = STR.FILE_LOAD_LINE_FIELD.format(key="grid_tangents_visible")
    check(any(field in p for p in validate_document(data, GRAPH_FILE)),
          "not true or false: a problem")


####################################################################################################
##  DISPLAY OF THE GRAPH'S ELEMENTS  >  Visibility: popup
####################################################################################################
def test_panel_rows():
    # ---- the rows of the panel: dependents are below what they depend on, indented
    doc = Document(axes=replace(cal), electrical_limits=limits(power=5.0), load_line=tangents_line())
    lines = [(r.node.text, r.depth) for r in rows(VisibilityModel(doc).tree)]
    check(lines[:5] == [(STR.VIS_ALL, 0), (STR.AXES_MENU, 1), (STR.AXES_LINES, 2), (STR.AXES_NUMBERS, 2),
                        (STR.AXES_LABELS, 2)], f"axes: three at one level: {lines[:5]}")
    limit_rows = lines[6:12]
    check(limit_rows[0] == (POWER.description, 2) and limit_rows[1] == (STR.LABEL_NAME_FREE, 3)
          and limit_rows[2][1] == 2 and limit_rows[3] == (STR.LABEL_NAME_FREE, 3), f"limit, its label below: {limit_rows}")
    check(lines[-14:] == [
            (STR.LINE_DC, 1), (STR.VIS_LINE, 2), (STR.LABEL_NAME_FREE, 3), (STR.VIS_OPERATING, 2), (STR.VIS_GRID, 2),
            (STR.VIS_TANGENTS, 3), (STR.VIS_INTERPOLATED, 3), (STR.VIS_GRID_LABELS, 3), (STR.LINE_AC, 1),
            (STR.VIS_LINE, 2), (STR.LABEL_NAME_FREE, 3), (STR.VIS_GRID, 2), (STR.VIS_TANGENTS, 3),
            (STR.VIS_GRID_LABELS, 3)],
          f"DC load line with tangents inside it, the AC load line (with its own) beside it: {lines[-14:]}")
    # the DC group's box covers the tangents; the sub-group's covers just them
    model = VisibilityModel(doc)
    dc_group, grid_group = model.tree.children[2], model.tree.children[2].children[3]
    check(isinstance(grid_group, Group) and grid_group.text == STR.VIS_GRID, "the tangents are a group in DC")
    model.set_group(grid_group, False)
    check(model.check(grid_group) is Check.OFF and model.check(dc_group) is Check.PARTIAL, "just the tangents are off")
    model.set_group(dc_group, True)
    check(model.check(grid_group) is Check.ON and model.check(dc_group) is Check.ON, "the DC group sets the tangents too")

    h = make(Document(axes=replace(cal), electrical_limits=limits(voltage=200.0)))
    entries = h.mode.graph_menu_entries()
    check([e.text for e in entries if e][0] == STR.VISIBILITY_MENU, "the Graph menu item")
    check(entries[0].slot is not None and not entries[0].items, "a plain item that opens the panel")
    check(h.mode.activity() is Activity.IDLE, "idle before")

    h, p = opened()
    check(h.mode.activity() is Activity.EDITING_VISIBILITY and h.mode._visibility.active, "the activity")
    check(h.menu_updates == 1 and h.redraws == 1, "menus and side panel updated on opening")
    state = h.mode.menu_state()
    check(state.busy and not state.close, "busy: the menus are limited")
    can = h.mode._allowed_operations()
    check(not (can.save or can.close or can.draw_load_line or can.context_menu
               or can.define_axes), "nothing but the panel's own work is allowed")
    check(h.mode.context_menu_entries((0, 0)) == [], "no right-click menu")
    h.mode._edit_visibility()
    check(len(h.panels) == 1, "a second Visibility... does nothing")
    h.mode.on_click(ImagePoint(10, 10))
    check(h.mode.hover(ImagePoint(10, 10)) is None, "the pointer does nothing")

    p.click(KEY_AXIS_NUMBERS, False)
    p.click(Key(Part.LIMIT_LINE, "voltage"), False)
    check(h.seen[-2:] == [(False, True), (False, False)], f"live: each click redrew the graph: {h.seen[-2:]}")
    p.on_ok()
    check(h.committed == [None] and not h.doc.axes.numbers_visible and not h.doc.electrical_limits["voltage"].visibility.element_shown(),
          "OK: one edit, no message")
    check(p.dismissed and h.focused == 1 and h.mode.activity() is Activity.IDLE, "closed, the view has the keyboard")

    h, p = opened()
    p.click(KEY_AXIS_LINES, False)
    check(not h.doc.axes.lines_visible, "shown while open")
    p.on_cancel()
    check(h.committed == [] and h.doc.axes.lines_visible and h.redraws >= 2, "Cancel: no edit, put back, redrawn")
    check(p.dismissed and h.mode.activity() is Activity.IDLE, "closed")

    h, p = opened()
    p.click(KEY_AXIS_LABELS, False)
    check(h.mode.handle_escape() and h.doc.axes.titles_visible and p.dismissed and h.committed == [], "Esc is Cancel")
    check(not h.mode.handle_escape(), "and Esc does nothing more")

    h, p = opened()
    p.click(KEY_AXIS_LABELS, False)
    check(h.mode.handle_enter() and not h.doc.axes.titles_visible and h.committed == [None], "Enter is OK")

    h, p = opened()
    p.click(KEY_AXIS_LINES, False)
    p.click(KEY_AXIS_LINES, True)
    p.on_ok()
    check(h.committed == [] and h.doc.axes.lines_visible, "OK with nothing different in the end: no edit")

    h, p = opened()
    p.on_ok()
    check(h.committed == [], "OK without a change: no edit")

    h, p = opened()
    p.click(KEY_AXIS_LINES, False)
    h.mode._visibility.reset()
    check(h.doc.axes.lines_visible and p.dismissed and h.mode.activity() is Activity.IDLE, "leaving the graph is Cancel")
    h.mode._visibility.reset()

    h = make(Document())
    h.mode._edit_visibility()
    check(not h.mode._visibility.active, "no axes: no panel")


def test_popup_for_one_group():
    power_line, power_label = Key(Part.LIMIT_LINE, "power"), Key(Part.LIMIT_LABEL, "power")

    # ---- the reduced popup (from a right-click menu): one group, near the click
    full = Document(axes=replace(cal), load_line=tangents_line(), electrical_limits=limits(voltage=200.0))
    dc_keys = {leaf.key for leaf in leaves(VisibilityModel(full, Section.DC).tree)}
    check(VisibilityModel(full, Section.DC).tree.text == STR.LINE_DC and KEY_LOAD_LINE in dc_keys
          and KEY_GRID_TANGENTS in dc_keys and KEY_AXIS_LINES not in dc_keys and power_line not in dc_keys, "DC section")
    check(VisibilityModel(full, Section.AC).tree.text == STR.LINE_AC, "AC section")
    both = VisibilityModel(full, Section.LOAD_LINES).tree
    check(both.text == STR.VIS_LOAD_LINES and [child.text for child in both.children] == [STR.LINE_DC, STR.LINE_AC],
          "load lines section: the DC and the AC group")
    limit_keys = {leaf.key for leaf in leaves(VisibilityModel(full, Section.LIMITS).tree)}
    check(VisibilityModel(full, Section.LIMITS).tree.text == STR.VIS_LIMITS and power_line in limit_keys
          and power_label in limit_keys and KEY_LOAD_LINE not in limit_keys and KEY_AXIS_LINES not in limit_keys,
          "limits section: every limit with its label")
    axes_keys = {leaf.key for leaf in leaves(VisibilityModel(full, Section.AXES).tree)}
    check(axes_keys == {KEY_AXIS_LINES, KEY_AXIS_NUMBERS, KEY_AXIS_LABELS}, "axes section: lines, numbers, labels")
    check(VisibilityModel(full, Section.DC).states == VisibilityModel(full).states, "the states are all there either way")
    h = make(full)
    h.mode._edit_visibility(section=Section.DC, near=(30, 40))
    check(h.panels[-1]._model.tree.text == STR.LINE_DC and h.panels[-1].near == (30, 40), "opened for DC near the click")
    h.panels[-1].click(KEY_LOAD_LINE, False)
    check(h.doc.load_line.visibility is LabeledElementVisibility.HIDDEN and h.doc.axes.lines_visible, "live, and only what was clicked")
    h.panels[-1].on_cancel()
    check(h.doc.load_line.visibility is LabeledElementVisibility.SHOWN, "Cancel puts it back")
    h.mode._edit_visibility()
    check(h.panels[-1].near is None and h.panels[-1]._model.tree.text == STR.VIS_ALL, "from the menu: all, no position")
    h.panels[-1].on_cancel()
    entry = h.mode._visibility_entry(section=Section.AXES, global_pos=(7, 8))
    check(entry.text == STR.VISIBILITY_MENU, "the menu item")
    entry.slot()
    check(h.panels[-1].near == (7, 8) and h.panels[-1]._model.tree.text == STR.AXES_MENU, "the item opens the axes group")
    h.panels[-1].on_cancel()


test_tree_to_begin_with()
test_limit_label_needs_its_line()
test_group_clicks()
test_labels_need_their_items()
test_tree_without_tangents()
test_saved_in_the_file()
test_panel_rows()
test_popup_for_one_group()
check.finish()
