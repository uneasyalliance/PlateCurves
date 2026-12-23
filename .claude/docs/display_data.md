# Display data (`pcg/core/display.py`, Qt-free)
- How things are shown is stored with the thing it belongs to, never in separate flags on the document, so invalid
  combinations (a label shown without its element) cannot be represented.
- `LabelSettings(offset, background, border)`: what the user has changed about one label. `offset` (an `ImageVector`)
  is from where it would go by default, so a moved label follows its element when the element changes; (0, 0) = not
  moved. `Background` is opaque / translucent / transparent (default transparent). Whatever has the label holds one (the
  fields below, `FreeLabel.settings`), and it is changed in place, so a kept reference means the same label after a
  change (which label goes by `is`, `==` compares contents). A field holding one needs `default_factory`. `replace()`
  keeps the same object. `Document._all_label_settings()` lists them all.
- Visibility and the label's settings are separate fields of whatever has the label, not one object.
- `LabeledElementVisibility` (SHOWN / LABEL_HIDDEN / HIDDEN) is the three states of an element with a label: both
  shown, element alone, both hidden. Defined limits (`DefinedLimit(value, visibility, label_settings)`;
  `Document.electrical_limits` maps `ElectricalLimit.key` to it; an undefined limit is simply absent) and the AC load line
  (`AcLoadLine.visibility`, `AcLoadLine.label_settings`) use it: hiding the element hides its label too; showing it brings
  both back.
- The DC load line has two independent flags, `LoadLine.line_visible` and `LoadLine.label_visible` (the Ra / Rk or Ip
  text), so its label's setting is kept while the line is hidden; its label's settings are in `label_settings`. (The
  operating point's values are not a label: they are the data readout of the side panel, see
  `.claude/docs/side_panel.md`.)
- Axes: three separate settings, `AxisCalibration.visible` (the two axis lines with their tick marks),
  `numbers_visible` (the tick numbers) and `titles_visible` (both axis titles together, always), and the two title
  settings `x_title_settings`, `y_title_settings`. `Document.axes_hidden()` says axes exist but all three are hidden. Pointing at an
  axis point forces all three into view (`axes_forced`). What is not shown still counts in the layout (the titles do
  not move when the numbers are hidden). The axis titles are drawn in `TEXT_LABEL_COLOR` (near black, as the free
  labels), the lines and numbers in `AXIS_COLOR`.
- Saved forms (keys: see `.claude/docs/file_formats.md`): `LabelSettings` = `{dx_px, dy_px, background}` (the offset's x and y) plus `border: true` only when the
  label has a border; a limit and the AC load line have `visibility` (`shown`, `label_hidden` or `hidden`) and `label:
  LabelSettings` (`labeled_element_to_dict`); the DC load line's `label` = the `LabelSettings` keys plus `visible:
  false` only when hidden. Anything left out takes the default; wrong types are validation errors.
- Drawn labels (`GraphLabels`, `pcg/ui/graph_labels.py`): every label is described by a `LabelSpec` (text, color, `place`, `group`,
  `settings`, `free`: the `FreeLabel` if it is one), built anew at each redraw. `place` is a function that is given the rectangle of the text and returns
  the default position; `group` is the visibility popup group for the label's menu (`None`: no such entry);
  `settings` is the `LabelSettings` stored with whatever has the label. The overlay says what to draw;
  `GraphLabels` makes the items, has the hit test, the commands and their menu entries, and keeps what it drew as
  `DrawnLabel(spec, item, default)`. Something that must still mean the same label after a redraw holds the
  `LabelSettings` and compares with `is` (they are equal by value, so `==` would not do): `drawn_label(settings)`.
- Drawing (`GraphLabels.draw(label, angle)`): the label goes where `place` (the
  default place) says plus the settings' offset, clamped to the image; a non-transparent background is a rectangle
  (`LABEL_BACKGROUND_COLORS`, `LABEL_BACKGROUND_PAD`) that is a child of the text item, stacked behind it, so it moves
  and turns with the text. A label with a border (`LabelSettings.border`) gets the same rectangle with a black pen (also
  behind a transparent label); the pen is `LABEL_BORDER_FRACTION` (1/15) of the text height wide, at least
  `LABEL_BORDER_LEAST` image pixels, so the border zooms like the text. A label whose visibility setting says hidden is not drawn. The axis titles use their
  settings the same way; the tick values have none. Labels scale with the image (font size from the image).
- Moving a label: press and hold the left button on it (`LabelDrag` in `label_drag.py`; the press-and-hold steps are in `hold_drag.py`, `HOLD_MS` = 350), then drag.
  States IDLE > PENDING (button down; moving more than `QApplication.startDragDistance()` or releasing cancels it) >
  ARMED (dashed `MARKER_COLOR` outline, four-arrow pointer via `GraphView.set_moving_label`) > DRAGGING (the item
  moves live, kept on the image). Release stores the new offset from the label's unmoved position
  (`GraphLabels.drawn_label`) in the label's `LabelSettings` and commits "<Label> moved."; a release without a
  move changes nothing. Esc (checked before the mode's Esc), focus loss, closing / opening a file cancel. Only when
  `mode.can_edit_labels()` (image shown, not picking), not while the view animates or Space-panning. The right-click
  menu is ignored while a drag is active. `GraphView` forwards the left button events through `view.label_drag` (and, before it, `view.operating_drag`: the operating point's dot, see `.claude/docs/operating_point.md`).

## The user's own labels (`pcg/core/free_label.py`)
`FreeLabel(text, x_px, y_px, settings)`: text of several lines the user added with "Add label here..." (right-click, see
`.claude/docs/modes_and_menus.md`), at the image position (x, y) of its top-left corner, with the usual `LabelSettings` (a drag offset
and a background). They are in `Document.free_labels`, saved as the optional `labels` list (`.claude/docs/file_formats.md`),
drawn by `OverlayRenderer.redraw` through `GraphLabels.draw`, as a `LabelSpec` with the free label itself (`free`), its settings and no group, so that hit-testing,
dragging and the background menus work as for the other labels. A `FreeLabel` is changed in place and compared by
identity. They cannot be hidden, only removed.

## The visibility popup (`pcg/presentation/visibility_items.py`, `visibility_popup.py`, `visibility_tool.py`)
- Graph > "Visibility..." (also in the general right-click menu, which is the Graph menu) opens the visibility popup: a
  small non-modal popup (`VisibilityPopup`, a `QDialog` with the `Tool` window flag: it stays in front of its main window, hides while the app is inactive, and has the small tool title bar) placed over the side panel (its left edge at the side panel's
  left edge, its top at the side panel's top; the graph stays uncovered), sized to show every row (at most 80% of the screen's height; the
  boxes scroll beyond that). The side panel keeps its readout. It is plain checkboxes in a scroll area (no tree widget,
  so no collapse arrows), indented by what they belong to (rows `ROW_SPACING` = 2 px apart), with OK and Cancel pinned below (8 px margins; above them `BUTTONS_TOP_MARGIN` = 4 px, and the list has `LIST_BOTTOM_MARGIN` = 2 px below its last row; the popup's own layout spacing is 0; OK and Cancel are `BUTTON_SPACING` = 8 px apart). Its close button is Cancel. Rows (`rows(tree)`): All (depth 0); the groups Axes, Electrical limits, DC load line, AC load line
  (1), and inside DC load line the group Grid voltage tangents (2: groups can be nested, `_add_rows` recurses); the boxes
  one level deeper than their group, a label one more because it hangs on the item above it:
  - Axes: lines, numbers, labels, independent.
  - Electrical limits: each limit is one item (its line or curve), with "Label" below it.
  - DC load line: Line with "Label" below it; Operating point beside Line (no label), then the group Grid voltage
    tangents. Grayed out until the operating point is defined. The group's box covers the tangents too.
  - AC load line: Line with "Label" below it, then the group Grid voltage tangents with Tangents and "Grid voltage
    labels" (no interpolated tangent of its own: that one belongs to the DC group); grayed out until there is an AC load
    line, the group's items until there are AC tangents. The AC tangents are drawn like the DC ones, in the AC green.
    When AC tangents are first marked the DC "Tangents" (and the interpolated one) are switched off: use this popup to show
    them again.
  - Grid voltage tangents (inside DC load line, its box sets just them): Tangents, "Operating point tangent (interpolated)" (grayed out until the operating point is
    defined), then "Grid voltage labels" last at the same level: it covers both kinds of tangent and is available
    while either is shown.
  A group's box is checked, empty or partly checked (`Check`, `QCheckBox.setTristate`); a click on a group sets
  everything in it (a partly checked one becomes checked), also the items grayed out for now. Everything is visible by
  default.
- Every right-click menu of something that can be hidden ends with "Visibility..." (see `.claude/docs/modes_and_menus.md`: it is
  the only way to hide or show a single thing; no menu has a Hide / Show item). It opens the same popup with only the
  group that was clicked, `VisibilityModel(doc, section)` with `Section.AXES` / `LIMITS` / `DC` / `AC` / `LOAD_LINES`
  (the group's top row is its box; `LOAD_LINES` is a root row "Load lines", `STR.VIS_LOAD_LINES`, over the DC and AC groups,
  for the operating point's menu; the states are still all of them, so OK and Cancel treat the whole document alike). `VisibilityTool.start(section, near)` passes the
  click's screen position to the popup, which then puts its corner there (kept on the screen) instead of over the side panel.
- It is live: every click calls `VisibilityTool._changed` (`VisibilityModel.apply` and a redraw). OK (or Enter) keeps it
  as one edit (`host.commit()`, no status message); Cancel, Esc, leaving the graph or closing the window (`reset`), or
  no difference in the end, puts everything back (applying the model read before the popup opened) and makes no edit.
  Closing gives the keyboard to the graph view (`view.focus_view()`).
- The popup may take the keyboard (the first enabled box gets it on opening; Tab moves between boxes, Space toggles);
  its buttons do not take focus. The popup handles Esc / Enter itself; with the keyboard in the view, `GraphMode`
  does (`handle_escape` / `handle_enter`).
- `Activity.EDITING_VISIBILITY` while it is open: the menus are limited to View, Help and Quit (so "Visibility..." is
  grayed), right-click menus and label dragging are off, file open / close is blocked, clicks and hover do nothing;
  panning and zooming still work.
- `VisibilityModel` (Qt-free) holds the tree (`_build_tree`) and the states by `Key(Part, limit)`. A leaf that is not
  there (a limit that is not defined, no load line, no grid tangents) is grayed out, checked, and not counted in its
  group. A label needs the item it belongs to (`Leaf.needs`): while that is unchecked the label's row is grayed out and
  unchecked, and the label's own setting is kept (so the line coming back brings the label back as it was). Only the axis
  numbers and titles are on their own. A limit has no separate setting for a hidden element's label (`LabeledElementVisibility`), so
  a hidden limit's label is shown again with it.
- Where the settings live (nothing new for the axes and limits): `AxisCalibration.lines_visible` / `numbers_visible` /
  `titles_visible`; the limits' and AC line's `LabeledElementVisibility`; `LoadLine.label_visible`, and the flags `line_visible`, `operating_point_visible`,
  `interpolated_tangent_visible` (`VISIBLE_FIELDS`; named as in the file, written only when false); of each line's `TangentSet`, `visible` and `labels_visible` (in the file `grid_tangents_visible`, `grid_labels_visible`). The renderer draws a label only with its item (the Ra / Rk tag with the line, the grid voltages with
  their tangents, the interpolated Ec with the interpolated tangent) and draws everything of the load line while a tool
  works on it (`redraw(load_line_forced=...)`: choosing the operating point, a grid session). Hidden things are not
  hit: `LoadLineTool.near`, `near_operating_point` and `GridTool.nearest_point` (idle) ignore them.
