# File formats (JSON, image not embedded)
- A load line must show on the graph: `LoadLine.is_visible(axes)` (a visible part at least `MIN_VISIBLE_PIXELS` long
  whose middle is strictly inside the plot, so not along an edge or touching a corner). The draw popups refuse such a
  line through `ask_numbers(check=)` (`LoadLineTool._off_graph_problem`), and `validate_document` reports a loaded one
  as "the load line is completely off the graph".
- There are two saved kinds with the same content: a graph (`.pcg`, format `plate-curve-graph`) and a template
  (`.pcg_tmpl`, format `plate-graph-template`). Nothing is left out of a template (axes, limits, load line, grid
  tangents, operating point, `template_path`); a later version may filter what goes into one (for instance never an
  operating point), which would be one function applied when the template is written. They differ only in what
  opening them does (`FileKind.is_template`): a template starts an untitled graph (title "(Untitled)", Save asks for a
  `.pcg` name) and graphs saved from it get its path as `template_path`; a graph keeps its own name.
- File > Save / Save As write a `.pcg`; File > Save as Template... (`MainWindow.save_as_template`) asks for a
  `.pcg_tmpl` name and writes the whole document as a template without changing the document: it stays the graph it
  was (same title, same modified flag), and its `base_template` becomes the template. A graph needs no load line to be
  saved. Templates and graphs may be saved in any folder the user chooses (the dialog starts in the default folders below).
- Axes are required: `validate_document` rejects a file with no / null `axes` ("the file has no axis definitions"),
  and a graph without axes can't be saved (Save, Save As and Save as Template are grayed out). `GraphMode` itself works
  without axes (a freshly imported image has none).
- Default folders (`pcg/data_paths.py`, Qt-free): `data/images`, `data/templates` and `data/graphs` in the folder that
  holds `plate_curve_grapher.py` (`APP_DIR`; not the shell's current directory). `image_path` and `template_path` are
  written as the bare file name when the file is directly in its default folder, else as a full path. Reading: a full
  path is used as it is, a bare name is looked up in the default folder of its kind, and a relative path with a folder
  part (`scans/a.png`) is taken from `APP_DIR` (the program never writes one; it allows hand-edited files). In the
  program, `Document.image_path` and `base_template` are always full paths: `Document.to_dict` shortens
  (`stored_form`) and `from_dict` / `files._load_referenced_image` resolve (`resolve`). Old files with full paths load
  unchanged. The Open dialogs start in the default folder of the kind if it exists; a Save dialog with no file name
  yet starts in it, and makes it first. The recent files list keeps full paths.
- Files are written as standard indented JSON (`json.dump(..., indent=2)` plus a final newline), not in the project's
  own code layout style; the reader ignores whitespace.
- Required: `format`, `version`, `image_path`, `image_sha256`, `axes`. Everything else defaults to the
  fresh `Document()` value when missing: `max_power`, `max_voltage`, `max_current` (null = not defined, else an object:
  the value as `watts` / `plate_V` / `plate_mA`, plus optional `visibility` and `label`, see `docs/display_data.md`);
  `template_path`, `load_line` (`{kind, ra_kohm, b_plus_v}` with an optional `rk_kohm`, or
  `{kind, current_ma}`, plus optional `label`, an optional `operating_point_plate_V` (a number), and optional
  `grid_tangents` (a list of `{grid_V, plate_V, slope_mA_per_V}`, all required) with `grid_labels_shown`); the optional true / false `line_shown`, `operating_point_shown`, `grid_tangents_shown` and `interpolated_shown` (written only when false); `labels`
  (the user's own labels, written only when there are any: a list of `{text, x, y}` with the optional placement keys
  `dx, dy, background` and an optional `border` (true or false, written only when true); `text` non-empty, `x` and `y` finite numbers on the image; `FreeLabel`).
- `axes` is an object with exactly the `AXIS_FIELDS` (`ox, oy, angle, x_len, y_len, x0, y0, x1, y1`) and the optional
  `visible` (the axis lines and tick marks), `numbers_visible` (the tick numbers) and `titles_visible` (the axis titles),
  each true / false (default true), `x_title` and `y_title` (placements). A file without `numbers_visible` and
  `titles_visible` and with `visible` false is read as all three hidden (before the three settings, `visible` hid
  everything).
- Unrecognized fields are ignored, **except** anything image-like (embedded image data) is
  invalid. The image is loaded only from the stored path and checked against its SHA-256.
- Problems are reported in detail (missing data, wrong types, wrong file kind, load line without
  axes, an operating point or grid tangent that is not on its load line).
