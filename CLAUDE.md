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
- **Update the `.md` files in the same change** (this file, `.claude/rules/`, and in `.claude/docs/` the detail doc for
  the area changed).
- Rules for code, wording, UI and tests are in `.claude/rules/`; each loads when a file it covers is read.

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
while a tool is busy nothing else starts, and the axis points are locked while grid voltage tangents exist.
The window creates the mode in `_set_mode` (`mode_for`), calls `leave()` on the old one, and `MainWindow._mode_id` is
just `mode.mode_id`. `GraphMode` owns the tools `_axis_tool` (an `AxisTool`), `_load_lines` (a `LoadLineTool`) and
`_grid_tool` (a `GridTool`). `AppMenus.update` only applies what the mode's `menu_state()` and menu entry methods say.
Outside `modes.py` nothing compares modes.

Host pattern: `AxisTool(view, scene, host)` calls back the host (MainWindow) through `doc, image,
image_item, show_status_message, show_prompt, clear_prompt, commit, redraw_overlays, animate_to_fit`; `LoadLineTool(host)` through
`doc, commit` (the host is also the dialog parent); `GraphLabels(scene, host)` through `doc, commit, mode`; the modes use `doc, image, view, scene,
set_modified, commit`; `AppMenus(window)` calls window methods;
`OverlayRenderer.redraw(doc, image, axes_forced)`.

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
