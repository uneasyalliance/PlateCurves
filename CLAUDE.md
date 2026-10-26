# Plate Curve Grapher

Native desktop GUI (Python + PySide6). `plate_curve_grapher.py` is only a launcher; the program is
the package `pcg/` next to it (see Structure).
The user imports an image of an electronic device's characteristic graph, calibrates its axes
(X = "Plate Volts", Y = "Plate milliamps"), overlays translucent light-gray electrical limits (a max power
dissipation curve, max voltage and max current lines), draws a DC load line (resistor-loaded or constant-current), and saves
templates (`.pcg_tmpl`) and load line graphs (`.pcg`).

Run: `pip install PySide6` then `python plate_curve_grapher.py`. The user runs it from source on
macOS so far (Linux and Windows not tried yet) and does not want to distribute a compiled app.

## Working agreement
- **Do not invent requirements.** If something is ambiguous, ask first. Make only the change
  requested; list other ideas instead of doing them.
- Prefer changes that reduce complexity. (A declarative menu-rules refactor was tried and
  reverted as too complex.) Do not do refactors that were not asked for.
- Keep `VERSION = "0.1"`; it is unreleased and unstable. Do not bump it and do not add version
  checks to file loading.
- Never use the middle mouse button for anything.
- After a change: `python tests/run_all.py`, `python tests_qt/test_real_qt.py`, `ruff check` (config in `ruff.toml`), `mypy`
  (config in `mypy.ini`), and run the app. The sandbox sessions had no PySide6, so the GUI and `tests_qt` were never run
  there; `tests/` use a stubbed Qt (`tests/qt_stubs.py`). `tests_qt/test_real_qt.py` was written
  without being run: if it fails, suspect the test as well as the program.

## Code style
- Calls to the app's own functions with **more than one parameter** pass arguments by name
  (including `anchored_center` and `blend_view`). Single-parameter calls stay positional, except
  the approved keeps: `message=` for `AxisTool.cancel()` and `commit()`, `step=` for
  `_show_expected_point`, `key=` for `keyboard_help_rows`. Qt/library calls stay positional
  (so `GraphView(self.scene)`).
- When a bracketed list (argument list, list, dict, tuple) is broken over several lines, the
  closing bracket goes at the end of the last line, never alone on its own line. No trailing comma
  before a closing bracket, except in a one-element tuple like `(Dummy,)`.
- **Layout rules** (production code only; not applied to `tests/`, `tests_qt/`, `qt_stubs.py`). There is **no
  formatter: never run `ruff format`** (it cannot do these rules); lay code out by hand and check with `ruff check`.
  - A continued line is indented 8 spaces relative to the line containing the opening bracket.
  - A list with more than three items (parameter, argument, list, dict, tuple; `self`/`cls` not counted) is always
    one item per line; a three-item list that has to split for any reason is also one item per line.
  - A bracketed group of three or fewer items that fits within 120 columns stays on one line; do not break after
    the opening bracket just to put the items on a continuation line.
  - A group that has to be split and whose first item can start right after the opening bracket at no more than 8
    columns from the start of the line does so (`rows = [("a", 1),` / `return (x,`); the other items go on the
    following lines, lined up with the first item (indented 8, or 6 or 7 when the first item starts there; when it would start
    before column 6, pad with as many spaces as needed after the bracket so it starts at 6: `fail( f"..."`). Otherwise the break goes right after the opening bracket. No line ends in a lone
    opening bracket of a parenthesised or literal group, and no bracket starts a line by itself.
  - A group of up to 6 items, each at most 4 characters long (quote characters and spaces count as half a character) and without brackets inside,
    is never split just for its own sake: `QColor(170, 170, 170, 130)`, `for m in (1, 2, 5, 10)`.
  - Subscripts (`tuple[float, float, float, float]`) are not split by the item count.
  - A condition or expression that is too long breaks before `and`, `or` or `|`, the lines at the same indent.
  - Every `return` and `raise` is followed by a blank line (after its last line, if it spans several), whatever
    follows, including the statement after the block it ends, and the end of a function (a blank line follows every
    function, a nested one too). The only exceptions: the end of the file, and a next line that continues the
    statement's chain (`else`, `elif`, `except`, `finally`, `case`; the chain is one unit and the blank line goes
    after all of it). A whole try/except (after its last clause) is followed by a blank line too, unless it is at the
    end of a function. `with` and `match` behave like loops in the rules below.
  - An if/elif/else chain (any `if` with an `else` or `elif`) is followed by a blank line, whatever comes next
    (another chain, a plain `if`, a loop, `try`, `return`, an ordinary statement), unless it is the last statement of
    its block. A chain next to another chain, a plain `if`, or a `for`/`while`/`try` has a blank line between them.
    Chains nested inside a branch of another `if` need no blank line before or after (the nesting sets them off).
    Consecutive plain `if`s (no elif/else) need none, unless the first ends in `return`/`raise`.
    The blank-line rules are applied to `pcg/`; existing test scripts are not reformatted for them.
- **Type hints** on every function in `pcg/` (parameters and return, `-> None` included), in the `X | None` style.
  Shared shapes are aliases in `pcg/aliases.py` (`Point`, `Rect`, `Anchor`, `JsonDict`). Qt-facing modules use
  `from __future__ import annotations` and import `MainWindow` / `GraphView` only under `TYPE_CHECKING`. An attribute
  that starts as `None` is declared (`self.step: int | None = None`); where code relies on a value being set, use a
  local `assert x is not None` rather than a cast. Check with `mypy` (config in `mypy.ini`); it was clean without
  PySide6 installed, so run it on a machine with PySide6 too and fix what the real Qt types show.
- **Comments on parameters:** a parameter whose meaning, unit or coordinate space is not clear from its name and type
  gets a short trailing comment when the parameter list is one-per-line, else a note in the docstring. A positional
  argument or magic number in a call whose meaning is not implied by the function name gets a comment on the line(s)
  above the call (or a named constant, as `Z_*` in `style.py`). Never split a call just to attach comments.
- A long line is one over 120 characters (`ruff.toml`: `line-length = 120`, `ruff check` reports E501).
- Use `X | None` annotations, not `Optional`. Two blank lines between top-level definitions.
- Shortcut strings live in `SC_*` constants; Help text is built from them.
- A constant used by one module is defined in that module (e.g. `NEAR_LINE_PIXELS` in `load_line_tool`,
  `ZOOM_MAX` in `graph_view`, `AUTO_ZOOM` in `axis_tool`); `constants.py` keeps only shared ones
  (`X_UNITS`, `Y_UNITS`, `OHM`, `VERSION`, `WINDOW_FRAME_HEIGHT`); `MARKER_SIZE` and `PICK_CURSOR_SIZE` are in `style.py`.

## Structure (top to bottom)
`plate_curve_grapher.py` -> `pcg.app.main()`. Modules in `pcg/`:
- Qt-free (tested without PySide6): `constants`, `mode_id` (ModeId enum), `filekinds` (FileKind table,
  `kind_for_path`), `axis_calibration` (`axis_directions`, `AxisCalibration` with `with_origin_at` /
  `with_x_end_at` / `with_y_end_at`, `nearest_axis_point`, `axes_acceptable`), `electrical_limits` (the
  `ELECTRICAL_LIMITS` table: max power, voltage, current), `label_drag` (press-and-hold label moving), `grid_rules` (the rules for the grid tangents), `grid_geometry` (tick and label directions), `gauge_geometry` (the tangent gauge: angles, slopes in data units, the `Gauge` that is drawn), `grid_tool` (`GridTool`: marking, moving, adding and removing them), `grid_panel` (the control panel shown while marking), `graph_data` (`graph_data_text`: the text of the graph data label), `labels` (`LabelRef`: which label, and reading / changing its display data), `limit_geometry` (where the limits are; which one is under the pointer), `display` (how things are shown: `Visibility`, `Placement`, `Background`, `ElementDisplay`, `LabelDisplay`), `load_line_model` (`LoadLine`: the DC load line and its calculations, all in terms of the plate voltage along the line; `GridTangent`: `grid_V`, `plate_V`, `slope_mA_per_V`),
  `document` (`Document`, `file_sha256`), `file_validation` (`validate_document`), `geometry` (ticks, `clip_segment`,
  `point_segment_distance`, `segment_fraction`, `popup_position`, `blend_view`, `anchored_center`, `default_window_size`).
- Type aliases: `aliases` (`Point`, `Rect`, `Anchor`, `JsonDict`).
- Qt helpers: `style` (colors, `cosmetic_pen`, the `Z_*` stacking order of scene items), `shortcuts` (`SC_*`), `help_text` (help rows),
  `dialogs` (`ask_numbers`, `place_popup`, `show_help_table`), `graph_view` (`GraphView`, input
  handling, zoom limits), `view_animation` (`ViewAnimator`: the automatic zoom / pan), `recent` (`RecentFiles`), `files` (reading/writing images, templates, graphs, with
  message boxes parented on `parent`).
- Parts of the window: `overlay` (`OverlayRenderer`: axes, electrical limits, load line drawing),
  `axis_tool` (everything about axis points, in one file: `AxisTool` is the facade the window uses
  and owns Edit and the hover circle; `DefineAxesTool` and `SelectNewTool` are the two picking
  tools, one active at a time; `TempItems` owns the markers and guide lines in the scene),
  `load_line_tool` (`LoadLineTool`: draw / clear the DC load line, `near` = pointer on the line, choose / remove the operating point), `menus` (`AppMenus`: menu bar
  per mode, recent files menu), `modes` (what the program does in each mode, below).
- `main_window` (`MainWindow`: wires the parts, title, save/open, window; forwards everything that
  depends on the mode to `self.mode`).

Modes (`modes.py`): `EmptyMode` is the base (answers "no" / does nothing), `ImageMode` adds what the
two modes with an image share (show / hide, the electrical limits commands, the general right-click
menu, the V/mA tooltip, saving, drawing a load line),
`TemplateMode` (define / edit axes, hover circle, the axis point right-click menu, the "(Untitled template)"
title rule, Esc, the save prompt when moving on) and `LoadLineMode` (save as graph, clear load
line, the load line right-click menu). The window creates the mode in `set_mode` (`mode_for`), calls `leave()` on the old one, and
`MainWindow.mode_id` is just `mode.mode_id`. A mode owns the tools of its mode: `TemplateMode.axis_tool`
(an `AxisTool`) and `LoadLineMode.load_lines` (a `LoadLineTool`); they exist only while that mode is
current, so nothing in them checks the mode. A mode's methods: `can_save_as`, `save_kind`,
`document_modified`, `on_click`, `pointer_left_viewport`, `axes_forced`, `handle_escape`, `hover`
(returns the tooltip text), `context_menu_entries` (list of (text, slot), None = separator), the
commands, `start_load_line` (TemplateMode: asks to save the template, then enters Load Line mode),
`reset()` (drop a picking in progress; the window calls it before clearing the scene) and
`menu_state()` (a `MenuState`: which top-level menus are on the menu bar and which items are
enabled; `AppMenus.update` only applies it). Outside `modes.py` and `filekinds.py` nothing compares
modes.

Host pattern: `AxisTool(view, scene, host)` calls back the host (MainWindow) through `doc, image,
image_item, show_message, commit, redraw_overlays, animate_to_fit`; `LoadLineTool(host)` through
`doc, commit` (the host is also the dialog parent); the modes use `doc, image, view, scene, save,
set_mode, set_modified, commit`; `AppMenus(window)` calls window methods;
`OverlayRenderer.redraw(doc, image, axes_forced)`.

Tests: `tests/run_all.py` runs each `tests/test_*.py` as a script (module-level asserts, prints
"ALL OK") against a stand-in for Qt; `python tests_qt/test_real_qt.py` runs the real window against
real PySide6, headless (needs PySide6; never run in the sandbox, so run it locally); the Qt-free tests
(`test_axis_calibration.py`, `test_display.py`, `test_labels.py`, `test_grid_tangents.py` (except its one fake host), `test_electrical_limits.py`, `test_file_validation.py`, `test_geometry.py`) assert PySide6 is never imported.
New or substantially extended test scripts keep going after a failed check: a `check(condition, message)` helper
records the failure (file, line, message) and carries on, stops reporting after 20 failures, prints a count, and
exits non-zero at the end. (Older scripts still stop at their first failed `assert`.)

Refactors done: load line tool, define / select-new tools, temp items, `_on_hover` split,
`validate_document` flattened, `ViewAnimator`, modes (with their tools and menu rules).

## Modes and menus
- Modes: `EMPTY`, `TEMPLATE` (a graphic file opened), `LOAD_LINE` (template or `.pcg`
  opened, or a load line being drawn). `Document.modified` drives the "(modified)" title suffix.
- Menus are really added to / removed from the menu bar per mode (`AppMenus._refresh_menubar`, the
  rules are each mode's `menu_state()`)
  (hiding top-level menus is unreliable): File always; Graph in Template and Load Line modes (its items
  are rebuilt from the mode's `graph_menu_entries()` on every update: ONE axes item, a checkable "Show
  axes" ("Define axes" instead in Template mode while there are no axes), then for each electrical limit
  one of "Define max X" / "Remove max X" (Define grayed out without axes) and a checkable "Show max X ..."
  that is grayed out until the limit is defined); Load Line in Load Line mode, and in Template mode only
  once the axes are defined (Draw DC Load Line is how a template moves on); View when a file is open; Help
  always. Submenus use a disabled stand-in item to gray out reliably. "Delete DC load line" (Load Line
  menu and the load line's right-click menu) is one command.
- Draw DC Load Line from a modified template first offers to save it; afterwards the document is
  "(Untitled)". Opening a saved template does the same: it starts an untitled load
  line graph (the title shows "(Untitled)", Save asks for a .pcg name). No route back to template editing. A changed freshly imported
  image shows "(Untitled template)". Save writes silently once the file has a name; Save As
  warns before replacing an existing file. Closing or quitting with unsaved changes asks first.
- Electrical limits (`electrical_limits.py`, one table `ELECTRICAL_LIMITS`): max power (a curve,
  I = 1000 P / V), max voltage (a vertical line) and max current (a horizontal line), each with a value
  and a visible flag in the `Document` and the files. Define / Remove / Show / Hide work the same for
  all three, in both image modes (`ImageMode.define_limit` etc.), from the Graph menu or the right-click
  menu; defining replaces the old value and shows it. The number popup refuses a value that would be
  completely off the graph (the `check` argument of `ask_numbers`, `ElectricalLimit.problem`).
  Wording: "curve" for power, "line" for voltage and current ("Define max power", "Remove max
  power", "Hide max power curve").
- Right click anywhere on the image. Template mode near an axis point (see Axes model): only
  "Edit <point>" and "Select new <point>". Load Line mode within `NEAR_LINE_PIXELS` (5 screen pixels: as far as the glow reaches)
  of the drawn load line (`LoadLineTool.near`): "Set operating point", "Remove operating point" (only within `OPERATING_HIT_PIXELS` of the dot) and "Delete DC load line". Elsewhere the general menu:
  exactly the Graph menu (the same `graph_menu_entries()` list, same grayed-out and checked items,
  built by `menus.add_entries`). The two "near" tests each exist in one mode only, so they never compete.
  Entries are `modes.MenuEntry` tuples (text, slot, enabled, checked). While the pointer is within the load line
  distance the load line gets a soft glow: 8 stacked translucent lines of the same blue under it, 10 down to 3
  screen pixels wide, reaching `LOAD_LINE_GLOW_REACH` (2 line widths) beyond each edge (`LOAD_LINE_GLOW_*` in
  `style.py`; `LoadLineTool.update_near`, `OverlayRenderer.redraw(load_line_highlighted=)`). Visibility is saved in the
  files. There is deliberately **no command to remove the axes** (to start over, re-import the image).

## Axes model (tilted scans)
- The scan may be tilted, so the axes are a **rectangle that may be rotated**; the axes are always
  exactly at 90 degrees (no parallelogram/skew). Page curvature is not modeled.
- `AxisCalibration` (Qt-free) stores, all in **image pixels** (scene coordinates: 1 unit = 1 pixel
  of the image as loaded, x right, y down, pixel i spans i..i+1; never screen pixels, never
  dependent on zoom or window): origin `ox, oy`; `angle` (degrees, X axis direction,
  counterclockwise as seen on screen, 0 = right, so a scan whose X axis climbs to the right is
  positive); `x_len` (> 0, origin to X reference point); `y_len` (signed, origin to Y reference
  point along the Y axis = X axis turned 90 degrees counterclockwise; negative = other side);
  and the data values `x0, y0` (at the origin), `x1` (at the X point), `y1` (at the Y point).
- All later calculations go through `to_image(volts, ma)` and `to_data(px, py)` (plus `corners`,
  `data_range`, `contains`). Load line and power curve are stored in data units and follow the
  calibration. Clipping to the plot is done with a polygon of the four corners, and in data units
  where the visible part of a line is needed.
- Image orientation: images are read with EXIF auto-rotation on (`read_image_file`), so the pixel
  grid is the oriented image. Undecided whether to use the raw pixel grid instead.

## Editing the axes (Template mode only, never in Load Line mode)
- "On" an axis point = within the radius of the blue circle shown there (`NEAR_RADIUS` = `MARKER_SIZE` / 2
  = 24.5 screen pixels, so it does not depend on the zoom; `AxisTool._point_at`, `nearest_axis_point`). In Template mode, while the pointer is near one (`MainWindow._on_hover` ->
  `AxisTool.update_near` -> `set_near`), its blue circle with cross-hairs is shown and the axes are
  drawn even if hidden (`OverlayRenderer` `axes_forced`; the document is not changed). It goes when the pointer
  leaves the point or the view (not while the context menu is open), and when Select new starts.
  Right click on an axis point (origin, X axis reference point, Y axis reference point; nearest wins) offers only "Edit <point>" and "Select new <point>" (the names are `AXIS_POINT_NAMES`).
  No dragging of points. (A nudge-by-steps design, with arrow-button popups, was tried and removed
  as awkward to use.)
- Edit: the same popup as when defining the point, filled in with the current values (no zoom).
  Same rule as defining: a reference value must differ from the origin's value.
- Select new <point> (`AxisTool.select_new_axis_point`): behaves like defining the point.
  The view zooms in on the point (`AUTO_ZOOM`) and the point's circle/cross-hairs are hidden (also
  the hover ones); the picking cursor is on (`SelectNewTool` is the active tool), the next click is the new
  position, Esc cancels (keeps the zoom). The warning text (`SELECT_NEW_WARNINGS`, one per point) is in
  the message area at the bottom of the window (no popups; also appended to the "moved" message). A
  click then brings up the Edit popup (`AxisTool.ask_point_values`, filled in with the current values) with
  a marker at the new position; the move and the values are accepted or rejected **together** (Cancel or
  invalid values reject the whole move). No popup if the position did not change ("No change."), or when
  the point moved is the origin and it was defined as (0, 0). The view zooms back out to fit afterwards.
  - X point: free click, it sets the tilt (`with_x_end_at`: angle and `x_len` follow, the Y axis turns
    with it keeping `y_len`). While hovering, a guide shows where the Y point will be: a line through
    the origin at right angles to the new X axis, and a line across it, parallel to the X axis, at the
    Y point's new position (`SelectNewTool.hover`, same look as the define-axes snap guide).
  - Y point: mirror image (`with_y_end_at`: Y direction, so the angle, and `y_len` follow, the X axis
    turns with it keeping `x_len` and its side); the guide shows where the X point will go.
  - Origin: the whole rectangle moves (angle and lengths stay); no guide.
  - Over a spot that would put a point off the image, or make the X/Y axis shorter than
    `MIN_AXIS_FRACTION`, the cursor is the "not allowed" pointer and a click shows a message and does
    nothing.

## File formats (JSON, image not embedded)
- A load line must show on the graph: `LoadLine.is_visible(axes)` (a visible part at least `MIN_VISIBLE_PIXELS` long whose middle
  is strictly inside the plot, so not along an edge or touching a corner). The draw popups refuse such a line through
  `ask_numbers(check=)` (`LoadLineTool._off_graph_problem`), and `validate_document` reports a loaded one as
  "the load line is completely off the graph" (so the app never has to draw an invisible line).
- A load line graph (`.pcg`) is never saved without a DC load line: Save and Save As stay available, but `mode.save_problem()`
  (Load Line mode: `NO_LOAD_LINE_TO_SAVE`, a `SaveProblem(reason, hint)`) makes the window show a "Cannot save" popup first
  and write nothing. Any change in Load Line mode (including show / hide) counts, so closing, quitting or opening another
  file asks "... has been modified, but can't be saved without a DC load line. Discard your changes?" (Discard / Cancel
  only); an unmodified graph closes without a question. Template files can't be edited after they are opened (to
  change a template, define a new one from the image).
- Axes are required: `validate_document` rejects a template or `.pcg` with no / null `axes` ("the file has no axis
  definitions"), so Load Line mode is never entered without axes (`LoadLineMode.__init__` asserts it, and the mode has no
  "no axes" branches). A template without axes can't be saved (Save and Save As are grayed out).
- Files are written as standard indented JSON (`json.dump(..., indent=2)` plus a final newline), not in the project's
  own code layout style; the reader ignores whitespace, so older single-line files still load.
- Required: `format`, `version`, `image_path`, `image_sha256`, `axes`. Everything else defaults to the
  fresh `Document()` value when missing: `max_power`, `max_voltage`, `max_current` (null = not defined, else an object:
  the value as `watts` / `plate_V` / `plate_mA`, plus optional `visibility` and `label`, see "Display data");
  `.pcg` also `template_path`, `data_label` (a label display), `load_line` (`{kind, ra_kohm, b_plus_v}` or
  `{kind, current_ma}`, plus optional `label`, an optional `operating_point_plate_V` (a number), and optional
  `grid_tangents` (a list of `{grid_V, plate_V, slope_mA_per_V}`, all required) with `grid_labels_shown`; see "Grid tangents").
- `axes` is an object with exactly the `AXIS_FIELDS` (`ox, oy, angle, x_len, y_len, x0, y0, x1, y1`) and the optional
  `visible` (true / false), `x_title` and `y_title` (placements). Files from before the tilt-aware axes (`x1_px`,
  `y1_px`) fail validation as invalid; they are deliberately not repaired.
- Unrecognized fields are ignored, **except** anything image-like (embedded image data) is
  invalid. The image is loaded only from the stored path and checked against its SHA-256.
- Problems are reported in detail (missing data, wrong types, wrong file kind, load line without
  axes, an operating point or grid tangent that is not on its load line).

## Input behavior (native feel on macOS, Linux, Windows)
- Wheel / trackpad swipe: scroll. Shift+wheel: horizontal. Ctrl+wheel (Cmd on macOS) and
  trackpad pinch: zoom, limited to 1/4 to 10 times the baseline size. Arrow keys / Page keys
  scroll. Pan by grabbing only with Space+drag; dragging without Space does not pan.
- A plain click picks points while a multi-step operation (defining axes) asks for them. More
  point definitions are expected later, so keep that code general.
- Defining axes animates the view (about 1 s each, `AUTO_ZOOM` = 5x the fit size; 6x was judged
  too tight, 4x was the earlier try) to where the next point is expected: the image's bottom left corner flush with the
  window's for the origin; right edge flush, level with the origin, for the X point; top edge
  flush, above the origin, for the Y point (`anchored_center`; this does not follow the tilt, on
  purpose). Esc keeps the current zoom/pan;
  finishing zooms back to fit the image. Wheel, Space+drag or zoom commands interrupt it; clicks
  during it are ignored. Each picked point is shown as a circle with full-diameter cross-hairs
  (children of the circle, so they share its lifetime).
- The X point is used as clicked (it sets the tilt). The Y point **snaps** onto the line through
  the origin at right angles to the X axis: after the X point, a thin guide line (image-sized,
  marker color) is drawn along that line and a line across it, parallel to the X axis and also
  image-sized, follows the pointer at the snapped position (`DefineAxesTool._start_snap_guide`,
  `hover`); a click is projected onto the guide, the marker and popup go to the snapped
  point, and `y_len` is the signed distance along it. Both lines are temp items (removed with the
  markers).
- Minimum axis length: `MIN_AXIS_FRACTION` = 20% of the image width (X) or height (Y). The cursor
  cannot be stopped, so over a too-short spot the picking cursor becomes the "not allowed" pointer
  (`GraphView.set_blocked`), and a click shows `AXIS_TOO_SHORT` and picks nothing. The limit is
  applied only when defining, not when loading files.
- The window always opens 4:3, as tall as the main screen's usable area allows
  (`default_window_size`), centered. Its size and position are deliberately not saved.
- Point-picking uses a custom crosshair cursor (thin dark line with a light edge), `PICK_CURSOR_SIZE`
  (127, odd) screen pixels across on every platform (browsers refuse custom cursors above 128; no
  platform limit was found for Qt, so this is the conservative choice). The picked-point circle (with
  full-diameter cross-hairs, ignoring view transformations) is `MARKER_SIZE` (49, odd) at any zoom; nothing about the size depends on the image,
  font or window. The value popups
  are placed above and to the right of the picked point, clear of its marker (`popup_position`: flips left/below when there is no room).
- Hover inside the plot rectangle (`AxisCalibration.contains`) shows a fixed-decimals "V / I" tooltip.
- Help menu: About, Mouse, Keyboard (two-column tables, Esc closes, text matches the platform
  running).

## Drawing details
- The electrical limits (power curve, voltage and current lines) and load line are clipped to the (possibly tilted) plot rectangle; their labels
  are not clipped but kept on the image. Axis ticks point away from the plot, perpendicular to
  each axis; tick labels stay upright; the X and Y titles are rotated to run along their axes. Load line labels: `Rp = {} kΩ` and
  `Ip = {} mA`. Load line width 2 px, bright blue; axes use cosmetic pens.

## Display data (`pcg/display.py`, Qt-free)
- How things are shown is stored with the thing it belongs to, never in separate flags on the document, so invalid
  combinations (a label shown without its element) cannot be represented.
- `Placement(dx, dy, background)`: a label's offset (image pixels) from where it would go by default, so a moved label
  follows its element when the element changes; (0, 0) = not moved. `Background` is opaque / translucent / transparent
  (default transparent, which is how labels look today).
- `Visibility` (SHOWN / LABEL_HIDDEN / HIDDEN) is the three states of an element with a label: both shown, element
  alone, both hidden. `ElementDisplay(visibility, label: Placement)` goes with each defined limit
  (`DefinedLimit(value, display)`; `Document.limits` maps `ElectricalLimit.key` to it; an undefined limit is simply
  absent). Hiding an element hides its label too; showing it brings both back.
- `LabelDisplay(shown, placement)` is for a label of something that is always shown: `LoadLine.label` (the Rp / Ip
  text, belongs to the load line) and `Document.data_label` (the graph data label: today the operating point's `Vp` / `Ip`
  values, later data from other elements; it belongs to the graph, so it is saved in `.pcg` files only and keeps its
  place whatever happens to the operating point). The data itself stays with its element (`LoadLine.operating_point_plate_V`).
  Planned: Graph menu item "Show graph data" brings it back after it is hidden.
- Axes: `AxisCalibration.visible` (axes with ticks and tick values are one unit) and the two title placements
  `x_title`, `y_title`. `Document.axes_hidden()` says axes exist but are hidden.
- Saved forms: `Placement` = `{dx, dy, background}`; `ElementDisplay` = `{visibility, label: Placement}`; `LabelDisplay`
  = `{shown, dx, dy, background}`. Anything left out takes the default; wrong types are validation errors.
- Drawing (`OverlayRenderer._overlay_label(text, color, position, placement)`): the label goes where `position` (the
  default place) says plus the placement's offset, clamped to the image; a non-transparent background is a rectangle
  (`LABEL_BACKGROUND_COLORS`, `LABEL_BACKGROUND_PAD`) that is a child of the text item, stacked behind it, so it moves
  and turns with the text. A label whose `Visibility` / `shown` says hidden is not drawn. The axis titles use their
  placements the same way; the tick values have no placement. Labels scale with the image (font size from the image).
- Graph data label: `graph_data.graph_data_text(doc, operating_preview)` builds its text (None = nothing to show, so no
  label); its default place is the upper right corner of the image (`OverlayRenderer._draw_data_label`). While the
  operating point is being chosen the preview's values are shown. Extend the text there when other data is added.
- Graph > "Change all labels background" is a submenu (Opaque / Translucent / Transparent; `MenuEntry.items`, `slot` is
  None for such an entry, `add_entries` makes the submenu) and is in the general right-click menu too; it is present when
  axes exist. `Document.set_label_backgrounds` changes every placement; no change = a status message, no edit.
- Right-click menus, first match wins (`ImageMode.context_menu_entries`): a label (`OverlayRenderer.label_at`, which
  uses the `LabelRef` recorded for each label drawn) > an element of the mode (Template: an axis point; Load Line: the
  load line and operating dot) > a limit curve / line (`limit_geometry.nearest_limit`, `NEAR_LIMIT_PIXELS`) > the general
  menu (= Graph menu). No menu while picking. Axis lines have no menu of their own (the general menu has Show axes).
  - Label menu: "Hide label" (not for the axis titles, which are shown with the axes) and the submenu "Label
    background" (Opaque / Translucent / Transparent, current one checked). Commands `set_label_shown`,
    `toggle_label_shown`, `set_label_background`; `labels.py` (Qt-free) reads and changes any label's display data by
    `LabelRef` (`LabelKind` LIMIT / LOAD_LINE / DATA / X_TITLE / Y_TITLE) so the modes need no per-kind code.
  - Limit menu: "Hide <limit>", checkable "Show <limit> label", "Remove <limit>". Load line menu: "Set operating point",
    "Remove operating point" (on the dot), checkable "Show load line label", "Delete DC load line".
  - "Show graph data" (checkable, Graph menu and general menu, Load Line mode only) brings back the graph data label;
    grayed out when there is no data to show. The bring-back items are the only way to show a hidden label again.
- Moving a label: press and hold the left button on it (`LabelDrag` in `label_drag.py`, `HOLD_MS` = 350), then drag.
  States IDLE > PENDING (button down; moving more than `QApplication.startDragDistance()` or releasing cancels it) >
  ARMED (dashed `MARKER_COLOR` outline, four-arrow pointer via `GraphView.set_moving_label`) > DRAGGING (the item
  moves live, kept on the image). Release stores the new offset from the label's unmoved position
  (`OverlayRenderer.label_geometry`) with `labels.set_placement` and commits "<Label> moved."; a release without a
  move changes nothing. Esc (checked before the mode's Esc), focus loss, closing / opening a file cancel. Only when
  `mode.can_edit_labels()` (image shown, not picking), not while the view animates or Space-panning. The right-click
  menu is ignored while a drag is active. `GraphView` forwards the left button events through `view.label_drag`.

## Operating point (Load Line mode)
- `Document.load_line` is a `LoadLine` (`pcg/load_line_model.py`, Qt-free); its optional `operating_point_plate_V` is
  the plate voltage of the operating point (a plain number, None = no point; the user sees "Operating point"). Principle:
  no redundant data, so the plate voltage alone places a point on the line and the current is computed
  (`LoadLine.current_at(plate_V)`); there is no point type with a (V, mA) pair. One per load line, so deleting the line
  deletes the point and a new pick replaces the old one. The point is always on the line (snapped to the part inside the
  plot rectangle) and saved only in `.pcg` files, inside `load_line`; a saved point that is off the line
  (`LoadLine.spans(plate_V)`: a resistor line from 0 V to B+, a constant current line anywhere) is a validation error.
  `LoadLine` holds the calculations (`data_ends`, `visible_part`, `volts_at_fraction`, `volts_at_ma`, `current_at`,
  `spans`, and the texts `text` / `corner_text` / `values` for a plate voltage); later features (cathode resistor, gm,
  power) should build on `LoadLine`.
- Choosing (all in the Load Line menu, items grayed out when not applicable): "Select operating point" (standard cross-hair
  pointer `Qt.CrossCursor`, a preview dot follows the pointer snapped to the line, click accepts, Esc cancels, no
  right-click menu meanwhile); "Set operating point by current..." (popup for mA only, limited to the visible part of the line,
  resistor lines only; there is deliberately no entry by plate voltage); "Remove operating point"; and "Set operating point" in
  the right-click menu on the line. Snapping uses `segment_fraction` along the visible segment, so it works in any space.
- Drawing: a dot in the load line's color, `OPERATING_DOT_DIAMETER` (3 line widths) screen pixels, `Z_OPERATING_POINT`
  (`OverlayRenderer._draw_operating_point`, `redraw(operating_preview=)`; while the load line is highlighted the dot gets a white ring, `OPERATING_DOT_RING_*`). The readout `Vp = ... V   Ip = ... mA` is the graph data label (see "Display data"); the same text
  with the preview while picking. Hovering within `OPERATING_HIT_PIXELS` of the dot shows the tooltip `Operating point: ...`.

## Grid tangents (Load Line mode)
- Nomenclature (user's): "grid tangent" is the feature everywhere (menus, messages, file keys, code); the electrical
  quantity stays "grid voltage" (popup field "Grid voltage (V):", `grid_V`, "the grid voltage curve" on the image).
- How it works (menu wording is the user's): Load Line > "Mark grid tangents..." (a load line
  exists) becomes "Done marking grid tangents" while marking, plus "Cancel marking grid tangents". A panel inside the
  main window (top right of the view, "Load line grid tangent selection", Cancel / Done buttons that take no
  keyboard focus (the buttons and the panel have the view as focus proxy, and the view takes focus at the start of every session, after the grid-voltage popup and after each panel button: `GraphView.focus_view`); a child (`GraphView.viewport_point` uses the float `viewportTransform`, not `mapFromScene`: half-pixel gauge steps must not round away; `GridPanel.place` invalidates the nested layouts first) of the view itself, NOT of its viewport: Qt scrolls the viewport's children along with the
  picture, which took the panel out of sight) is shown meanwhile. The panel is a table: columns Slide | Turn, rows Panel (step buttons), Keys, Mouse ("click or drag" | "hold Space, scroll"); a line above the buttons says what keeps the gauge from being accepted; buttons Cancel, Done and Accept (default); Look: marker-blue frame and title band, system
  buttons (a stylesheet on a button flattens it; Done is `setDefault`, so the system highlights it); its height comes from `layout.totalHeightForWidth` (adjustSize cut the text off). Marking does not zoom or move the view (the user zooms with the View commands as
  they like; a toggle or other aid for seeing the labels while zoomed in is still open); the pointer is the standard
  arrow (`set_picking(arrow_cursor=True)`) and the tangent gauge follows it (see "Tangent gauge" below; `mode.grid_gauge()`, `redraw(gauge=)`; it stays when the pointer leaves and goes when the session ends); each accept (Enter / Accept; not possible until the gauge was turned for that point) opens a popup up and to the right of the point (empty box for the first two points,
  then the last step is pre-filled; buttons OK, "Done selecting grid tangents", Cancel); picks go left to right and
  at least one tick width apart; Ctrl/Cmd + Enter / Done keeps, Esc / Cancel discards the
  session's points (a new session replaces the old points). The operating dot is hidden and the
  grid labels are forced on while marking; the labels are hidden (flag False) when marking ends. While marking (or
  moving / adding a point) only View, Help, Done / Cancel and Quit work (Quit cancels first); the right-click menu is off.
  Afterwards: right-click a tick = "Move this grid tangent" (a one-click session with the gauge starting at the stored
  tangent; the line has to be turned again; stays between its neighbours; same voltage) and "Remove this grid tangent"; right-click the load line = "Mark grid tangents..." while
  there are no grid tangents, else "Add grid tangent here" (a one-click session: the gauge starts at the clicked place, the line has to be turned, and after the click the popup appears, empty, showing the allowed range; Esc cancels); a tick and the operating dot in reach together give one combined menu (operating items, separator, tick
  items); Load Line > "Remove grid tangents". No editing of a voltage: remove and add the point again.
- Data: `LoadLine.grid_tangents: list[GridTangent]` (`grid_V`, `plate_V`, `slope_mA_per_V`: all three required and
  finite; the slope of the plate curve at that point of the load line, in data units; the current is computed from the
  line, never stored; a plain grid voltage point without a slope is not allowed) ordered by increasing plate voltage, and
  `grid_labels_shown` (default False). Saved in `load_line` as `grid_tangents` / `grid_labels_shown` only when there are
  points. They are valid for that line only, so they go with it (no warning). Validation: every point on the line
  (`spans`), plate voltages strictly increase, grid voltages strictly decrease (`grid_rules.order_problem`); the minimum
  screen spacing is not checked when reading a file.
- Rule (`grid_rules`, Qt-free): going right along a load line the grid voltage falls, so grid voltages strictly decrease
  as plate voltages increase; `allowed_range` / `grid_problem` (text like "Must be between -2 V and -4 V.") /
  `same_place` / `suggested_grid_V` / `with_point`. `skip` leaves out the point being moved.
- Drawing (`OverlayRenderer._draw_grid_tangents`, `redraw(operating_hidden=, grid_labels_forced=)`): a tick across the line,
  `GRID_TICK_LENGTH` (1.5 x the operating dot) screen pixels, `Z_GRID_TICK`, the same size at any zoom
  (`ItemIgnoresTransformations`). A label (value only, `{:g}`, `GRID_LABEL_PIXELS` = 20 screen px, load line color,
  transparent, not movable, not hit-tested, not a `LabelRef`) past the tick's upper end, along the tick but tilted at
  most `MAX_LABEL_TILT` (67.5 degrees; a constant current line gets north-northeast text); `grid_geometry` (Qt-free)
  does the directions. Menu: "Show grid tangent labels" (checkable; Load Line menu and the load line's right-click menu,
  present only when there are grid tangents) and "Remove grid tangents".
- Tangent gauge (user's name for it): while a grid tangent is picked (marking, moving or adding) a long thin line in
  orange (`GAUGE_COLOR`, as wide as the load line, with a pale translucent band `GAUGE_HALO_*` under it as a separate
  item so it shows on black curves; `GAUGE_FRACTION` = 40% of the view's shorter side, at least `GAUGE_LEAST`; a
  `GAUGE_GAP` gap in the middle) is drawn through the place where the crossing would go (the center, "the pin"); the user
  slides it along the load line and turns it to lie along the plate curve. Controls (user's choices): a mouse press on the
  view puts the pin at the nearest point of the load line and dragging slides it (`GraphView.clicked` / `dragged` ->
  `mode.on_click / on_drag` -> `GridTool.pin`); Space + scroll turns the line about the pin (`GraphView.wheelEvent`
  while `_space_down`, `WHEEL_DEGREES` = 0.25 per notch, trackpad momentum ignored; Space + drag still pans); the arrow
  keys (left / right slide, up / down turn) and the panel's step buttons (held down they repeat) move it in steps of
  `STEP_PIXELS` = 0.5 screen pixels (a turn step moves the line's ends that far, `gauge_geometry.end_step`), Shift =
  `FAST` (10) times; `GraphView.keyPressEvent` takes the arrows only while a grid tangent is picked. Plain pointer
  movement does nothing. There are no modes, no Tab / right-click / Ctrl-Cmd mouse behavior (tried and dropped), no
  rotate gesture. ACCEPT: Enter or the panel's Accept button (`GridTool.accept`; a click does not accept); DONE
  (marking): Ctrl/Cmd + Enter or the Done button (`handle_enter(finish=True)`); Esc cancels.
  `GridTool.problem()` says why the gauge can't be accepted ((text, is_hint) or None): not to the right of the last
  tangent / too close / same place / between neighbours (moving) in red, and "Turn the line to follow the curve first."
  (`TURN_FIRST`, a hint in orange) until the angle was adjusted for this point (`_adjusted`); the panel writes it above
  its buttons and disables Accept (`GridPanel.set_problem`), and accepting anyway shows the text in the status line.
  The angle left by the previous crossing is carried over only as the starting position (the first starts at right
  angles to the load line). In a marking session the next pin starts a rough guess to the right (`_next_center`):
  `FIRST_GUESS` = 5% along the visible line for the first, `FIRST_GAP` = 7.5% of the line right of the first for the
  second, then `GAP_GROWTH` = 1.15 times the last gap, never nearer than `MIN_GAP_PIXELS`, never beyond the right end.
  Moving a crossing: the gauge starts at its stored tangent and has to be turned again. `gauge_geometry` (Qt-free): the
  angle `theta` is the picture angle in (-90, 90]; `slope_of / theta_of` convert with the axis calibration (tilted
  and unequally scaled axes), and the gauge is kept within `GAUGE_LIMIT` = 89 degrees of the volts axis (a plate curve
  is never vertical). No readout of the angle (the user asked for none).
- Code: `GridTool` (`grid_tool.py`, owned by `LoadLineMode.grid_tool`) has the states IDLE / MARKING / MOVING / ADDING
  (`active` = any session, and so is `busy`; ADDING is the one-click session of "Add grid tangent here", started by `start_add(here)`; the mode's `menu_state()` is then the busy one, `_menu_blocked()` and `can_save_as()`
  say no, clicks go to `GridTool.on_click`; operating dot hidden, labels forced via
  `mode.operating_hidden()` / `mode.grid_labels_forced()` into `redraw`). Esc (`handle_escape`) and Enter (`handle_enter`,
  from `MainWindow.keyPressEvent`) end a session; `reset()` (scene cleared, mode left, window closing) drops it quietly,
  restoring the earlier points. The popup is `dialogs.ask_numbers_or_extra` (`ask_numbers` is a wrapper) with the extra
  button "Done selecting grid tangents"; screen spacing is checked in viewport pixels (`GRID_TICK_LENGTH`), same-place
  with `grid_rules.same_place`. `MenuState.busy` makes `AppMenus._set_busy` gray out File (except Quit), Open Recent and
  the Graph menu. `GridPanel` is a child of the view (`GraphView.resized` repositions it); it is shown only while marking.
- Moving or adding one grid tangent also shows the panel (`GridPanel.show_panel(count, kind)`, kinds `MARK` / `ADD` / `MOVE`): its own title and help text, the same Slide | Turn table, only Cancel and Accept (no Done, no point count).
- Planned (delivery 2): draw each grid tangent as a 40 px segment through its crossing along the stored slope (labels past
  the upper end, right-click hit test along the segment); today it is still the short tick across the line.

## Ideas discussed, not done (ask before starting)
- Behave like a normal app when run from source: set application name/display name/version,
  icon, runtime macOS menu-bar name fix, open files from the command line and `QFileOpenEvent`,
  Windows AppUserModelID, Linux `.desktop` file, py2app alias build for macOS.
- Remaining lint nit: long lines.
