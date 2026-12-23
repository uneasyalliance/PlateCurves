# Plate Curve Grapher

Native desktop GUI (Python + PySide6). `plate_curve_grapher.py` is only a launcher; the program is
the package `pcg/` next to it (see Structure).
The user imports an image of an electronic device's characteristic graph, calibrates its axes
(X = "Plate Volts", Y = "Plate milliamps"), overlays translucent light-gray electrical limits (a max power
dissipation curve, max voltage and max current lines), draws a DC load line (resistor-loaded or constant-current),
and saves templates (`.pcg_tmpl`) and load line graphs (`.pcg`).

Run: `pip install PySide6` then `python plate_curve_grapher.py`. The user runs it from source on
macOS so far (Linux and Windows not tried yet) and does not want to distribute a compiled app.

## Interaction protocol
How to read the user's messages:
- "go": implement the code.
- "plan": plan or design the feature; no code.
- A "?": answer that specific question.
- None of these: more is coming, so don't reply unless something the user stated is incorrect.
- An upload (including pushed commits) always gets a confirmation plus the results of the diff, build and test. TODOs
  in it get analysis back, unless it comes with "go" (then implement them).

## Delivery
- Deliver changes only through GitHub: commits pushed to the `claude` branch, never to `main`. No zip files.
- One commit per change set. The user merges to `main` and wants a clean history: force-push only when asked.
- Before a change set, fetch and fast-forward to `origin/main`.

## Working agreement
- **Do not invent requirements.** If something is ambiguous, ask first. Make only the change
  requested; list other ideas instead of doing them.
- Prefer changes that reduce complexity. Do not do refactors that were not asked for.
- Keep `VERSION = "0.1"`; it is unreleased and unstable. Do not bump it and do not add version
  checks to file loading. File data needs no backwards compatibility before the first release.
- Never use the middle mouse button for anything.
- After a change: `python tests/run_all.py`, `ruff check` (config in `ruff.toml`), `mypy` (config in `mypy.ini`).
  The sandbox has no PySide6, so `tests/` use a stubbed Qt (`tests/qt_stubs.py`) and `tests_qt/test_real_qt.py` (real
  PySide6, headless) is run by the user on a Mac, who reports failures. That file is only syntax-checked in the
  sandbox: if it fails, suspect the test as well as the program.
- **Nothing in `pcg/` exists only for tests**: no function, method or member that only tests use. Tests may use private
  names instead.
- **Public only when `pcg/` needs it**: a function, method or attribute used only inside its own module or class has a
  leading underscore (dataclass and `NamedTuple` fields that are read, Qt overrides, protocol methods and `main` keep
  their names).
- **Update the `.md` files in the same change** (this file and `.claude/docs/`, the detail doc for the area changed).

## Code style
- Calls to the app's own functions with **more than one parameter** pass arguments by name
  (including `anchored_center` and `blend_view`). Single-parameter calls stay positional, except
  the approved keeps: `message=` for `AxisTool.cancel()` and `commit()`, `step=` for
  `_show_expected_point`, `key=` for `keyboard_help_rows`. Qt/library calls stay positional
  (so `GraphView(self.scene)`). These calls stay positional too, because names add nothing to them: interchangeable
  parameters (`parallel(ra_kohm, rl_kohm)`); a number with a `UNIT_` constant (`STR.scaled(v, STR.UNIT_VOLT)`, also `given`,
  `both_units`); a `MenuEntry`'s text and slot (its other fields stay named: `enabled=`, `checked=`,
  `items=`); `_explained(STR.READOUT_INFO_..., numbers)`; `_optional(value, formatter)`; `Key(Part.X, limit.key)`
  and `Row(node, depth)`.
- **Layout rules** (production code only; not applied to `tests/`, `tests_qt/`, `qt_stubs.py`). There is **no
  formatter: never run `ruff format`** (it cannot do these rules); lay code out by hand and check with `ruff check`.
  - A long line is one over 120 characters. The limit is soft, especially for comments and error text, so ruff does
    not check it (E501 is off in `ruff.toml`, `line-length = 120` stays for reference): break code at 120, but a
    comment or a message may run over. Find code lines over 120 with `grep -rnE '^.{121,}' pcg` and judge each.
  - When a bracketed list (argument list, list, dict, tuple) is broken over several lines, the closing bracket goes at
    the end of the last line, never alone on its own line. No trailing comma before a closing bracket, except in a
    one-element tuple like `(Dummy,)`.
  - A continued line is indented 8 spaces relative to the line containing the opening bracket.
  - A list with more than three items (parameter, argument, list, dict, tuple; `self`/`cls` not counted) is always
    one item per line; a three-item list that has to split for any reason is also one item per line.
  - A dict literal (key/value pairs) follows the same rules, except that its pairs count as items differently: with
    three or more pairs it is always one pair per line, even if it would fit on one line; with two or fewer it may
    stay on one line if it fits, and if it has to split it is one pair per line. (A `dict(...)` call and a
    comprehension are not literals.)
  - A bracketed group of three or fewer items that fits within 120 columns stays on one line; do not break after
    the opening bracket just to put the items on a continuation line.
  - A group that has to be split and whose first item can start right after the opening bracket at no more than 8
    columns from the start of the statement (its indentation not counted: `rows = [`, `return {` and `return (` all
    qualify at any indent) does so (`rows = [("a", 1),` / `return (x,`); the other items go on the
    following lines, lined up with the first item (indented 8, or 6 or 7 when the first item starts there; when it
    would start before column 6, pad with as many spaces as needed after the bracket so it starts at 6: `fail( f"..."`).
    Otherwise the break goes right after the opening bracket, but never where the lines after it would start to the
    right of the bracket (as for a call nested on a continuation line, `Leaf(` or `menus=(`): then the first item
    starts right after the bracket and the others line up with it. No line ends in a lone opening bracket of a
    parenthesised or literal group, and no bracket starts a line by itself.
  - A group of up to 6 items, each at most 4 characters long (quote characters and spaces count as half a character)
    and without brackets inside, is never split just for its own sake: `QColor(170, 170, 170, 130)`,
    `for m in (1, 2, 5, 10)`.
  - Subscripts (`tuple[float, float, float, float]`) are not split by the item count.
  - A condition or expression that is too long breaks before `and`, `or` or `|`, the lines at the same indent.
  - Ternaries (`a if c else b`) are for choosing between two values of equal weight, on one short line, with a simple
    condition (no `and` / `or`) and nothing with side effects or a long computation in either arm: `sign = -1 if x < 0
    else 1`. Anything else is an `if` / `else`. In particular a `return` that is a guard plus the real value is written
    as the guard first: `if x is None:`, `return None`, a blank line, then `return <the real value>` (not
    `return None if x is None else ...`); a value built over several lines (a `.format(...)` with arguments) is
    assigned in an `if`, not after `else`; and a ternary that makes a call argument too long is an `if` before the call.
    One more case is fine, also as a call argument: a value that is there only when a flag says so, `value if flag
    else None` (`text=f"{v:g}" if labels else None`), as long as it stays on one line.
  - Blank lines: two between top-level definitions. Every `return` and `raise` is followed by a blank line (after its
    last line, if it spans several), whatever follows, including the statement after the block it ends, and the end
    of a function (a blank line follows every function, a nested one too). The only exceptions: the end of the file,
    and a next line that continues the statement's chain (`else`, `elif`, `except`, `finally`, `case`; the chain is
    one unit and the blank line goes after all of it). A whole try/except (after its last clause) is followed by a
    blank line too, unless it is at the end of a function. `with` and `match` behave like loops in the rules below.
  - An if/elif/else chain (any `if` with an `else` or `elif`) is followed by a blank line, whatever comes next
    (another chain, a plain `if`, a loop, `try`, `return`, an ordinary statement), unless it is the last statement of
    its block. A chain next to another chain, a plain `if`, or a `for`/`while`/`try` has a blank line between them.
    Chains nested inside a branch of another `if` need no blank line before or after (the nesting sets them off).
    Consecutive plain `if`s (no elif/else) need none, unless the first ends in `return`/`raise`.
    The blank-line rules are applied to `pcg/`; existing test scripts are not reformatted for them.
  - Nested definitions come first: a function or class defined inside a function is placed right after the docstring,
    before any other statement (never inside an `if` or loop); a class defined inside a class is placed before the
    other members. Each nested definition has a blank line before it, even directly after the docstring. Variables
    the nested functions use are declared after them (they are looked up when the function
    is called). `tests/test_nested_first.py` checks this on `pcg/`.
- **Type hints** on every function in `pcg/` (parameters and return, `-> None` included; `mypy.ini` enforces it), in the
  `X | None` style (not `Optional`; ruff `UP007` / `UP045` enforce it). Shared shapes are in `pcg/core/aliases.py`: the aliases `Anchor`, `JsonDict`, the size types `ViewportSize`, `ImageSize` and `GlobalSize` (width and height, not a position or a vector), the position types `ImagePoint`, `ViewportPoint`, `DataPoint`, `AxisFramePoint`, `GlobalPoint` (the coordinate frames, see `.claude/docs/architecture.md`: a position is always one of them, and a function takes and returns the frame it works in, so mypy refuses a mix-up), the vectors `ImageVector` and `ViewportVector` (a displacement or a direction in that frame: `point.moved(vector, factor)`, `a.vector_to(b)`, `v.dot_product(w)`, `v.plus(w)` for two `ImageVector`s), and the `NamedTuple`s `Rect` and `Segment` (both generic over the frame: `Rect[ImagePoint]`, `Segment[ImagePoint]`; a `Rect` is two corners, with `left` / `top` / `right` / `bottom` as properties; a `Segment` has `middle`), `Directions`. A group of values that travels together (a popup's answer, a loaded file, a table row's labels) is a `NamedTuple` defined next to the code that makes it, not a bare tuple. Qt-facing modules
  use `from __future__ import annotations` and import `MainWindow` / `GraphView` only under `TYPE_CHECKING`. An
  attribute that starts as `None` is declared (`self.step: int | None = None`); where code relies on a value being
  set, use a local `assert x is not None` rather than a cast.
- **Comments on parameters:** a parameter whose meaning, unit or coordinate space is not clear from its name and type
  gets a short trailing comment when the parameter list is one-per-line, else a note in the docstring. A positional
  argument or magic number in a call whose meaning is not implied by the function name gets a comment on the line(s)
  above the call (or a named constant, as `Z_*` in `style.py`). Never split a call just to attach comments.
- Shortcut strings live in `SC_*` constants; Help text is built from them.
- **No unicode characters in `pcg/`**, written as themselves or as an escape (`\u00d7`): each is a named constant `U_...`
  (`U_TIMES`, `U_MU`, `U_ARROW_LEFT`, ...) in the "Unicode characters" section at the start of `pcg/strings/general.py` (any
  character) or `pcg/strings/domain.py` (the electronics ones), used from `STR` like any wording (`tests/test_unicode.py`
  checks this).
- **Terms** (`pcg/strings/terms.py`, `.claude/docs/terms.md`): the word anode / plate, the device name tube / valve and the symbols
  that people write differently (Eb, Ib, rp, Ra, Rac, B+, Ec, gm, mu) are settable roles, chosen by `config/terms.conf`
  (`name = choice  # comment`), independent of language. The symbols nobody chooses (Rk, RL, Zout: `FIXED`) are tokens
  too, but not settable. In `domain.py` a text never writes "plate", "tube" or one of these symbols as it is: use the
  tokens `{anode}`, `{Anode}`, `{a_anode}`, `{device_name}`, `{Device_name}`, `{a_device_name}` and `{sym_<role>}`
  (`{sym_anode_V}`, `{sym_anode_I}`, `{sym_internal_R}`, `{sym_external_R}`, `{sym_external_ac_R}`, `{sym_supply_V}`,
  `{sym_grid_V}`, `{sym_gm}`, `{sym_mu}`, and the fixed `{sym_cathode_R}`, `{sym_load_R}`, `{sym_output_Z}`; doubled
  braces in an f-string). The product and file kind names (Plate Curve Grapher...) are the exception.
  `tests/test_terms.py` sets every role to a marker and fails on any left-over default word or symbol. Identifiers,
  comments, docstrings and `.claude/docs/` keep "plate"; saved files hold no term (their keys are the code names). The tests run
  with PCG_TERMS_FILE="" (set in `tests/helpers.py` and `tests/run_all.py`), so a user's terms file never changes them.
- **No hard-coded user-facing text in `pcg/`**: it lives in `pcg/strings/` and is used as `from pcg import strings as STR`, then
  `STR.NAME` (or `STR.function(...)`). `STR` is the one capitalized module name, on purpose: it can't be shadowed by a
  local or parameter called `text`, and it stands out as the lookup of constants. `general.py` = wording with no term of the application's subject ("template" and
  "graph" count as general: they mean the kind of document); `domain.py` = any phrase with a domain term in it;
  `help.py` = the Help tables. Groups inside a module are labeled with comments (a topic of its own gets its own group: the AC load line, the visibility popup, the data readout, ...). The generic nouns and dialog titles of the file types are `NOUN_` / `DIALOG_` / `FILTER_` names in `general.py`; `KIND_` names (the application's file types, with their extensions) are in `domain.py`. Phrases are
  whole strings with {named} fields filled by `.format(name=...)`, never glued fragments; functions that build wording
  (plurals, the limit commands) live in the same module as their strings. A name is unique across the modules, so it
  carries a group prefix in capitals, and an abbreviation or unit symbol in a name keeps the capitalization it is written
  with (`READOUT_rp`, `READOUT_Ec`, `UNIT_mA_PER_V`); the same text is never defined twice (`tests/test_strings.py` checks both, and that every
  name is used). No alias constants for wording (use `STR.NAME` directly, in the code and in tests). Tests compare
  against `STR.NAME` for a plain message and `STR.TEMPLATE.format(...)` with the expected values for a template; a
  literal string stays only where the assembly logic itself is tested (plurals, capitals, `background_name`). `tests/test_no_literal_text.py` finds wording left in the code (a literal passed straight to a message
  box, menu, label, status line or popup); it also lists every other literal, so a
  new one fails unless it is added on purpose to its list of exceptions (the file's own keys, shortcuts,
  file formats, style sheets, settings names; Enum member values are skipped).
- Status messages only for file operations and changes to the graph's data; display changes (show / hide, label text,
  place, background, font) call `host.commit()` with no message.
- A constant used by one module is defined in that module (e.g. `NEAR_LINE_PIXELS` in `load_line_tool`,
  `ZOOM_MAX` in `graph_view`); `constants.py` keeps only shared ones
  (`VERSION`, `WINDOW_FRAME_HEIGHT`, `AUTO_ZOOM`; the axis unit names "Plate Volts" / "Plate milliamps" are wording, in `STR`); `MARKER_SIZE` and `PICK_CURSOR_SIZE` are in `style.py`.
- Units are V and mA. Unit symbols (`UNIT_VOLT`, `UNIT_MILLIAMP`, `UNIT_WATT`, `UNIT_OHM`, `UNIT_KILOHM`) and the
  helpers that write a number with its unit (`STR.volts(200)`, `milliamps`, `watts`, `kilohms`) are in
  `pcg/strings/domain.py`; no other text or code writes a unit (`tests/test_strings.py` and the scan test check this).

## Structure (top to bottom)
`plate_curve_grapher.py` -> `pcg.ui.app.main()`. The code is in five packages under `pcg/` (and the wording in `pcg/strings/`):
- `pcg/core/`: the data and its rules (document, axes, load line, limits, labels, file kinds and validation, shortcuts as
  plain data, ...). No Qt; imports only `core`.
- `pcg/calc/`: the calculations (tube values) and the geometry of the drawn things. No Qt; imports `core` and `calc` only.
- `pcg/presentation/`: what the screen shows, as plain data and text: the readout's rows (`graph_data`), the visibility
  model (`visibility_items`), the help rows (`help_text`), the idle hint (`idle_hint`), the Window menu's item texts
  (`window_names`). No Qt; imports `core`, `calc` and `presentation` only.
- `pcg/ui/`: everything that uses Qt (windows, menus, popups, overlay, side panel, files with images).
- `pcg/ui/tools/`: the modes and the tools that act on the graph (axis, grid tangents, load line, visibility, label and
  operating point drags). They use `ui` and `ui` uses them.
`tests/test_layers.py` enforces the direction (`core` -> nothing, `calc` -> `core`, `presentation` -> `core` and `calc`, nothing in
`core`, `calc` or `presentation` loads Qt, and no module sits directly in `pcg/`). New modules go in one of these. Modules in `pcg/`:
- Qt-free (tested without PySide6): `constants`, `version` (`VERSION`, the one place the program version is set; the About text and saved files use it), `mode_id` (ModeId enum: EMPTY, GRAPH), `idle_hint` (the hint for what to do next), `activity` (`Activity`, `AllowedOperations`, `allowed_operations`: what may be done now; `data_paths` (the default data folders and the short form of paths in files), `filekinds` (FileKind table,
  `kind_for_path`), `axis_calibration` (`axis_directions`, `AxisCalibration` with `with_origin_at` /
  `with_x_end_at` / `with_y_end_at`, `nearest_axis_point`, `axes_acceptable`), `electrical_limits` (the
  `ELECTRICAL_LIMITS` table: max power, voltage, current), `free_label` (the user's own labels), `visibility_items` (the visibility panel's tree, rows and states, Qt-free), `visibility_popup` (its checkboxes in a popup over the side panel) and `visibility_tool` (the session: live apply, OK / Cancel), `hold_drag` (`HoldDrag`: the press-and-hold steps the two drags share), `label_drag` (press-and-hold label moving), `operating_drag` (press-and-hold dragging of the operating point's dot), `grid_rules`
  (rules for the grid tangents), `grid_geometry` (tick and label directions), `gauge_geometry` (the tangent gauge:
  angles, slopes in data units, the `Gauge` that is drawn, `StepKind`: slide or turn), `graph_data` (`graph_data_groups`: the groups of the data readout in the
  side panel; `readout_info`: the explanations behind the info icons), `tube_calc` (the small-signal values; no rp, mu or Zout for a pentode graph), `swing_limits` (the swing limits of the dynamic load line, `.claude/docs/swing_limits.md`), `distortion` (the distortion estimate, `.claude/docs/distortion.md`), `ac_load_line` (`AcLoadLine`, the AC load line: RL, Rac, swing), `graph_type` (`GraphType`: triode / pentode plate curves, chosen at import), `operating_params` (plate voltage from Rk, Ib or Ec), `limit_geometry` (where the
  limits are; which one is under the pointer), `display` (`LabeledElementVisibility`, `Background`, `LabelSettings`), `load_line_model` (`LoadLine`, with an optional cathode resistor `rk_kohm`; `operating_V()` is the operating point's plate voltage, chosen or, with Rk, calculated by `operating_params`, which is why `grid_rules` and `operating_params` import `LoadLine` only for type checking: the DC load line and its calculations, all in terms of the plate
  voltage along the line; `grid_tangent` (`GridTangent`: `grid_V`, `plate_V`, `slope_mA_per_V`), `tangent_set` (`TangentSet`: the tangents of one load line, DC or AC, and whether they and their labels are shown), `line_with_tangents` (`LineWithTangents`, the interface of the line tangents are marked on, with `DcLineWithTangents` and `AcLineWithTangents`; `lines_with_tangents(line)`, `line_with_tangents(line, kind)`: the lines that can have tangents), `document` (`Document`,
  `file_sha256`), `file_validation` (`validate_document`), `geometry` (ticks, `clip_segment`,
  `point_segment_distance`, `segment_fraction`, `popup_position`, `blend_view`, `anchored_center`,
  `default_window_size`).
- Wording: the package `STR` (`general`, `domain`, `help`; imports no Qt).
- Type aliases: `aliases`.
- Qt helpers: `style` (colors, `cosmetic_pen`, the `Z_*` stacking order of scene items, `dark_mode(widget)` and
  `warning_style(widget)`: the warning red for the system's background), `shortcuts` (`SC_*`),
  `help_text` (`HelpRow`, `HelpHeading`: the help popups' rows), `dialogs` (`NumberField(label, text, optional)`: an empty optional box counts as 0; `ask_numbers` (with an optional `note`), `ask_optional_numbers`, `ask_one_of`, `ask_choice` (radio buttons, none chosen at first, with an optional number box for one option: the graph type and a pentode's screen grid voltage at import), and their shared pieces `new_popup` (its note wraps when a line is wider than `NOTE_CHARS` = 60 characters: `_note_label`), `add_footer`, `number_in`, `_accepted_number`, `_number_boxes` (a `NumberBox` is a field with its text edit; `ask_one_of` has `OneOfBox`; `LinkedBoxesState` is which box is being edited in it and in the level popup); `ask_anyway`, `_place_popup`, `show_help_table`), `info_icon` (`InfoIcon`, `InfoPopup`: the readout's info icons), `qt_points` (`qpointf`, `image_point_of`, `viewport_point_of`, `image_rect_of`, `global_point_of`, `global_rect_of`, `qpoint_of`, `image_size_of`: Qt's points and rectangles from the frame types and back), `graph_view` (`GraphView`,
  input handling, zoom limits), `view_animation` (`ViewAnimator`: the automatic zoom / pan), `recent`
  (`RecentFiles`), `files` (reading/writing images, templates, graphs, with message boxes parented on `parent`).
- Parts of the window: `overlay` (`OverlayRenderer`: axes, electrical limits, load line drawing), `graph_labels`
  (`GraphLabels`: the labels the user can change: drawing them, finding the one under the pointer, their commands and menu
  entries; `LabelSpec`), `menu_entry` (`MenuEntry`, one menu item as plain data),
  `axis_tool` (everything about axis points: `AxisTool` is the facade the window uses and owns Edit and the hover
  circle; `DefineAxesTool` and `AxisPointTool` are the two picking tools, one active at a time; `GuideItems` owns the
  markers and guide lines in the scene), `load_line_tool` (`LoadLineTool`: draw / clear the DC load line, `near` =
  pointer on the line, choose / remove the operating point), `grid_tool` (`GridTool`, and its sessions `MarkingSession`, `AddingSession`, `AdjustingSession`, each with its own flow: marking, adjusting, adding, editing a grid voltage and
  removing grid tangents), `grid_panel` (the control panel shown during those sessions: one per window, made at the first session by `MainWindow.grid_panel`, bound by each `GridTool`), `menus` (`AppMenus`: menu bar
  per mode, recent files menu), `modes` (what the program does in each mode, below).
- `main_window` (`MainWindow`: wires the parts, title, save/open, window; forwards everything that
  depends on the mode to `self.mode`).

Modes (`modes.py`): `EmptyMode` (no file open) is the base (answers "no" / does nothing); `GraphMode` (a graph is open)
has everything else: define / edit axes with the hover circle, the electrical limits commands, the load line, grid
tangents and operating point commands, saving, the V/mA tooltip, Esc and Enter, and the right-click menus (the operating point,
a label, a grid tangent, an axis point, a load line, the axes, a limit, else the general one; each ends with a
"Visibility..." for its own group). There is no separate template mode: a template is
just a saved copy of the graph (`File > Save as Template`; Save / Save As only ever write `.pcg`), and what can be done
follows from what the document has and from the current `Activity` (`GraphMode._allowed_operations()`, `.claude/docs/modes_and_menus.md`):
while a tool is busy nothing else starts, and the axis points are locked while grid voltage tangents exist. User-facing
wording is "grid voltage tangent(s)"; code, file keys and `STR.GRID_*` names keep "grid tangent".
The window creates the mode in `_set_mode` (`mode_for`), calls `leave()` on the old one, and `MainWindow._mode_id` is
just `mode.mode_id`. `GraphMode` owns the tools `_axis_tool` (an `AxisTool`), `_load_lines` (a `LoadLineTool`) and
`_grid_tool` (a `GridTool`). A mode's methods: `can_save_as`, `document_modified`, `on_click`, `on_drag`,
`pointer_exited_viewport`, `axes_forced`, `handle_escape`, `handle_enter(finish=)`, `hover` (returns the tooltip text),
`context_menu_entries` (list of (text, slot), None = separator), the commands, `start_load_line` (False without
axes), `reset()` (drop a picking in progress; the window calls it before
clearing the scene), `menu_state()` (a `MenuState`: which top-level menus are on the menu bar, busy, close),
`graph_menu_entries()` and `load_line_menu_entries()` (the items of those two menus, `MenuEntry` lists, which call the
mode's methods); `AppMenus.update` only applies them. Outside `modes.py` nothing compares modes.

Menu rule: for any one thing (the DC load line, the AC load line, the grid voltage tangents of each) the menu bar has only an
Add item while it is absent or a Remove item while it is present, grayed out when it can't be done for other reasons. A thing
is changed by removing it and adding it again, so there are no replace or edit-in-place commands for them.

Host pattern: `AxisTool(view, scene, host)` calls back the host (MainWindow) through `doc, image,
image_item, show_status_message, show_prompt, clear_prompt, commit, redraw_overlays, animate_to_fit`; `LoadLineTool(host)` through
`doc, commit` (the host is also the dialog parent); `GraphLabels(scene, host)` through `doc, commit, mode`; the modes use `doc, image, view, scene,
set_modified, commit`; `AppMenus(window)` calls window methods;
`OverlayRenderer.redraw(doc, image, axes_forced)`.

Tests: `tests/run_all.py` runs each `tests/test_*.py` as a script (module-level checks) against a stand-in for Qt,
stopping one that runs longer than `TIMEOUT_S` (60 s) as failed;
the Qt-free tests (`test_axis_calibration.py`, `test_display.py`, `test_limit_geometry.py`, `test_grid_points.py` (except its
one fake host), `test_electrical_limits.py`, `test_file_validation.py`, `test_geometry.py`) assert PySide6 is never
imported. New or substantially extended test scripts keep going after a failed check: a `Checks` helper records the
failure (file, line, message) and carries on, stops reporting after 20 failures, prints a count, and exits non-zero at
the end. (Older scripts still stop at their first failed `assert`.)

In the test scripts (`tests/test_*.py`, `tests_qt/test_real_qt.py`) the checks are in `test_...` functions, called at
the end of the script. Each function sets up the state
it uses, so it can run alone and in any order; at file level there are only imports, values no test changes,
classes, helpers and `check`. Modules of the program are changed only with `helpers.patched` (which puts them back) or a
helper built on it (`helpers.grid_popups`, and a script's own `bench`, `drawing` or `fakes`). A helper that is used by one
test may be defined inside it. In `tests_qt/test_real_qt.py` every test runs inside `fake_ui()`, which fakes what
would wait for the user, gives it new settings and data folders and closes its windows at the end; a test gets its
window from a helper (`shown_window`, `image_window`, `axes_window`, ...).

Each test script (`tests/test_*.py`, `tests_qt/test_real_qt.py`) labels its sections with a banner, a line of `#` above
and below `##  <CATEGORY>  >  <subcategory>`, so `grep -rn '^##  GRID TANGENTS' tests tests_qt` finds every test of
one category. New tests go under a fitting banner, or get one.

## Detail docs (read the one for the area you are changing; update it in the same change)
- `.claude/docs/terms.md`: the terms (anode / plate, tube / valve and the symbols): the roles and choices, the fixed symbols, the tokens, the settings file `config/terms.conf`.
- `.claude/docs/architecture.md`: the layer rules between the packages (checked by `tests/test_layers.py`).
- `.claude/docs/modes_and_menus.md`: modes, menu bar rules, electrical limits commands, right-click menu precedence, load line glow.
- `.claude/docs/axes.md`: the tilted axes model, editing axis points (Edit, Select new).
- `.claude/docs/file_formats.md`: JSON file format, required fields, validation, save rules.
- `.claude/docs/input_and_drawing.md`: mouse, wheel and keyboard behavior, defining axes (zoom, snapping), cursors, drawing details.
- `.claude/docs/display_data.md`: label placement, visibility, backgrounds, moving labels.
- `.claude/docs/side_panel.md`: the panel right of the graph: data readout, instructions (prompts), window layout.
- `.claude/docs/operating_point.md`: the operating point (data, choosing, drawing).
- `.claude/docs/small_signal.md`: the values calculated at the operating point from the grid voltage tangents (rp, gm, mu, gain).
- `.claude/docs/swing_limits.md`: the swing limits of the dynamic load line (cutoff, grid current onset, maximum swing and input), the "No load" AC line.
- `.claude/docs/distortion.md`: the distortion estimate (polynomial through the grid voltage tangents, harmonics, THD), the test level and its popup.
- `.claude/docs/warnings.md`: settings outside a limit are warnings, not refusals: the red status bar label, red readout rows, which cases.
- `help/using.md`: the user guide (Help menu), Markdown with the term tokens (see `.claude/docs/terms.md`); not a doc for development.
- `.claude/docs/grid_tangents.md`: grid tangents: data and rules, sessions, the panel, the gauge and its controls, drawing, code.
