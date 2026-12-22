# File formats (JSON, image not embedded)
- A load line must show on the graph: `LoadLine.is_visible(axes)` (a visible part at least `MIN_VISIBLE_PIXELS` long
  whose middle is strictly inside the plot, so not along an edge or touching a corner). The draw popups refuse such a
  line through `ask_numbers(check=)` (`LoadLineTool._off_graph_problem`), and `validate_document` reports a loaded one
  as "the load line is completely off the graph".
- There are two saved kinds with the same content: a graph (`.pcg`, format `plate-curve-graph`) and a template
  (`.pcg_tmpl`, format `plate-graph-template`). Nothing is left out of a template (axes, limits, load line, grid
  tangents, operating point); a later version may filter what goes into one (for instance never an
  operating point), which would be one function applied when the template is written. They differ only in what
  opening them does (`FileKind.is_template`): a template starts an untitled graph (title "(Untitled)", Save asks for a
  `.pcg` name); a graph keeps its own name. A graph does not remember the template it started from.
- File > Save / Save As write a `.pcg`; File > Save as Template... (`MainWindow.save_as_template`) asks for a
  `.pcg_tmpl` name and writes the whole document as a template without changing the document: it stays the graph it
  was (same title, same modified flag). A graph needs no load line to be
  saved. Templates and graphs may be saved in any folder the user chooses (the dialog starts in the default folders below).
- Axes are required: `validate_document` rejects a file with no / null `axes` ("the file has no axis definitions"),
  and a graph without axes can't be saved (Save, Save As and Save as Template are grayed out). `GraphMode` itself works
  without axes (a freshly imported image has none).
- Default folders (`pcg/core/data_paths.py`, Qt-free): `data/images`, `data/templates` and `data/graphs` in the folder that
  holds `plate_curve_grapher.py` (`APP_DIR`; not the shell's current directory). `image_path` is
  written as the bare file name when the file is directly in its default folder, else as a full path. Reading: a full
  path is used as it is, a bare name is looked up in the default folder of its kind, and a relative path with a folder
  part (`scans/a.png`) is taken from `APP_DIR` (the program never writes one; it allows hand-edited files). In the
  program, `Document.image_path` is always a full path: `Document.to_dict` shortens
  (`stored_form`) and `from_dict` / `files._load_referenced_image` resolve (`resolve`). Old files with full paths load
  unchanged. The Open dialogs start in the default folder of the kind if it exists; a Save dialog with no file name
  yet starts in it, and makes it first. The recent files list keeps full paths.
- Files are written as standard indented JSON (`json.dump(..., indent=2)` plus a final newline), not in the project's
  own code layout style; the reader ignores whitespace. A save writes `<name>.saving` next to the file first and then
  replaces the file with it in one step (`os.replace`, keeping an existing file's permissions), so a failed save leaves
  the old file as it was and no `.saving` file behind (`files.write_document`, RI#4).
- JSON has no Infinity or NaN: the writer refuses them (`allow_nan=False`, reported as a failed save) and the reader
  treats a file holding one as not JSON (`parse_constant`); validation also reports every non-finite number
  (`_field_problems` asks for finite numbers, RI#1).
- Naming: numbers carry their unit in the key (`_px` image pixels, `_deg`, `_V`, `_mA`, `_W`, `_kohm`); container keys
  (`axes`, `max_power`, `load_line`, `label`, `labels`) are plain. A true / false setting is `visible` or `<thing>_visible`,
  a setting with more than two values is `visibility`; no key is named `shown`. The Python fields of `AxisCalibration`,
  `FreeLabel` and `LoadLine` have the same names as their keys (no translation table),
  except for label adjustments: `LabelAdjustment.offset` is written as `dx_px` and `dy_px`, and a field that holds a
  `LabelAdjustment` is not a key: its contents are written as `label` (limits, AC and DC load lines:
  `label_adjustment`), as `x_title` / `y_title` (`x_title_adjustment` / `y_title_adjustment`), or as keys of the object
  that has it (`FreeLabel`). `LoadLine.label_visible` is written as `visible` inside its `label`. Only the enum member
  `LabeledElementVisibility.SHOWN` has the value `"shown"`, and the limits table maps its `key` (`power`) to
  its `file_key` (`max_power`) and `value_key`.
- Writing: enums (`visibility`, `background`, `kind`), numbers (also `dx_px`, `dy_px`) and strings are always
  written, lists only when they have items; `null` means no value set (not 0), `""` an empty string. True / false settings are written only when they
  differ from the default: the `*_visible` ones only when `false`, `border` only when `true`.
- A saved file holds no user-facing term (plate / anode, Eb, Ra...: `.claude/docs/terms.md`): the keys are the code names and
  `format` / `graph_type` values are fixed identifiers, so a file is the same whatever the terms are.
- No older formats are read: a file with other keys is reported as invalid.
- Required: `format`, `version`, `image_path`, `image_sha256`, `graph_type` (`triode_plate_curves` or
  `pentode_plate_curves`, chosen when the image is imported; `pcg/core/graph_type.py`), `axes`. A pentode graph also has
  `screen_grid_V` (a positive number, required); a triode graph has no such key (null is read as none; a number is an
  error). Everything else defaults to the
  fresh `Document()` value when missing: `grid_current_V` (the grid voltage where grid current starts, a number zero or
  below, written only when entered; missing or null = the default -1 V), `distortion_level` (the test level of the
  distortion estimate, `{side: "input"|"output", kind: "peak"|"rms", value}` with a value above zero, written only when
  set; missing or null = not set: no distortion estimate), `max_power`, `max_voltage`, `max_current` (null = not defined, else an object:
  the value as `value_W` / `value_V` / `value_mA`, plus `visibility` (`shown`, `label_hidden` or `hidden`) and
  `label`, see `.claude/docs/display_data.md`);
  `load_line` (`{kind, ra_kohm, b_plus_V, rk_kohm}` where `rk_kohm` is null without a cathode resistor, or
  `{kind, current_mA}`, plus `label`, `operating_point_plate_V` (a number, null when there is none; absent for a line with a
  cathode resistor, whose point is calculated, and rejected there if present and not null), `ac_load_line` (null when there is none, else `{rl_kohm (left out for "no load": Rac = Ra; not allowed with a constant current line), rk_bypassed (written only when false), visibility, label}`, and the AC line's own grid voltage tangents: `grid_tangents` (as below; only when there are some; on the AC line, in order), `grid_tangents_visible` and `grid_labels_visible` (only when false); it needs an
  operating point unless the line has a cathode resistor), and `grid_tangents` (a list
  of `{grid_V, plate_V, slope_mA_per_V}`, all required, left out when there are none)); the optional true / false `line_visible`,
  `operating_point_visible`, `grid_tangents_visible`, `interpolated_tangent_visible` and `grid_labels_visible`
  (written only when false); `labels`
  (the user's own labels, left out when there are none: a list of `{text, x_px, y_px}` with the label adjustment keys
  `dx_px, dy_px, background` and an optional `border` (true, written only when true); `text` non-empty, `x_px` and
  `y_px` finite numbers on the image; `FreeLabel`).
- `axes` is an object with exactly the `AXIS_FIELDS` (`origin_x_px, origin_y_px, angle_deg, x_len_px, y_len_px, x0_V,
  y0_mA, x1_V, y1_mA`; `AXIS_KEYS` maps the field names to them) and the optional true / false `lines_visible` (the axis
  lines and tick marks), `numbers_visible` (the tick numbers) and `titles_visible` (the axis titles), each written only
  when false, and the label adjustments `x_title` and `y_title`.
- Unrecognized fields are ignored, **except** anything image-like (embedded image data) is
  invalid. The image is loaded only from the stored path and checked against its SHA-256.
- Problems are reported in detail (missing data, wrong types, numbers that are not finite, a limit's value that is not
  above zero (RI#2), wrong file kind, load line without axes, an operating point or grid tangent that is not on its load
  line).
