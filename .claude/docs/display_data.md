# Display data (`core/display.py`, Qt-free)
- How things are shown is stored with the thing it belongs to, never in separate flags on the document, so invalid
  combinations (a label shown without its element) cannot be represented.
- `LabelSettings(offset, background, border)`: what the user has changed about one label. `offset` (an `ImageVector`) is
  from where it would go by default, so a moved label follows its element; (0, 0) = not moved. `Background` is opaque,
  translucent or transparent (default). It is changed in place, so a kept reference means the same label after a change
  (which label goes by `is`; `==` compares contents). `replace()` keeps the same object, and a dataclass field that holds
  one needs `default_factory`.
- Visibility and label settings are separate fields. `LabeledElementVisibility` (SHOWN / LABEL_HIDDEN / HIDDEN) is the
  three states of an element with a label: hiding the element hides its label too, showing it brings both back. The
  limits (`DefinedLimit`; an undefined limit is absent from `Document.electrical_limits`) and both load lines use it.
  (The operating point's values are not a label: they are in the side panel's readout.)
- Axes have three separate settings: the lines with ticks (`lines_visible`), the tick numbers (`numbers_visible`) and both
  titles (`titles_visible`), plus `x_title_settings` and `y_title_settings`. Pointing at an axis point forces all three
  into view. What is not shown still counts in the layout (titles don't move when numbers are hidden).
- Saved forms: `.claude/docs/file_formats.md`.

## Drawn labels (`ui/graph_labels.py`)
- Every label is a `LabelSpec` (text, color, `place`, `group`, `settings`, `free`), built anew at each redraw. `place`
  gets the text's rectangle and returns the default position; `group` is the visibility popup group for the label's menu
  (None = no such entry). The overlay says what to draw; `GraphLabels` makes the items and has the hit test and the
  commands. Something that must mean the same label after a redraw holds the `LabelSettings` and compares with `is`.
- The label goes at the default place plus the offset, kept on the image. A non-transparent background is a rectangle
  that is a child of the text item, so it moves and turns with it; a border is a black pen on the same rectangle (also
  for a transparent label), proportional to the text height, so it zooms like the text.
- Load line labels (DC and AC): the default place is by the middle of the visible part (above the right end for a
  constant current DC line), lifted off the line to its upper side by half a tangent length plus a grid label's height, so
  that it is clear of any tangent marked later. It does not depend on the tangents and nothing moves it afterwards. The
  label height is taken as when the whole image fits the view.

## Moving a label
Press and hold the left button on it (`label_drag.py`, `hold_drag.py`: `HOLD_MS`), then drag: the pointer changes and a
dashed outline shows; moving or releasing early cancels. Release stores the new offset and commits "<Label> moved."
(nothing without a move). Esc (before the mode's Esc), focus loss and closing / opening a file cancel. Only when
`mode.can_edit_labels()`, not while the view animates or Space-panning; right-click is ignored during a drag. The
operating point's dot has its own drag, tried first (`.claude/docs/operating_point.md`).

## The user's own labels (`core/free_label.py`)
`FreeLabel(text, x_px, y_px, settings)`: text of several lines added with "Add label here..."
(`.claude/docs/modes_and_menus.md`), at the image position of its top left corner, in `Document.free_labels`. It is
drawn and handled as a `LabelSpec` with `free` set and no group. It is changed in place, compared by identity, and can't
be hidden, only removed.

## The visibility popup (`presentation/visibility_items.py`, `visibility_popup.py`, `visibility_tool.py`)
- Graph > "Visibility..." opens a small non-modal popup (`VisibilityPopup`, a `Tool` dialog) over the side panel, leaving
  the graph uncovered, sized to show every row (at most 80% of the screen; then the boxes scroll). It is plain indented
  checkboxes (no tree widget, so no collapse arrows) with OK and Cancel; the close button is Cancel.
- The rows (groups may nest):
  - All
    - Axes: lines, numbers, labels (independent).
    - Electrical limits: each limit, with "Label" below it.
    - DC load line: Line (with "Label"), Operating point, then the group Grid voltage tangents: Tangents, "Operating point
      tangent (interpolated)" (grayed until the operating point exists), "Grid voltage labels" (covers both kinds;
      available while either is shown).
    - AC load line: Line (with "Label"), then Grid voltage tangents: Tangents and "Grid voltage labels". Grayed until there
      is an AC load line; the group's items until it has tangents.
- A group's box is checked, empty or partly checked; a click sets everything in it (partly checked becomes checked),
  also the grayed items. Everything is visible by default. Something that does not exist is grayed out, checked and not
  counted in its group. A label needs its item: while that is unchecked the label's row is grayed and unchecked, but its
  own setting is kept. Only the axis numbers and titles are on their own.
- From a right-click menu only the group that was clicked is shown (`VisibilityModel(doc, section)`: `AXES`, `LIMITS`,
  `DC`, `AC`, or `LOAD_LINES`, a root "Load lines" row over DC and AC for the operating point's menu; the states are
  still all of them, so OK and Cancel treat the document alike), and the popup's corner is put at the click.
- It is live: every click applies and redraws. OK (or Enter) keeps it as one edit, with no status message; Cancel, Esc,
  leaving the graph, closing the window or ending with no difference puts everything back and makes no edit. It may take
  the keyboard (Tab, Space); its buttons take no focus; closing gives the keyboard back to the view.
- While it is open (`Activity.EDITING_VISIBILITY`) only View, Help and Quit work; right-click, label dragging, open /
  close and clicks are off; panning and zooming work.
- `VisibilityModel` (Qt-free) holds the tree and the states by `Key(Part, limit)`. The settings it edits are the ones
  above plus `operating_point_visible`, `interpolated_tangent_visible` and each `TangentSet`'s `visible` and
  `labels_visible`. A label is drawn only with its item, and everything of the load line is drawn while a tool works on it
  (`redraw(load_line_forced=)`). Hidden things are not hit.
