# Plate Curve Grapher

Native desktop GUI (Python + PySide6). `plate_curve_grapher.py` is only a launcher; the program is
the package `pcg/` next to it (see Structure).

The user imports an image of an electronic device's characteristic graph,
calibrates its axes (X = "Plate Volts", Y = "Plate milliamps"), overlays
electrical limits, draws a DC load line (resistor-loaded or constant-current),
and saves templates (`.pcg_tmpl`) and load line graphs (`.pcg`).

Run: `pip install PySide6` then `python plate_curve_grapher.py`. The user runs it from source on macOS.

## Interaction protocol
How to read the user's messages:
- "go": implement the code.
- "plan": plan or design the feature; no code.
- A "?": answer that specific question.
- None of these: more is coming, so don't reply unless something the user stated is incorrect.
- An upload (including pushed commits) always gets a confirmation plus the results of the diff, build and test. TODOs
  in it get analysis back, unless it comes with "go" (then implement them).

## Delivery
- Deliver changes through GitHub: commits pushed to the `claude` branch, never to `main`.
- One commit per change set. The user merges to `main` and wants a clean history: force-push only when asked.
- Before a change set, fetch and fast-forward to `origin/main`.

## Working agreement
- **Do not invent requirements.** If something is ambiguous, ask first. Make only the change
  requested; list other ideas instead of doing them.
- Prefer changes that reduce complexity.
- Keep `VERSION = "0.1"`; it is unreleased and unstable. Do not bump it and do not add version
  checks to file loading. File data needs no backwards compatibility before the first release.
- Never use the middle mouse button for anything.
- After a change: `python tests/run_all.py`, `ruff check` (config in `ruff.toml`), `mypy` (config in `mypy.ini`).
  The sandbox has no PySide6, so `tests/` use a stubbed Qt (`tests/qt_stubs.py`) and `tests_qt/test_real_qt.py` uses real
  PySide6, headless.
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
  - The line length limit of 120 characters is soft (E501 is off in `ruff.toml`): break code there, but a comment or a
    message may run over. Find code lines over it with `grep -rnE '^.{121,}' pcg` and judge each.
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
  - Blank lines: two between top-level definitions. Every `return`, `raise`, `continue` and `break` is followed by a blank line
    (after its last line, if it spans several), whatever follows, including the statement after the block it ends, and the end
    of a function (a blank line follows every function, a nested one too). The only exceptions: the end of the file,
    and a next line that continues the statement's chain (`else`, `elif`, `except`, `finally`, `case`; the chain is
    one unit and the blank line goes after all of it). A whole try/except (after its last clause) is followed by a
    blank line too, unless it is at the end of a function. `with` and `match` behave like loops in the rules below.
  - An if/elif/else chain (any `if` with an `else` or `elif`) is followed by a blank line, whatever comes next
    (another chain, a plain `if`, a loop, `try`, `return`, an ordinary statement), unless it is the last statement of
    its block. A chain next to another chain, a plain `if`, or a `for`/`while`/`try` has a blank line between them.
    Chains nested inside a branch of another `if` need no blank line before or after (the nesting sets them off).
    The blank-line rules are applied to `pcg/`; existing test scripts are not reformatted for them.
  - Nested definitions come first: a function or class defined inside a function is placed right after the docstring,
    before any other statement (never inside an `if` or loop); a class defined inside a class is placed before the
    other members. Each nested definition has a blank line before it, even directly after the docstring. Variables
    the nested functions use are declared after them (they are looked up when the function
    is called). `tests/test_nested_first.py` checks this on `pcg/`.
- **Type hints** on every function in `pcg/` (parameters and return, `-> None` included; `mypy.ini` enforces it), in the
  `X | None` style. A position, vector or size has a frame type from `pcg/core/aliases.py`, never a bare tuple, and a
  function takes and returns the frame it works in (`.claude/docs/architecture.md`). A group of values that travels
  together is a `NamedTuple` defined next to the code that makes it. Qt-facing modules use
  `from __future__ import annotations` and import `MainWindow` / `GraphView` only under `TYPE_CHECKING`. An attribute
  that starts as `None` is declared (`self.step: int | None = None`); where code relies on a value being set, use a local
  `assert x is not None` rather than a cast.
- **Comments on parameters:** a parameter whose meaning, unit or coordinate space is not clear from its name and type
  gets a short trailing comment when the parameter list is one-per-line, else a note in the docstring. A positional
  argument or magic number in a call whose meaning is not implied by the function name gets a comment on the line(s)
  above the call (or a named constant, as `Z_*` in `style.py`). Never split a call just to attach comments.
- Shortcut strings live in `SC_*` constants; Help text is built from them.
- **No unicode characters in `pcg/`**, written as themselves or as an escape (`\u00d7`): each is a named constant `U_...`
  (`U_TIMES`, `U_MU`, `U_ARROW_LEFT`, ...) in the "Unicode characters" section at the start of `pcg/strings/general.py` (any
  character) or `pcg/strings/domain.py` (the electronics ones), used from `STR` like any wording (`tests/test_unicode.py`
  checks this).
- **Terms** (`.claude/docs/terms.md`): in `pcg/strings/domain.py` never write "plate", "tube" or a symbol such as Eb or
  rp as it is; use the tokens (`{anode}`, `{sym_anode_V}`, ...). Identifiers, comments and docstrings keep "plate".
- **No hard-coded user-facing text in `pcg/`**: it lives in `pcg/strings/` and is used as `STR.NAME`
  (`.claude/docs/strings.md` has the rules for the modules and names, and for tests of wording).
- Status messages only for file operations and changes to the graph's data; display changes (show / hide, label text,
  place, background, font) call `host.commit()` with no message.
- A constant used by one module is defined in that module (e.g. `NEAR_LINE_PIXELS` in `load_line_tool`,
  `ZOOM_MAX` in `graph_view`); `constants.py` keeps only shared ones
  (`VERSION`, `WINDOW_FRAME_HEIGHT`, `AUTO_ZOOM`; the axis unit names "Plate Volts" / "Plate milliamps" are wording, in `STR`); `MARKER_SIZE` and `PICK_CURSOR_SIZE` are in `style.py`.
- Units are V and mA. Unit symbols (`UNIT_VOLT`, `UNIT_MILLIAMP`, `UNIT_WATT`, `UNIT_OHM`, `UNIT_KILOHM`) and the
  helpers that write a number with its unit (`STR.volts(200)`, `milliamps`, `watts`, `kilohms`) are in
  `pcg/strings/domain.py`; no other text or code writes a unit (`tests/test_strings.py` and the scan test check this).

## Structure
`plate_curve_grapher.py` -> `pcg.ui.app.main()`. The code is in five packages under `pcg/` (and the wording in
`pcg/strings/`); each module's docstring says what it holds:
- `pcg/core/`: the data and its rules. No Qt; imports only `core`.
- `pcg/calc/`: the calculations and the geometry of the drawn things. No Qt; imports `core` and `calc` only.
- `pcg/presentation/`: what the screen shows, as plain data and text. No Qt; imports `core`, `calc` and `presentation` only.
- `pcg/ui/`: everything that uses Qt. `main_window` (`MainWindow`) wires the parts and forwards everything that depends on
  the mode to `self.mode`.
- `pcg/ui/tools/`: the modes and the tools that act on the graph. They use `ui` and `ui` uses them.

`tests/test_layers.py` enforces the direction, and that no module sits directly in `pcg/`.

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
`_grid_tool` (a `GridTool`). `AppMenus.update` only applies what the mode's `menu_state()` and menu entry methods say.
Outside `modes.py` nothing compares modes.

Menu rule: for any one thing (the DC load line, the AC load line, the grid voltage tangents of each) the menu bar has only an
Add item while it is absent or a Remove item while it is present, grayed out when it can't be done for other reasons. A thing
is changed by removing it and adding it again, so there are no replace or edit-in-place commands for them.

Host pattern: `AxisTool(view, scene, host)` calls back the host (MainWindow) through `doc, image,
image_item, show_status_message, show_prompt, clear_prompt, commit, redraw_overlays, animate_to_fit`; `LoadLineTool(host)` through
`doc, commit` (the host is also the dialog parent); `GraphLabels(scene, host)` through `doc, commit, mode`; the modes use `doc, image, view, scene,
set_modified, commit`; `AppMenus(window)` calls window methods;
`OverlayRenderer.redraw(doc, image, axes_forced)`.

## Tests
`tests/run_all.py` runs the scripts `tests/test_*.py` against a stand-in for Qt. Read `.claude/docs/tests.md` before
adding or changing a test.

## Detail docs (read the one for the area you are changing; update it in the same change)
- `.claude/docs/terms.md`: the terms (anode / plate, tube / valve and the symbols): the roles and choices, the fixed symbols, the tokens, the settings file `config/terms.conf`.
- `.claude/docs/strings.md`: the wording package: which text goes where, names, how tests compare wording.
- `.claude/docs/tests.md`: how the test scripts are run and laid out.
- `.claude/docs/architecture.md`: the layer rules between the packages (checked by `tests/test_layers.py`).
- `.claude/docs/modes_and_menus.md`: modes, menu bar rules, electrical limits commands, right-click menu precedence, load line glow.
- `.claude/docs/axes.md`: the tilted axes model, editing axis points (Edit, Select new).
- `.claude/docs/file_formats.md`: JSON file format, required fields, validation, save rules.
- `.claude/docs/input_and_drawing.md`: mouse, wheel and keyboard behavior, defining axes (zoom, snapping), cursors, drawing details.
- `.claude/docs/display_data.md`: label placement, visibility, backgrounds, moving labels.
- `.claude/docs/side_panel.md`: the panel right of the graph: data readout, instructions (prompts, hints), status messages, window layout.
- `.claude/docs/operating_point.md`: the operating point (data, choosing, drawing).
- `.claude/docs/small_signal.md`: the values calculated at the operating point from the grid voltage tangents (rp, gm, mu, gain).
- `.claude/docs/swing_limits.md`: the swing limits of the dynamic load line (cutoff, grid current onset, maximum swing and input), the "No load" AC line.
- `.claude/docs/distortion.md`: the distortion estimate (polynomial through the grid voltage tangents, harmonics, THD), the test level and its popup.
- `.claude/docs/warnings.md`: settings outside a limit are warnings, not refusals: the red status bar label, red readout rows, which cases.
- `help/using.md`: the user guide (Help menu), Markdown with the term tokens (see `.claude/docs/terms.md`); not a doc for development.
- `.claude/docs/grid_tangents.md`: grid tangents: data and rules, sessions, the panel, the gauge and its controls, drawing, the AC load line's tangents, editing a grid voltage.
