# Plate Curve Grapher

Native desktop GUI (Python + PySide6), one file: `plate_curve_grapher.py` (~1,850 lines).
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
`kind_for_path`) -> `AxisCalibration` (pixel <-> data) -> `Document` (Qt-free dataclass with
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
  define/remove axes and power curve (TemplateEdit only). Visibility is saved in the files.

## File formats (JSON, image not embedded)
- Required: `format`, `version`, `image_path`, `image_sha256`. Everything else defaults to the
  fresh `Document()` value when missing: `axes`, `axes_visible`, `max_power_watts`,
  `power_visible`; `.pcg` also `template_path`, `load_line`.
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
  flush, above the origin, for the Y point (`anchored_center`). Esc keeps the current zoom/pan;
  finishing zooms back to fit the image. Wheel, Space+drag or zoom commands interrupt it; clicks
  during it are ignored. Each picked point is shown as a circle with full-diameter cross-hairs
  (children of the circle, so they share its lifetime).
- The window always opens 4:3, as tall as the main screen's usable area allows
  (`default_window_size`), centered. Its size and position are deliberately not saved.
- Point-picking uses a custom crosshair cursor (thin dark line with a light edge) drawn as big
  on the screen as a picked point's circle at the current zoom (`MARKER_RADIUS` x font size;
  limited to `CROSSHAIR_MIN`..`CROSSHAIR_MAX`), updated when the zoom changes. The value popups
  are placed above and to the right of the picked point, clear of its marker (`popup_position`: flips left/below when there is no room).
- Hover inside the axes rectangle shows a fixed-decimals "V / I" tooltip.
- Help menu: About, Mouse, Keyboard (two-column tables, Esc closes, text matches the platform
  running).

## Drawing details
- Max power curve and load line are clipped to the rectangle of the three axis-definition
  points; their labels are not clipped but kept on the image. Load line labels: `Rp = {} kΩ` and
  `Ip = {} mA`. Load line width 2 px, bright blue; axes use cosmetic pens.

## Ideas discussed, not done (ask before starting)
- Behave like a normal app when run from source: set application name/display name/version,
  icon, runtime macOS menu-bar name fix, open files from the command line and `QFileOpenEvent`,
  Windows AppUserModelID, Linux `.desktop` file, py2app alias build for macOS.
- Remaining lint nits: long lines, nested `if`s in `validate_document`.
