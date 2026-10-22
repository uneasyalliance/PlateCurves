# Plate Curve Grapher

Native desktop GUI (Python + PySide6), one file: `plate_curve_grapher.py` (~2,550 lines).
The user imports an image of an electronic device's characteristic graph, calibrates its axes
(X = "Plate Volts", Y = "Plate milliamps"), overlays a translucent light-gray max power
dissipation curve, draws a DC load line (resistor-loaded or constant-current), and saves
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
- After a change: `python -m py_compile plate_curve_grapher.py`, `ruff check`, and run the app.
  (The original sessions had no PySide6 in the sandbox, so the GUI was never run there; use a
  stubbed-Qt harness for logic if PySide6 is unavailable.)

## Code style
- Calls to the app's own functions with **more than one parameter** pass arguments by name.
  Single-parameter calls stay positional, except `message=` for `_cancel_define_axes()` and
  `_commit()`. Qt/library calls stay positional.
- Use `X | None` annotations, not `Optional`. Two blank lines between top-level definitions.
- Shortcut strings live in `SC_*` constants; Help text is built from them.

## Structure (top to bottom)
`State` enum -> `FileKind` table (IMAGE_FILE, TEMPLATE_FILE, GRAPH_FILE, OPEN_KINDS, SAVED_KINDS,
`kind_for_path`) -> `axis_directions` / `AxisCalibration` (image pixel <-> data) -> `Document` (Qt-free dataclass with
`to_dict(kind)` / `from_dict(data, kind, path)`) -> helpers (`validate_document`, ticks,
`clip_segment`, `ask_numbers`) -> help rows (`mouse_help_rows`, `keyboard_help_rows`) ->
`GraphView` (input handling) -> `MainWindow` -> `main()`.

## States and menus
- States: `EMPTY`, `TEMPLATE_EDIT` (a graphic file opened), `LOAD_LINE_EDIT` (template or `.pcg`
  opened, or a load line being drawn). `Document.modified` drives the "(modified)" title suffix.
- Menus are really added to / removed from the menu bar per state in `_refresh_menubar`
  (hiding top-level menus is unreliable): File always; Template only in TemplateEdit; Load Line
  in TemplateEdit and LoadLineEdit; View when a file is open; Help always. Submenus use a
  disabled stand-in item to gray out reliably.
- Draw DC Load Line from a modified template first offers to save it; afterwards the document is
  "(Untitled load line graph)". No route back to template editing. A changed freshly imported
  image shows "(Untitled template)". Save writes silently once the file has a name; Save As
  warns before replacing an existing file. Closing or quitting with unsaved changes asks first.
- Right click anywhere on the image: show/hide axes and power curve (both edit states);
  in TemplateEdit only: define axes (when there are none), edit/nudge the axes (below), and
  graph/remove the max power curve. Visibility is saved in the files. There is deliberately **no
  command to remove the axes** (to start over, re-import the image).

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

## Editing the axes (TemplateEdit only, never in LoadLineEdit)
- "Near" an axis point = within `NEAR_FRACTION` (10%) of the image width horizontally and height
  vertically. In TemplateEdit, while the pointer is near one (`_on_hover` -> `_set_near`), its blue
  circle with cross-hairs is shown and the axes are drawn even if hidden (`redraw_overlays` draws
  them when `axes_visible` or near a point; the document is not changed). It goes when the pointer
  leaves the point or the view (not while the context menu is open), and when adjusting starts.
  Right click near an axis point (origin, X axis reference point, Y axis reference point; nearest wins,
  `nearest_axis_point`) offers "Edit <point>" and "Select new <point>" (the names are `AXIS_POINT_NAMES`).
  No dragging of points. (A nudge-by-steps design, with arrow-button popups, was tried and removed
  as awkward to use.)
- Edit: the same popup as when defining the point, filled in with the current values (no zoom).
  Same rule as defining: a reference value must differ from the origin's value.
- Select new <point> (menu item; code names still say "adjust"): behaves like defining the point.
  The view zooms in on the point (`AUTO_ZOOM`) and the point's circle/cross-hairs are hidden (also
  the hover ones); the picking cursor is on (`_pick_step = ADJUST_STEP`), the next click is the new
  position, Esc cancels (keeps the zoom). The warning text (`ADJUST_WARNINGS`, one per point) is in
  the message area at the bottom of the window (no popups; also appended to the "moved" message). A
  click commits at once and the view zooms back out to fit; no value popup (use Edit for values).
  The data values never change.
  - X point: free click, it sets the tilt (`with_x_end_at`: angle and `x_len` follow, the Y axis turns
    with it keeping `y_len`). While hovering, a guide shows where the Y point will be: a line through
    the origin at right angles to the new X axis, and a line across it, parallel to the X axis, at the
    Y point's new position (`_on_adjust_hover`, same look as the define-axes snap guide).
  - Y point: mirror image (`with_y_end_at`: Y direction, so the angle, and `y_len` follow, the X axis
    turns with it keeping `x_len` and its side); the guide shows where the X point will go.
  - Origin: the whole rectangle moves (angle and lengths stay); no guide.
  - Over a spot that would put a point off the image, or make the X/Y axis shorter than
    `MIN_AXIS_FRACTION`, the cursor is the "not allowed" pointer and a click shows a message and does
    nothing.

## File formats (JSON, image not embedded)
- Required: `format`, `version`, `image_path`, `image_sha256`. Everything else defaults to the
  fresh `Document()` value when missing: `axes`, `axes_visible`, `max_power_watts`,
  `power_visible`; `.pcg` also `template_path`, `load_line`.
- `axes` is null or an object with exactly the `AXIS_FIELDS` (`ox, oy, angle, x_len, y_len, x0, y0,
  x1, y1`). Files from before the tilt-aware axes (`x1_px`, `y1_px`) fail validation as invalid;
  they are deliberately not repaired.
- Unrecognized fields are ignored, **except** anything image-like (embedded image data) is
  invalid. The image is loaded only from the stored path and checked against its SHA-256.
- Problems are reported in detail (missing data, wrong types, wrong file kind, load line without
  axes).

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
  image-sized, follows the pointer at the snapped position (`_start_snap_guide`,
  `_on_pick_hover`); a click is projected onto the guide, the marker and popup go to the snapped
  point, and `y_len` is the signed distance along it. Both lines are temp items (removed with the
  markers).
- Minimum axis length: `MIN_AXIS_FRACTION` = 20% of the image width (X) or height (Y). The cursor
  cannot be stopped, so over a too-short spot the picking cursor becomes the "not allowed" pointer
  (`GraphView.set_blocked`), and a click shows `AXIS_TOO_SHORT` and picks nothing. The limit is
  applied only when defining, not when loading files.
- The window always opens 4:3, as tall as the main screen's usable area allows
  (`default_window_size`), centered. Its size and position are deliberately not saved.
- Point-picking uses a custom crosshair cursor (thin dark line with a light edge). It and the
  picked-point circle (with full-diameter cross-hairs, ignoring view transformations) are both
  `MARKER_SIZE` screen pixels (49, odd) at any zoom; nothing about the size depends on the image,
  font or window. The value popups
  are placed above and to the right of the picked point, clear of its marker (`popup_position`: flips left/below when there is no room).
- Hover inside the plot rectangle (`AxisCalibration.contains`) shows a fixed-decimals "V / I" tooltip.
- Help menu: About, Mouse, Keyboard (two-column tables, Esc closes, text matches the platform
  running).

## Drawing details
- Max power curve and load line are clipped to the (possibly tilted) plot rectangle; their labels
  are not clipped but kept on the image. Axis ticks point away from the plot, perpendicular to
  each axis; tick labels stay upright; the X and Y titles are rotated to run along their axes. Load line labels: `Rp = {} kΩ` and
  `Ip = {} mA`. Load line width 2 px, bright blue; axes use cosmetic pens.

## Ideas discussed, not done (ask before starting)
- Behave like a normal app when run from source: set application name/display name/version,
  icon, runtime macOS menu-bar name fix, open files from the command line and `QFileOpenEvent`,
  Windows AppUserModelID, Linux `.desktop` file, py2app alias build for macOS.
- Remaining lint nits: long lines, nested `if`s in `validate_document`.
