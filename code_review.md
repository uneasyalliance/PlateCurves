# Code Review: uneasyalliance/PlateCurves (`main` branch)

Repository: https://github.com/uneasyalliance/PlateCurves

This file compiles all findings from the three code review passes completed across the `main` branch (143 files total, ~115 Python files).

---

## Pass 1 — Configuration, Entry Point, Architecture & Core Calculation / Validation / File I/O

The project is well-structured for a ~115-file PySide6 desktop app—it enforces strict layering (`core` -> `calc` -> `presentation` -> `ui`/`ui/tools`), keeps UI layers free of Qt inside `core`/`calc`/`presentation`, uses `mypy` with `disallow_untyped_defs`, and backs conventions with custom automated tests (`test_layers.py`, `test_no_literal_text.py`, `test_unicode.py`, `test_terms.py`, `test_nested_first.py`).

### Findings

| RI# | Severity | Area & Location | Issue | Suggested Fix | claude comment | Action |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **Medium** | `pcg/core/file_validation.py` (`_field_problems`), `pcg/ui/files.py` (`load_saved_document`, `write_document`) | Non-finite JSON numbers (`NaN`, `Infinity`) can pass `_field_problems()` because it calls `_is_number()` instead of `_is_finite_number()`. Python's `json.load()` accepts them by default (e.g., `float("inf") <= 0` evaluates to `False`). | Switch `_field_problems()` to `_is_finite_number()`, pass a rejecting `parse_constant` to `json.load()`, and set `allow_nan=False` in `json.dump()`. | Agree, real. `_field_problems` uses `_is_number`, so an `Infinity` in e.g. `b_plus_V`, `current_mA`, an axis value or a limit value passes validation (and `json.load` accepts it). Switching `_field_problems` to `_is_finite_number` is one line and covers all of them. The `parse_constant` / `allow_nan=False` parts are belt and braces: our own writer never produces NaN, because every number comes from a number box that rejects non-finite input (`dialogs.number_in`). Medium is fair. | fix -- done |
| 2 | **Medium** | `pcg/core/file_validation.py` (`_limit_problems`) | Validates presence and type of `limit.value_key`, but doesn't reject zero, negative, or non-finite values (unlike `ra_kohm`, `rk_kohm`, and `rl_kohm`). | Require finite, strictly positive values for electrical limits. | Agree, real, same family as the row above: a hand-edited file with `max_power_W: -5` or `0` loads. Fold it into the same change (finite and > 0 for every limit value). Low to medium. | fix -- done |
| 3 | **Medium** | `pcg/calc/distortion.py` (`_solve`, `transfer`) | `transfer()` only checks `max(xs) - min(xs) <= 0` without checking for at least `degree + 1` distinct input voltages. With 3+ tangents sharing fewer distinct `input_at()` values, the normal matrix is singular and `_solve()` risks dividing by `0.0` or floating-point noise. | Guard against near-zero pivots (`abs(rows[column][column]) < eps`) in `_solve()`, and reject or reduce `degree` when `len(set(xs)) < degree + 1`. | Mostly theoretical. `grid_rules` forces the grid voltages to strictly fall along the line, and the input voltage (`grid + Rk x I`) falls with them (Rk only on resistor lines, where I falls too), so the inputs are always distinct and the matrix is not singular for any valid document. A near-zero pivot guard in `_solve` is still cheap insurance (return None). Low, not medium. | assert -- done (with a tolerance, `SINGULAR_PIVOT`, since rounding leaves a tiny pivot rather than zero) |
| 4 | **Medium** | `pcg/ui/files.py` (`write_document`) | Writes directly to the destination path with `open(path, "w", encoding="utf-8")`. A mid-write failure will truncate or corrupt an existing `.pcg` / `.pcg_tmpl` file. | Write to a temporary file in the same directory and swap atomically with `os.replace()`. | Agree in principle; a failure in the middle of `json.dump` is rare for a small file, but the fix (write a temp file in the same folder, `os.replace`) is about five lines. Low to medium. | fix -- done |
| 5 | **Low** | `pcg/calc/tube_calc.py` (`small_signal`) | `from_curves = output_step / input_step` is guarded by `if grid_step:`, not `if input_step:`. An unusual curve slope could theoretically cancel `input_step` to `0`. | Add an explicit `if input_step:` guard (and similarly consider defensive checks for `_parallel`'s `a + b` and `_plate_V_at_grid`'s `first.grid_V - second.grid_V` in `pcg/calc/swing_limits.py`). | Can't happen with valid data: `input_step = (grid2 + Rk*I2) - (grid1 + Rk*I1)` with grid2 < grid1 and I2 <= I1, so it is strictly negative. Same reasoning for `_plate_V_at_grid` (grid voltages strictly fall, see `grid_rules`) and `_parallel` (Ra, RL, rp > 0). I would not add guards; a comment noting why it can't be zero would be enough, if anything. | comment or assert -- done: both (an assert with a comment giving the reason, at `input_step`, `_plate_V_at_grid` and both parallel functions) |
| 6 | **Low** | `pcg/calc/distortion.py` (`input_peak_for_output`) | Bisection assumes `fundamental_V(curve, x)` is monotonically increasing over `[0, most_V]`. | Document the assumption explicitly or validate monotonicity when solving on distorted curves. | Fair. For degree <= 4 fits through ordered tangents the fundamental is very nearly monotonic over the swing range, but it isn't guaranteed. Documenting the assumption in the docstring is the right size of fix; validating monotonicity is not worth it. | comment or assert -- done: comment (an assert would need sampling the curve on every solve) |
| 7 | **Low** | `pcg/calc/tube_calc.py`, `pcg/calc/distortion.py` | Several internal calls with multiple parameters pass arguments positionally (e.g., `bracketing(source.tangents, plate_V)`, `_solve(normal, right)`), which diverges from the repo's `CLAUDE.md` rule requiring keyword arguments for multi-parameter internal calls. | Align those calls with keyword arguments (or add a check if you want to enforce the rule consistently). | Agree, the rule in CLAUDE.md is broken widely (a rough AST count finds ~280 candidate calls in 33 files, some false positives). It is mechanical but large. If you want it, do it as one separate commit with a test that enforces it, so it can't drift back. Your call whether the rule is still wanted for calc-heavy code. | identify the calls where this will provide high value (such as many parameters) and fix those -- done: the 15 calls with three or more positional arguments (not `QPixmap.scaled`, a Qt call, nor `_pressed`, which forwards `*args`) |
| 8 | **Low** | `pcg/core/file_validation.py`, `pcg/core/load_line_model.py` | Minor duplication: `_screen_grid_problems()` repeats an `isinstance(screen, (int, float))` check already covered by `_is_finite_number()`, and `ac_visible_part()` / `visible_part()` duplicate `clip_segment(...)` + `Segment(...)` conversion logic. | Simplify the redundant check and extract a small shared helper in `load_line_model.py`. | First half: the extra `isinstance` is there for mypy, because `_is_finite_number` returns plain `bool`, so mypy doesn't narrow `screen` for `screen > 0`. Making `_is_finite_number` a `TypeGuard[float]` would remove the need. Second half: agree, `visible_part` / `ac_visible_part` repeat the same 15-line clip; a small helper would save statements. Both low. | fix -- done |

### What Works Well
- **Architecture & separation of concerns:** The strict layer boundaries and Qt-free core make the calculation engine easy to test without a display server (`tests/qt_stubs.py` + `tests_qt/test_real_qt.py`).
- **Math & modeling:** `AxisCalibration` (`pcg/core/axis_calibration.py`) handles tilted axes cleanly with orthonormal projection and immutable `replace()` updates, and `distortion.py` scales inputs by `max(abs(x))` before fitting with `SAMPLES = 64` for exact DFT up to degree 4.
- **File safety touches:** `pcg/ui/files.py` verifies image SHA-256 checksums on open, checks `os.path.exists` after auto-appending extensions, and catches embedded image keys in JSON. `file_validation.py` also explicitly rejects `bool` as numeric input.

### Pass 1 Files Opened
- `README.md`, `requirements.txt`, `mypy.ini`, `ruff.toml`, `config/terms.conf`, `plate_curve_grapher.py`, `CLAUDE.md`
- `pcg/calc/tube_calc.py`, `pcg/calc/distortion.py`, `pcg/calc/swing_limits.py`
- `pcg/core/file_validation.py`, `pcg/core/axis_calibration.py`, `pcg/core/load_line_model.py`
- `pcg/ui/files.py`

---

## Pass 2 — UI, Tools & Remaining Geometry / Display Modules

23 files reviewed across `pcg/ui/`, `pcg/ui/tools/`, `pcg/calc/`, and `pcg/core/`. Layering and `STR.*` string discipline hold up cleanly across all of them—no Qt imports leaked into `core` or `calc`, and display-only edits commit cleanly—but several real state, Qt lifecycle, and edge-case bugs showed up.

### High / Definite Bugs

| RI# | Location                                                                  | Issue                                                                                                                                                                                                                                                  | Suggested Fix                                                                         | claude comment                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Action                                |
|:----|:--------------------------------------------------------------------------|:-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:--------------------------------------------------------------------------------------|:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:--------------------------------------|
| 9   | `pcg/ui/tools/modes.py` (`_both_lines_entries`, L983–995)                 | Checks `load_line is not None and load_line.ac_load is None`; if `load_line` is `None`, execution falls into `else:` and exposes AC grid-tangent and remove-line entries with no load line present.                                                    | Guard `if self.host.doc.load_line is None: return ...` before branching on `ac_load`. | Not reachable. `_both_lines_entries` is only called on the operating point (needs a load line) and where both lines are under the pointer (needs both). The `else:` relies on that; an `assert self.host.doc.load_line is not None` would document it. Not a bug, not high.                                                                                                                                                                                                         | assert -- done |
| 10  | `pcg/ui/tools/modes.py` (L1050–1081)                                      | `clear_load_line`, `set_operating_point_by_parameters`, `remove_operating_point`, and `remove_grid_tangents` omit the `self.allowed_operations().load_line_commands` check used by sibling methods.                                                    | Add the same `load_line_commands` guard to all four methods.                          | Agree it is inconsistent, but not a live bug: the context menu is empty when `allowed_operations().context_menu` is off, and the menu bar items are disabled by `menu_state()`, so these can't be reached while busy. The inner `LoadLineTool` methods also check their own preconditions. Adding the guards is cheap defence in depth and makes the class consistent; low.                                                                                                         | add guards -- done (a stub test that cleared the line while the operating point was picked now checks that it is refused, as the menu does) |
| 11  | `pcg/ui/tools/grid_tool.py` (`reset`, L827–839; `remove_point`, L963–971) | `reset()` doesn't clear `self.target = None` (leaving `hidden_kind()` pointing at the previous document's `TangentLine`), and `remove_point()` omits the `self.state is GridState.IDLE` guard used by `start_adjust`, `edit_voltage`, and `start_add`. | Clear `self.target = None` in `reset()` and add the `IDLE` check in `remove_point()`. | Agree on both. `reset()` restores and sets IDLE but leaves `self.target` set (`_end_session` clears it), so `hidden_kind()` keeps reporting a hidden line afterwards; calling `_end_session` (or clearing `target`) in `reset` fixes it. `remove_point` lacks the IDLE guard; unreachable today (the context menu is off during a session) but deleting during a session would invalidate `_saved` / `_adjusting`. Both one-liners; medium.                                         | fix -- done |
| 12  | `pcg/ui/main_window.py` (`closeEvent`, L415–423)                          | Calls `self.mode.reset()` *before* `self._maybe_save()`. Hitting **Cancel** on the unsaved-changes prompt still drops the active grid/axis session.                                                                                                    | Check `self._maybe_save()` first, matching `close_file` (L337–340).                   | Partly right, but the suggested fix is wrong. The reset is first on purpose (see the comment): if the user answers Save, the file must be written without the half-marked session. Moving `_maybe_save` first would save the in-progress points. The real problem is only that Cancel loses the session. Better fix: if a tool is busy, either ignore the close (as the menus are already locked) or ask about the session first. Low; needs your decision on the wanted behaviour. | Reset only on the paths that need it. -- done (`_maybe_save(before_save=)`; Cancel keeps the session) |
| 13  | `pcg/ui/graph_view.py` (`viewportEvent`, L245)                            | `self.zoom_by(1.0 + gesture.value())` has no positive lower bound. A fast pinch with `gesture.value() <= -1.0` applies a zero/negative scale, collapsing or inverting the view and disabling subsequent `zoom_by` calls (`current <= 0`).              | Clamp the factor to a safe positive minimum before calling `zoom_by`.                 | Agree it is unclamped, but macOS pinch deltas per event are small (a few hundredths), so `value <= -1` is very unlikely in practice. A clamp like `max(0.1, 1.0 + value)` is a one-line safety net. Low, not high.                                                                                                                                                                                                                                                                  | fix -- done (`PINCH_MIN_FACTOR` = 0.5 per event) |

### Medium / Qt Lifecycle & Edge Cases

- RI#14: **Qt object accumulation:** `pcg/ui/main_window.py` (`_show_context_menu`, L755) parents `QMenu(self)` without `deleteLater()` after `exec()`. `pcg/ui/menus.py` (`_fill_window_menu` L295–303, `rebuild_recent` L308–319) calls `menu.clear()` while parenting `QAction`s to `self.window`, so Qt never deletes them (unlike `_fill_graph_menu` L384–386, which uses `removeAction` + `deleteLater()`).
  - claude: Agree, real but small. Each right-click leaves a `QMenu` (and its actions) parented to the window; `menu.deleteLater()` after `exec()` fixes it. The Window and Open Recent menus leave their old `QAction`s parented to the window on every rebuild; parent them to the menu (then `clear()` deletes them) or delete them as `_fill_graph_menu` does. Low.
  - Action: fix -- done (the right-click menu is deleted after use and its actions belong to it; the Window and Open Recent actions belong to their menu)
- RI#15: **Window/animation lifecycle (`pcg/ui/main_window.py`):** Neither `close_file` (L335–352) nor `_set_image` (L496–518) calls `self.view.stop_animation()` before clearing/replacing the scene. In `_open_saved` (L581–594), if `_set_image` or `redraw_overlays` raises, the partially initialized window stays in `MainWindow.windows`.
  - claude: The animation only moves the view, so clearing the scene during one is harmless (it would animate an empty view); low. The `_open_saved` point is true but only after a program error, which is already reported (`report_display_error`); leaving the window in the list then is acceptable. Low.
  - Action: you decide -- done: stop the animation in `close_file` and `_set_image`; no change for `_open_saved` (after an error the window stays open, so it belongs in the window list)
- RI#16: **Recent files drift:** Each `MainWindow` holds its own `RecentFiles` instance (`_open_image` L562, `_open_saved` L587), so changes don't sync across open windows; `_set_busy(False)` (`menus.py` L377) re-enables **Open Recent** even when empty; `recent.py` (`remove`, L52–54) compares raw `path` instead of `os.path.abspath(path)`.
  - claude: The first point is a real bug: each window has its own `RecentFiles` copy, and every change writes that copy to `QSettings`, so a second window can overwrite a file the first one just added. One shared instance (class level, like `MainWindow.windows`) fixes it. The `remove` path comparison is fine: the paths come from the menu, which only holds absolute paths. The Open Recent enabling after busy is plausible (the menu widget and its menu action are enabled separately); I'd need to see it on screen to be sure. Medium for the first, low for the rest.
  - Action: fix, for the sub-items where appropriate -- done: one shared list for all windows, every window's menu rebuilt on a change; `remove` makes the path absolute; Open Recent off while empty, also after a session
- **Input & dialog edge cases:**
  - RI#17: `dialogs.py` (`ask_numbers_or_extra` L312–313, L332–337) omits `below_zero=field.below_zero` and skips warnings for invalid non-empty optional positive fields.
    - claude: Not a bug. `below_zero` is documented as `ask_optional_numbers` only, and no caller of `ask_numbers_or_extra` uses it. A non-positive optional box can't get through: `accepted_number` refuses it on OK with a notice; only the live warning skips it. Nothing to do.
    - Action: ignore
  - RI#18: `place_popup` (`dialogs.py` L222–223) and `_set_default_window` (`main_window.py` L406) don't guard against `None` from `primaryScreen()`/`screenAt()`.
    - claude: Theoretical: `primaryScreen()` is None only with no display at all, and then the app couldn't show a window anyway. No action.
    - Action: ignore
  - RI#19: `axis_tool.py` (`ask_point_values` L640–647) maps any `ValueError` from `new.validate()` to `STR.AXIS_REFERENCE_SAME_VALUE`.
    - claude: In practice correct: the values come from number boxes that only accept finite numbers, so the only `ValueError` left is the 'same value' one. Showing the exception's own message would make it exact; low.
    - Action: ignore
  - RI#20: `graph_view.py` (`mouseReleaseEvent` L487) clears `_press_picked` on any button release, breaking a left-drag if the right button releases mid-drag.
    - claude: True, but it needs a right-button release in the middle of a left-button drag while picking. A `LeftButton` check is a one-line fix; low.
    - Action: ignore
- RI#21: **Geometric & numeric edge cases:**
  - claude: Mostly not applicable. The axes are always at right angles by design (one angle, see `.claude/docs/axes.md`: no skew), so `graph_angle` is right, and `validate()` rejects axes with equal values, so the zero spans can't occur (same for `y_len_px` in the overlay). `on_axes`: the docstring and the code disagree about the region past the axes' ends (the code counts below the X axis or left of the Y axis wherever it is); which one is wanted is your call. `limit_segments`: the skipped piece near 0 V is above the top of the graph for any realistic power, low. `label_drag` (a label larger than the image) and the near-vertical tick flip are real but cosmetic and unlikely. Low overall.
  - Action: assert if simple and shouldn't be possible, comment otherwise. -- done: asserts in `gauge_geometry._scales`, `overlay._draw_power_curve` (`y_len_px`) and `view_animation` (magnification); comments on the right-angle axes, `limit_segments` near 0 V, `on_axes` (docstring vs code, undecided), `label_drag._move_to`, `grid_geometry.label_style` Later: the `on_axes` docstring now matches the code (it is the test for "outside the quadrant the axes bound", as `test_labels.py` and `modes_and_menus.md` say; the axis lines count past their ends), and the comment is gone.
  - `pcg/calc/gauge_geometry.py` (`graph_angle` / `from_graph_angle`, L65–76) assumes orthogonal axes; dot-product projection stops being invertible on skewed axes. `_scales`, `slope_of`, and `theta_of` (L90, L96, L102) lack zero-span guards.
  - `pcg/calc/limit_geometry.py` (`on_axes`, L104–128) only checks `not (along_x > tolerance and along_y > tolerance)` with no upper bound on the negative side, contradicting its docstring (*"Past the ends of the axes it is not"*). `limit_segments` (L42–52) skips the first positive segment transitioning from `v <= 0` instead of clipping to `y_hi`.
  - Unguarded divisions in `pcg/ui/overlay.py` (`_draw_power_curve` L875, `a.y_len_px`) and `pcg/ui/view_animation.py` (`start` L93–102, `magnification <= 0`).
  - `pcg/ui/tools/label_drag.py` (`_move_to` L225–226) pins labels to a negative bound if `sceneBoundingRect()` exceeds the image size. `pcg/calc/grid_geometry.py` (`label_style` L69) flips `ends_at_anchor = ux < 0` across `0.0` noise on near-vertical ticks.

### Low / Duplication & Convention Drift

- RI#22: **Duplicated logic:** `operating_drag.py` duplicates `label_drag.py`'s `DragState` state machine (and calls `view.set_moving_label(True/False)` during an operating-point drag); `overlay.py` and `limit_geometry.py` separately sample `1000.0 * watts / v`; `load_line_tool.py` duplicates the `OPERATING_HIT_PIXELS` box check in `near_operating_point` and `on_operating_point`; `overlay.py` (`label_at` L973) recomputes `label_pad()` inline.
  - claude: Agree these are duplicates. The power curve sampled twice (`overlay` for drawing, `limit_geometry` for hit testing) is the one worth sharing, because the two could drift apart. The `DragState` duplication is a judgement call (the two drags differ in what they move and how they snap). Low; only if you want the cleanup.
  - Action: fix the ones you deem important. -- done: the operating point hit test (one `_on_dot` for both tests) and `label_at` using `label_pad()`; not the two power curve samplings (different jobs: drawing in pixels, hit test in data units; RI#21 comment notes the one difference) nor the two drag state machines (they move and snap differently)
- RI#23: **Minor Qt/style details:** `graph_view.py` (`_crosshair_cursor` L203–220) rebuilds a `QPixmap`/`QCursor` on every cursor update while picking; `grid_panel.py` (`PANEL_STYLE` L77–82) hard-codes light-mode text colors (`#222222`/`#555555`); `qt_timer()` and `_ShowHideWatcher` are unparented Qt objects; `document.py` uses untyped `dict` (L68) and skips `float(...)` coercion for `screen_grid_V` (L158); `display.py` (`LabelDisplay.from_dict` L135) skips `bool(...)` and `ElementDisplay.from_dict` (L107) doesn't accept `None`.
  - claude: `PANEL_STYLE` is fine: the grid panel lives inside the side panel's cream instructions section, so fixed dark text is right in dark mode too. The cursor rebuild costs a little on each move; low. The others (typing, `bool(...)` coercion on load) are fine because file validation runs first. Low or no action.
  - Action: comment each with an RI#, and TBD -- done (settled since: the `ElementDisplay.from_dict` comment explains why `data` is never None, no assert; the crosshair cursor comment is removed, as the cursor is only rebuilt when its state changes, not on mouse moves, and rebuilding follows the screen's pixel ratio) Later, the remaining TBDs settled: the side panel's show/hide watcher is owned by its panel (the list that kept them alive is gone); `PANEL_STYLE` and the drag timer keep their comments, without "TBD" (nothing to do); `file_paths` typed `dict[str, str]`; `screen_grid_V` read with `float(...)`; the `LabelDisplay.from_dict` comment kept without "TBD".
- RI#24: **`CLAUDE.md` keyword-argument rule:** Positional multi-parameter internal calls are widespread across `document.py`, `gauge_geometry.py`, `grid_geometry.py`, `dialogs.py`, `graph_view.py`, `main_window.py`, `overlay.py`, `side_panel.py`, `axis_tool.py`, `grid_tool.py`, `load_line_tool.py`, `modes.py`, and `visibility_tool.py`.
  - claude: Same as Pass 1: real and widespread. One separate mechanical commit with an enforcing test, if you still want the rule.
  - Action: fix, but don't give an RI# comment -- done: every call with positional arguments to the app's own functions in the 13 files named, `MenuEntry` included (not `QPixmap.scaled`, a Qt call, nor the `check` callback parameter)

### Pass 2 Files Opened
- `CLAUDE.md`
- `pcg/core/display.py`, `pcg/core/document.py`
- `pcg/calc/gauge_geometry.py`, `pcg/calc/grid_geometry.py`, `pcg/calc/limit_geometry.py`
- `pcg/ui/app.py`, `pcg/ui/dialogs.py`, `pcg/ui/graph_view.py`, `pcg/ui/grid_panel.py`, `pcg/ui/main_window.py`, `pcg/ui/menus.py`, `pcg/ui/overlay.py`, `pcg/ui/recent.py`, `pcg/ui/side_panel.py`, `pcg/ui/view_animation.py`
- `pcg/ui/tools/axis_tool.py`, `pcg/ui/tools/grid_tool.py`, `pcg/ui/tools/label_drag.py`, `pcg/ui/tools/load_line_tool.py`, `pcg/ui/tools/modes.py`, `pcg/ui/tools/operating_drag.py`, `pcg/ui/tools/visibility_tool.py`

---

## Pass 3 — Presentation, Strings, Remaining Core Helpers & Test Infrastructure

28 files reviewed across `pcg/presentation/`, `pcg/strings/`, `pcg/ui/` helpers, remaining `pcg/core/` modules, and the test infrastructure.

### High-Priority Bugs & Logic Issues

| RI# | Location | Issue | Suggested Fix | claude comment | Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 25 | `pcg/ui/visibility_popup.py` (`_leaves` L208–209, `_refresh` L169) | Local `_leaves(group)` is non-recursive, while `STR.VIS_ALL` and `STR.VIS_LOAD_LINES` contain only nested `Group` children. Both top-level checkboxes end up permanently disabled. | Reuse the recursive `visibility_items.leaves()` already imported in the module. | Agree, real bug, and the most useful finding. The local `_leaves` only looks at direct children, and `STR.VIS_ALL` (and `STR.VIS_LOAD_LINES`) contain only groups, so their top checkbox is always disabled. `visibility_items.leaves()` is recursive and already fits; the module imports from it but not that function. One-line fix plus a stub test. | fix -- done (the recursive `visibility_items.leaves()`; a real-Qt check that the All box is usable) |
| 26 | `pcg/ui/info_icon.py` (`show_explanation` L170–173, `InfoPopup` L61–64, `show_beside` L89–90, `hideEvent` L144–146) | Overwrites `self._popup` without `close()`/`deleteLater()`, sets cream background `Window` without setting `WindowText` (dark-mode contrast bug), doesn't guard `primaryScreen()` against `None`, and leaves `_popup` open on `hideEvent()`. | Close/delete the previous `_popup`, set `WindowText` explicitly, guard `primaryScreen()`, and hide `_popup` in `hideEvent()`. | Partly. The dark-mode point is real: the popup sets a cream `Window` but leaves `WindowText` to the system, so in dark mode it is light text on cream. Same fix as the guide window (set both). The leaked `_popup` is real but small (closed `Qt.Popup` widgets parented to the icon until it is deleted); close and `deleteLater` the old one. `primaryScreen()` None is theoretical with a display. `hideEvent`: a `Qt.Popup` closes itself on any outside click, so low. | fix dark mode problem, fix hideEvent() problem (I think I saw that happen), assert or fix others -- done: the text color is set with the background (`POPUP_TEXT`); hiding the icon closes its popup; a new click closes and deletes the old popup; `primaryScreen()` asserted |
| 27 | `pcg/presentation/graph_data.py` (`_dynamic` L237–254, `readout_warnings` L302, `readout_info` L704–720) | When `line.ac_load is not None`, `_dynamic()` ignores `operating_preview` and uses `line.operating_V()`, while sibling row builders honor `operating_preview`. In `readout_warnings()`, `_swing()` (fixed) is paired with `_small_signal_rows()` (previewed). | Pass `operating_preview` consistently into `_dynamic()` and `_swing()` so warnings match displayed readouts. | Not a bug. With an AC load line the operating point is locked (it can't be dragged or picked), so `operating_preview` is always None then and both branches give `line.operating_V()`. The branch could be simplified to always use `_operating_plate_V`, but the readouts and warnings never disagree. | comment and/or simplify -- done: both (one rule for both lines, with a comment on why) |
| 28 | `pcg/presentation/idle_hint.py` (`IDLE_HINTS` L33–44 vs. `idle_hint` L81) | `STR.HINT_LOAD_LINE_RK_DONE` can be returned by `idle_hint()` but is missing from `IDLE_HINTS`, which sizes the instructions panel height. | Add `STR.HINT_LOAD_LINE_RK_DONE` to `IDLE_HINTS`. | Not a bug: `HINT_LOAD_LINE_RK_DONE` is the empty string (nothing to do next), so it can never be the longest hint that sizes the panel. Adding it to `IDLE_HINTS` would be harmless for completeness. | add HINT_LOAD_LINE_RK_DONE for completeness -- done |
| 29 | `pcg/core/grid_rules.py` (`can_finish` L173–176) vs. `pcg/strings/domain.py` (L514) | `can_finish(count)` returns `count >= 1`, while the UI copy says `"Done keeps the points once 2 or more are accepted."` | Align either the threshold (`>= 2`) or the UI message. | Agree, real mismatch. `can_finish` is deliberately >= 1 (its docstring says one tangent already narrows the operating point band), so the wording is what is wrong: `GRID_PANEL_HELP_MARK` should say Done keeps the points once at least one is accepted. Needs your wording choice. | fix message to "Done keeps the points once 1 or more accepted" -- done, as "once 1 or more are accepted" (the "are" kept from the old text) |

### Math, Edge Cases & Minor UI Issues

- RI#30: **`pcg/core/geometry.py`:** `nice_step()` (L35) divides by zero if `target == 0`; `tick_values()` (L50–55) lets `nan`/`inf` bypass `hi - lo <= 0` and crash `math.ceil`/`floor`; `blend_view()` (L179) divides by zero if `start_scale == 0`; `default_window_size()` (L189–190) returns a negative height when `available_height < WINDOW_FRAME_HEIGHT`.
  - claude: All guarded by their inputs: axes are validated as finite and distinct, the target is a positive constant, the zoom scale is never zero, and a screen is never shorter than a title bar. No action needed, or asserts if you want them documented.
  - Action: asserts -- done (`nice_step`, `tick_values`, `blend_view`, `default_window_size`)
- RI#31: **`pcg/core/ac_load.py` & `pcg/core/electrical_limits.py`:** `parallel()` (L110–111) lacks an `a + b == 0` guard; `swing()` (L133–153) doesn't validate finite non-negative `rk_kohm` (`rk_kohm > rac` yields negative `peak_V`); `_power_off_graph()` (L59–74) assumes `watts >= 0`.
  - claude: Not bugs. `parallel` only gets Ra, RL > 0 (validated). In `swing`, `rac` already includes the unbypassed Rk (`rac_kohm`), so `rac - rk_kohm >= 0` always. `watts >= 0` is not validated on load today, which is the Pass 1 limits finding; fixing that covers it.
  - Action: assert or comment -- done: asserts (`swing`: 0 <= Rk < Rac, with a comment; `_power_off_graph`: watts > 0); `parallel` already had one (RI#5)
- RI#32: **`pcg/core/operating_params.py`:** `value_range()` (L136–143) can produce `near > far` when `zero_grid_V(line)` is within `0.1 V` of `ordered[-1].plate_V`, causing `grid_bias_at()` to return `None` and `rk_too_small()` (L219–227) to silently return `False`.
  - claude: When the zero-grid margin passes the last tangent, `value_range` returns None and the 'set by parameters' command is simply not offered, which is the right outcome. I did not reproduce the `rk_too_small` case; low, would need a test with tangents that close to 0 V grid.
  - Action: give an analysis in comment, fix if simple -- done: comments in `value_range` and `rk_too_small`; `value_range` now says near > far explicitly. `rk_too_small` returning False there is right (more tangents can find the point), so no change to it
- **`pcg/presentation/` & `pcg/strings/`:**
  - RI#33: `visibility_items.py` (`VisibilityModel.check` L291–297): `all([])` returns `Check.ON` for a group with zero settable leaves.
    - claude: Harmless: such a group's box is disabled. Low.
    - Action: ignore
  - RI#34: `window_names.py` (`window_item_texts` L25–33): deduplicates against input `names` instead of emitted `texts`, so an existing `"foo (2)"` collides with a second `"foo"`.
    - claude: True only if a file is literally named "foo (2)" while two "foo" windows are open. Cosmetic; low.
    - Action: give an analysis in comment, fix if simple -- done: fixed (a numbered text is never one already used; the number goes up until free), with tests
  - RI#35: `help_text.py` (`heading_slug` L44): consecutive spaces collapse to `"--"`.
    - claude: Intended: GitHub also turns two spaces into "--", and matching GitHub is the point of the function. No change.
    - Action: ignore
  - RI#36: `domain.py`: `_ladder_step()` (L203–211) crashes on `nan`/`inf`; `MENU_ABOUT` (L52) writes `"QT"` instead of `"Qt"`.
    - claude: `_ladder_step` only gets finite values from validated data. "QT" -> "Qt" is a real typo in the About text you wrote; worth fixing.
    - Action: assert for _ladder_step(), fix "QT" -- done
  - RI#37: `terms.py` (`article` L165): assumes non-empty `word` (`word[0]`).
    - claude: Words come from fixed choice lists (`terms.CHOICES`), none empty. No action.
    - Action: assert or ignore -- done: assert
- RI#38: **UI polish:** `pcg/ui/style.py` (`WARNING_COLOR` `#b00020`, L47) may lack contrast in dark mode; `pcg/ui/level_dialog.py` (`_LostFocus`, L43/165) creates an unparented watcher object.
  - claude: The warning red on a dark dialog may be weak, but you checked dark mode and found it acceptable. The unparented watcher is low.
  - Action: fix -- done: `style.warning_style(widget)` gives a light red in dark mode for the popups and the status bar (the readout rows keep the dark red on the cream); the focus watcher of the level popup is owned by the popup. (The stub Qt's `Dummy` got comparisons, so that a palette's lightness can be compared.)

### Test Infrastructure & `qt_stubs.py` Gaps

- RI#39: **`tests/test_layers.py`:** Skips `pcg/strings/` entirely, misses `from pcg import ui` (only checks `startswith("pcg.")`), uses non-recursive `os.listdir()`, ignores `shiboken6`/`PyQt*` and `importlib`, and opens files without `with` / `encoding="utf-8"`.
  - claude: Agree, worth tightening: `from pcg import ui` (module "pcg") is missed, and `pcg/strings` is not checked for Qt. Non-recursive listing is fine today (no sub-packages under core, calc, presentation). Low effort, low risk.
  - Action: fix using your ideas -- done: `pcg/strings` checked (imports only itself, no Qt), `from pcg import ui` counted, shiboken6 / PyQt counted as Qt, files read with `with` and UTF-8
- RI#40: **`tests/test_no_literal_text.py`:** Ignores lowercase or underscore-containing identifiers, skips `Dict`/`Set`/`NamedExpr`/`.format(...)` in sink arguments, keys allowlists by basename instead of relative path, and omits newer sinks (`ask_choice`, `ask_optional_numbers`, `ask_anyway`, `ask_signal_level`, `QCheckBox`, `drawText`).
  - claude: Valid gaps; the newer dialog helpers should be in its list of sinks. The other points are by design (keys by file name keep the exceptions short). Low to medium.
  - Action: fix using your ideas -- done: the newer popups and the widgets and painters that show text are sinks (the letter drawn as the info icon is an allowed exception)
- RI#41: **`tests/test_nested_first.py` & `tests/run_all.py`:** `test_nested_first.py` opens files without `with`/`encoding="utf-8"` and treats any leading constant expression as a docstring. `run_all.py` has no subprocess timeout, uses non-recursive `glob.glob()`, and requires an exact `"ALL OK"` suffix.
  - claude: A timeout in `run_all.py` is worth having (a hung test stalls the whole run). The rest is cosmetic for test scripts. Low.
  - Action: fix, adding the timeout -- done: `TIMEOUT_S` = 60 per script; `test_nested_first.py` reads with `with` and UTF-8, and only a string counts as a docstring
- RI#42: **`tests/qt_stubs.py`:** `Dummy.__bool__()` is always `False`, `Dummy.__getattr__`/`__call__` swallow typos and bad signatures, `QtCore.Signal` never fires callbacks, `FakeItem.scene()` always returns `1`, and `FakeImage.isNull()` is always `False`—so UI unit tests running against stubs can pass even with broken signal wiring or `None` scene checks.
  - claude: True, and by design: the stubs only make the Qt-free logic runnable; signal wiring and scene behaviour are what `tests_qt/test_real_qt.py` covers on your Mac. No action.
  - Action: ignore

### `CLAUDE.md` Style Drift
RI#43: The same pattern from the earlier passes continues here: positional arguments in multi-parameter internal calls (across `distortion_data.py`, `graph_data.py`, `idle_hint.py`, `visibility_items.py`, `level_dialog.py`, `ac_load.py`, `electrical_limits.py`, `grid_rules.py`, `operating_params.py`, `tangent_line.py`, and `domain.py`), plus minor blank-line gaps, a one-line 3-pair dict in `signal_level.py` (L57), and two single-line ternaries (`operating_params.py` L216, `electrical_limits.py` L119).
- claude: Confirmed: the one-line three-pair dict in `signal_level.py` breaks the dict rule, and `operating_params.py` L216 is a guard-plus-value ternary that CLAUDE.md asks to write as `if ...: return None`. `electrical_limits.py` L119 is borderline (a default when undefined). Fold these into the keyword-argument cleanup commit if you do it.
- Action: fix, don't give RI# comment -- done: arguments by name in every call to the app's own functions in the 11 files named; the three-pair dict in `signal_level.py` one pair per line; the two ternaries as `if` and `return`; the two missing blank lines after a `return` (in `overlay.py` and `geometry.py`, found by a scan of `pcg/`)

### Pass 3 Files Opened
- `CLAUDE.md`
- `pcg/presentation/distortion_data.py`, `pcg/presentation/graph_data.py`, `pcg/presentation/help_text.py`, `pcg/presentation/idle_hint.py`, `pcg/presentation/visibility_items.py`, `pcg/presentation/window_names.py`
- `pcg/strings/terms.py`, `pcg/strings/domain.py` (headers, helpers, L901–980), `pcg/strings/general.py` (spot-checked), `pcg/strings/help.py`
- `pcg/ui/info_icon.py`, `pcg/ui/level_dialog.py`, `pcg/ui/style.py`, `pcg/ui/visibility_popup.py`
- `pcg/core/ac_load.py`, `pcg/core/electrical_limits.py`, `pcg/core/geometry.py`, `pcg/core/grid_rules.py`, `pcg/core/grid_tangent.py`, `pcg/core/operating_params.py`, `pcg/core/shortcuts.py`, `pcg/core/signal_level.py`, `pcg/core/tangent_line.py`
- `tests/run_all.py`, `tests/qt_stubs.py`, `tests/test_layers.py`, `tests/test_no_literal_text.py`, `tests/test_nested_first.py`

---

## Suggested Fix Order (Whole Repo)

1. **Correctness & data safety first:** Fix `visibility_popup.py`'s recursive `_leaves()`, `modes.py`'s `load_line is None` branch and missing `load_line_commands` guards, `main_window.py`'s `closeEvent()` ordering, `grid_tool.py`'s stale `self.target` / `remove_point()` idle guard, `graph_view.py`'s unclamped pinch zoom, atomic writes + finite-number validation in `file_validation.py`/`files.py`, and the singular-matrix guard in `distortion.py`.
2. **UI/readout consistency & Qt leaks:** Align `operating_preview` in `graph_data.py`, `can_finish()` vs. `domain.py`, `IDLE_HINTS` in `idle_hint.py`, dark-mode colors in `info_icon.py`/`grid_panel.py`/`style.py`, and `QMenu`/`QAction`/`InfoPopup` cleanup.
3. **Guardrails & style:** Tighten `test_layers.py`, `test_no_literal_text.py`, and `qt_stubs.py` before doing a mechanical keyword-argument cleanup.

## Scope & Unverified Items
- `tests_qt/test_real_qt.py` was not opened.
- `pcg/strings/domain.py` and `pcg/strings/general.py` were not read line-by-line in full (headers, helpers, and key lines were inspected).
- Runtime execution of `tests/run_all.py`, `mypy`, and `ruff` was not performed (read-only review).

---

## Claude's summary

Checked against `main` at `5a60c62`. Most findings are accurate, but many are rated higher than they deserve, because
the review didn't see the rules that make them unreachable (grid voltages always fall along the line, axes are always
at right angles and validated, the operating point is locked while an AC load line exists, the context menu is off
while a tool is busy).

Worth fixing, in this order:
1. RI#25: `visibility_popup.py` `_leaves` not recursive: the All and Load lines checkboxes are always disabled.
2. RI#1, RI#2: file validation: non-finite numbers pass `_field_problems`; limit values may be zero or negative.
3. RI#16: recent files: one shared list instead of one per window.
4. RI#11: `grid_tool.reset()` leaving `target` set; the IDLE guard in `remove_point`.
5. RI#26: info popup text color in dark mode (set `WindowText` with the cream background).
6. RI#29: grid panel help text says 2 tangents, the code allows 1 (wording).
7. RI#14, RI#26: small leaks: the right-click `QMenu`, the Window / Open Recent `QAction`s, the replaced info popup.
8. RI#4, RI#13, RI#3: cheap safety nets: atomic save, pinch zoom clamp, pivot guard in `_solve`.
9. RI#36: "QT" should be "Qt" in the About text.

Your decision needed: RI#12 close while a grid tangent session runs (ignore the close, or ask), RI#21 `on_axes` past
the axes' ends (docstring or code), RI#7 / RI#24 / RI#43 whether the keyword-argument rule should be enforced across
the code (a large mechanical commit, about 280 calls, with the other style drift folded in).

Not bugs, no change: RI#9 `_both_lines_entries` with no load line, RI#27 `operating_preview` in `_dynamic`, RI#28
`IDLE_HINTS`, RI#17 `ask_numbers_or_extra` `below_zero`, RI#21 the skewed-axes geometry, RI#35 `heading_slug` double
hyphens, RI#31 `swing` with Rk, RI#23 `PANEL_STYLE` in dark mode, RI#42 the stub limitations.
