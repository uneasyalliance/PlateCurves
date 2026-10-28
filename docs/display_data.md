# Display data (`pcg/display.py`, Qt-free)
- How things are shown is stored with the thing it belongs to, never in separate flags on the document, so invalid
  combinations (a label shown without its element) cannot be represented.
- `Placement(dx, dy, background)`: a label's offset (image pixels) from where it would go by default, so a moved label
  follows its element when the element changes; (0, 0) = not moved. `Background` is opaque / translucent / transparent
  (default transparent).
- `Visibility` (SHOWN / LABEL_HIDDEN / HIDDEN) is the three states of an element with a label: both shown, element
  alone, both hidden. `ElementDisplay(visibility, label: Placement)` goes with each defined limit
  (`DefinedLimit(value, display)`; `Document.limits` maps `ElectricalLimit.key` to it; an undefined limit is simply
  absent). Hiding an element hides its label too; showing it brings both back.
- `LabelDisplay(shown, placement)` is for a label of something that is always shown: `LoadLine.label` (the Ra / Rk or Ip
  text, belongs to the load line). (The operating point's values are not a label: they are the data readout of the side
  panel, see `docs/side_panel.md`.)
- Axes: three separate settings, `AxisCalibration.visible` (the two axis lines with their tick marks),
  `numbers_visible` (the tick numbers) and `titles_visible` (both axis titles together, always), and the two title
  placements `x_title`, `y_title`. `Document.axes_hidden()` says axes exist but all three are hidden. Pointing at an
  axis point forces all three into view (`axes_forced`). What is not shown still counts in the layout (the titles do
  not move when the numbers are hidden). The axis titles are drawn in `TEXT_LABEL_COLOR` (near black, as the free
  labels), the lines and numbers in `AXIS_COLOR`.
- Saved forms: `Placement` = `{dx, dy, background}`; `ElementDisplay` = `{visibility, label: Placement}`; `LabelDisplay`
  = `{shown, dx, dy, background}`. Anything left out takes the default; wrong types are validation errors.
- Drawing (`OverlayRenderer._overlay_label(text, color, position, placement)`): the label goes where `position` (the
  default place) says plus the placement's offset, clamped to the image; a non-transparent background is a rectangle
  (`LABEL_BACKGROUND_COLORS`, `LABEL_BACKGROUND_PAD`) that is a child of the text item, stacked behind it, so it moves
  and turns with the text. A label whose `Visibility` / `shown` says hidden is not drawn. The axis titles use their
  placements the same way; the tick values have no placement. Labels scale with the image (font size from the image).
- Moving a label: press and hold the left button on it (`LabelDrag` in `label_drag.py`, `HOLD_MS` = 350), then drag.
  States IDLE > PENDING (button down; moving more than `QApplication.startDragDistance()` or releasing cancels it) >
  ARMED (dashed `MARKER_COLOR` outline, four-arrow pointer via `GraphView.set_moving_label`) > DRAGGING (the item
  moves live, kept on the image). Release stores the new offset from the label's unmoved position
  (`OverlayRenderer.label_geometry`) with `labels.set_placement` and commits "<Label> moved."; a release without a
  move changes nothing. Esc (checked before the mode's Esc), focus loss, closing / opening a file cancel. Only when
  `mode.can_edit_labels()` (image shown, not picking), not while the view animates or Space-panning. The right-click
  menu is ignored while a drag is active. `GraphView` forwards the left button events through `view.label_drag` (and, before it, `view.operating_drag`: the operating point's dot, see `docs/operating_point.md`).

## The user's own labels (`pcg/free_label.py`)
`FreeLabel(text, x, y, placement)`: text of several lines the user added with "Add label here..." (right-click, see
`docs/modes_and_menus.md`), at the image position (x, y) of its top-left corner, with the usual `Placement` (a drag offset
and a background). They are in `Document.free_labels`, saved as the optional `labels` list (`docs/file_formats.md`),
drawn by `OverlayRenderer.redraw` with `LabelRef(LabelKind.FREE, key=str(index))` so that hit-testing, dragging and the
background menus work as for the other labels. They cannot be hidden, only deleted.
