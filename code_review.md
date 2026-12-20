# Code Review: uneasyalliance/PlateCurves (`main` branch)

Repository: https://github.com/uneasyalliance/PlateCurves

This file compiles all findings from the three code review passes completed across the `main` branch (143 files total, ~115 Python files).

---

## Pass 1 — Configuration, Entry Point, Architecture & Core Calculation / Validation / File I/O

The project is well-structured for a ~115-file PySide6 desktop app—it enforces strict layering (`core` -> `calc` -> `presentation` -> `ui`/`ui/tools`), keeps UI layers free of Qt inside `core`/`calc`/`presentation`, uses `mypy` with `disallow_untyped_defs`, and backs conventions with custom automated tests (`test_layers.py`, `test_no_literal_text.py`, `test_unicode.py`, `test_terms.py`, `test_nested_first.py`).

### Findings

| Severity | Area & Location | Issue | Suggested Fix |
| :--- | :--- | :--- | :--- |
| **Medium** | `pcg/core/file_validation.py` (`_field_problems`), `pcg/ui/files.py` (`load_saved_document`, `write_document`) | Non-finite JSON numbers (`NaN`, `Infinity`) can pass `_field_problems()` because it calls `_is_number()` instead of `_is_finite_number()`. Python's `json.load()` accepts them by default (e.g., `float("inf") <= 0` evaluates to `False`). | Switch `_field_problems()` to `_is_finite_number()`, pass a rejecting `parse_constant` to `json.load()`, and set `allow_nan=False` in `json.dump()`. |
| **Medium** | `pcg/core/file_validation.py` (`_limit_problems`) | Validates presence and type of `limit.value_key`, but doesn't reject zero, negative, or non-finite values (unlike `ra_kohm`, `rk_kohm`, and `rl_kohm`). | Require finite, strictly positive values for electrical limits. |
| **Medium** | `pcg/calc/distortion.py` (`_solve`, `transfer`) | `transfer()` only checks `max(xs) - min(xs) <= 0` without checking for at least `degree + 1` distinct input voltages. With 3+ tangents sharing fewer distinct `input_at()` values, the normal matrix is singular and `_solve()` risks dividing by `0.0` or floating-point noise. | Guard against near-zero pivots (`abs(rows[column][column]) < eps`) in `_solve()`, and reject or reduce `degree` when `len(set(xs)) < degree + 1`. |
| **Medium** | `pcg/ui/files.py` (`write_document`) | Writes directly to the destination path with `open(path, "w", encoding="utf-8")`. A mid-write failure will truncate or corrupt an existing `.pcg` / `.pcg_tmpl` file. | Write to a temporary file in the same directory and swap atomically with `os.replace()`. |
| **Low** | `pcg/calc/tube_calc.py` (`small_signal`) | `from_curves = output_step / input_step` is guarded by `if grid_step:`, not `if input_step:`. An unusual curve slope could theoretically cancel `input_step` to `0`. | Add an explicit `if input_step:` guard (and similarly consider defensive checks for `_parallel`'s `a + b` and `_plate_V_at_grid`'s `first.grid_V - second.grid_V` in `pcg/calc/swing_limits.py`). |
| **Low** | `pcg/calc/distortion.py` (`input_peak_for_output`) | Bisection assumes `fundamental_V(curve, x)` is monotonically increasing over `[0, most_V]`. | Document the assumption explicitly or validate monotonicity when solving on distorted curves. |
| **Low** | `pcg/calc/tube_calc.py`, `pcg/calc/distortion.py` | Several internal calls with multiple parameters pass arguments positionally (e.g., `bracketing(source.tangents, plate_V)`, `_solve(normal, right)`), which diverges from the repo's `CLAUDE.md` rule requiring keyword arguments for multi-parameter internal calls. | Align those calls with keyword arguments (or add a check if you want to enforce the rule consistently). |
| **Low** | `pcg/core/file_validation.py`, `pcg/core/load_line_model.py` | Minor duplication: `_screen_grid_problems()` repeats an `isinstance(screen, (int, float))` check already covered by `_is_finite_number()`, and `ac_visible_part()` / `visible_part()` duplicate `clip_segment(...)` + `Segment(...)` conversion logic. | Simplify the redundant check and extract a small shared helper in `load_line_model.py`. |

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

| Location | Issue | Suggested Fix |
| :--- | :--- | :--- |
| `pcg/ui/tools/modes.py` (`_both_lines_entries`, L983–995) | Checks `load_line is not None and load_line.ac_load is None`; if `load_line` is `None`, execution falls into `else:` and exposes AC grid-tangent and remove-line entries with no load line present. | Guard `if self.host.doc.load_line is None: return ...` before branching on `ac_load`. |
| `pcg/ui/tools/modes.py` (L1050–1081) | `clear_load_line`, `set_operating_point_by_parameters`, `remove_operating_point`, and `remove_grid_tangents` omit the `self.allowed_operations().load_line_commands` check used by sibling methods. | Add the same `load_line_commands` guard to all four methods. |
| `pcg/ui/tools/grid_tool.py` (`reset`, L827–839; `remove_point`, L963–971) | `reset()` doesn't clear `self.target = None` (leaving `hidden_kind()` pointing at the previous document's `TangentLine`), and `remove_point()` omits the `self.state is GridState.IDLE` guard used by `start_adjust`, `edit_voltage`, and `start_add`. | Clear `self.target = None` in `reset()` and add the `IDLE` check in `remove_point()`. |
| `pcg/ui/main_window.py` (`closeEvent`, L415–423) | Calls `self.mode.reset()` *before* `self._maybe_save()`. Hitting **Cancel** on the unsaved-changes prompt still drops the active grid/axis session. | Check `self._maybe_save()` first, matching `close_file` (L337–340). |
| `pcg/ui/graph_view.py` (`viewportEvent`, L245) | `self.zoom_by(1.0 + gesture.value())` has no positive lower bound. A fast pinch with `gesture.value() <= -1.0` applies a zero/negative scale, collapsing or inverting the view and disabling subsequent `zoom_by` calls (`current <= 0`). | Clamp the factor to a safe positive minimum before calling `zoom_by`. |

### Medium / Qt Lifecycle & Edge Cases

- **Qt object accumulation:** `pcg/ui/main_window.py` (`_show_context_menu`, L755) parents `QMenu(self)` without `deleteLater()` after `exec()`. `pcg/ui/menus.py` (`_fill_window_menu` L295–303, `rebuild_recent` L308–319) calls `menu.clear()` while parenting `QAction`s to `self.window`, so Qt never deletes them (unlike `_fill_graph_menu` L384–386, which uses `removeAction` + `deleteLater()`).
- **Window/animation lifecycle (`pcg/ui/main_window.py`):** Neither `close_file` (L335–352) nor `_set_image` (L496–518) calls `self.view.stop_animation()` before clearing/replacing the scene. In `_open_saved` (L581–594), if `_set_image` or `redraw_overlays` raises, the partially initialized window stays in `MainWindow.windows`.
- **Recent files drift:** Each `MainWindow` holds its own `RecentFiles` instance (`_open_image` L562, `_open_saved` L587), so changes don't sync across open windows; `_set_busy(False)` (`menus.py` L377) re-enables **Open Recent** even when empty; `recent.py` (`remove`, L52–54) compares raw `path` instead of `os.path.abspath(path)`.
- **Input & dialog edge cases:**
  - `dialogs.py` (`ask_numbers_or_extra` L312–313, L332–337) omits `below_zero=field.below_zero` and skips warnings for invalid non-empty optional positive fields.
  - `place_popup` (`dialogs.py` L222–223) and `_set_default_window` (`main_window.py` L406) don't guard against `None` from `primaryScreen()`/`screenAt()`.
  - `axis_tool.py` (`ask_point_values` L640–647) maps any `ValueError` from `new.validate()` to `STR.AXIS_REFERENCE_SAME_VALUE`.
  - `graph_view.py` (`mouseReleaseEvent` L487) clears `_press_picked` on any button release, breaking a left-drag if the right button releases mid-drag.
- **Geometric & numeric edge cases:**
  - `pcg/calc/gauge_geometry.py` (`graph_angle` / `from_graph_angle`, L65–76) assumes orthogonal axes; dot-product projection stops being invertible on skewed axes. `_scales`, `slope_of`, and `theta_of` (L90, L96, L102) lack zero-span guards.
  - `pcg/calc/limit_geometry.py` (`on_axes`, L104–128) only checks `not (along_x > tolerance and along_y > tolerance)` with no upper bound on the negative side, contradicting its docstring (*"Past the ends of the axes it is not"*). `limit_segments` (L42–52) skips the first positive segment transitioning from `v <= 0` instead of clipping to `y_hi`.
  - Unguarded divisions in `pcg/ui/overlay.py` (`_draw_power_curve` L875, `a.y_len_px`) and `pcg/ui/view_animation.py` (`start` L93–102, `magnification <= 0`).
  - `pcg/ui/tools/label_drag.py` (`_move_to` L225–226) pins labels to a negative bound if `sceneBoundingRect()` exceeds the image size. `pcg/calc/grid_geometry.py` (`label_style` L69) flips `ends_at_anchor = ux < 0` across `0.0` noise on near-vertical ticks.

### Low / Duplication & Convention Drift

- **Duplicated logic:** `operating_drag.py` duplicates `label_drag.py`'s `DragState` state machine (and calls `view.set_moving_label(True/False)` during an operating-point drag); `overlay.py` and `limit_geometry.py` separately sample `1000.0 * watts / v`; `load_line_tool.py` duplicates the `OPERATING_HIT_PIXELS` box check in `near_operating_point` and `on_operating_point`; `overlay.py` (`label_at` L973) recomputes `label_pad()` inline.
- **Minor Qt/style details:** `graph_view.py` (`_crosshair_cursor` L203–220) rebuilds a `QPixmap`/`QCursor` on every cursor update while picking; `grid_panel.py` (`PANEL_STYLE` L77–82) hard-codes light-mode text colors (`#222222`/`#555555`); `qt_timer()` and `_ShowHideWatcher` are unparented Qt objects; `document.py` uses untyped `dict` (L68) and skips `float(...)` coercion for `screen_grid_V` (L158); `display.py` (`LabelDisplay.from_dict` L135) skips `bool(...)` and `ElementDisplay.from_dict` (L107) doesn't accept `None`.
- **`CLAUDE.md` keyword-argument rule:** Positional multi-parameter internal calls are widespread across `document.py`, `gauge_geometry.py`, `grid_geometry.py`, `dialogs.py`, `graph_view.py`, `main_window.py`, `overlay.py`, `side_panel.py`, `axis_tool.py`, `grid_tool.py`, `load_line_tool.py`, `modes.py`, and `visibility_tool.py`.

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

| Location | Issue | Suggested Fix |
| :--- | :--- | :--- |
| `pcg/ui/visibility_popup.py` (`_leaves` L208–209, `_refresh` L169) | Local `_leaves(group)` is non-recursive, while `STR.VIS_ALL` and `STR.VIS_LOAD_LINES` contain only nested `Group` children. Both top-level checkboxes end up permanently disabled. | Reuse the recursive `visibility_items.leaves()` already imported in the module. |
| `pcg/ui/info_icon.py` (`show_explanation` L170–173, `InfoPopup` L61–64, `show_beside` L89–90, `hideEvent` L144–146) | Overwrites `self._popup` without `close()`/`deleteLater()`, sets cream background `Window` without setting `WindowText` (dark-mode contrast bug), doesn't guard `primaryScreen()` against `None`, and leaves `_popup` open on `hideEvent()`. | Close/delete the previous `_popup`, set `WindowText` explicitly, guard `primaryScreen()`, and hide `_popup` in `hideEvent()`. |
| `pcg/presentation/graph_data.py` (`_dynamic` L237–254, `readout_warnings` L302, `readout_info` L704–720) | When `line.ac_load is not None`, `_dynamic()` ignores `operating_preview` and uses `line.operating_V()`, while sibling row builders honor `operating_preview`. In `readout_warnings()`, `_swing()` (fixed) is paired with `_small_signal_rows()` (previewed). | Pass `operating_preview` consistently into `_dynamic()` and `_swing()` so warnings match displayed readouts. |
| `pcg/presentation/idle_hint.py` (`IDLE_HINTS` L33–44 vs. `idle_hint` L81) | `STR.HINT_LOAD_LINE_RK_DONE` can be returned by `idle_hint()` but is missing from `IDLE_HINTS`, which sizes the instructions panel height. | Add `STR.HINT_LOAD_LINE_RK_DONE` to `IDLE_HINTS`. |
| `pcg/core/grid_rules.py` (`can_finish` L173–176) vs. `pcg/strings/domain.py` (L514) | `can_finish(count)` returns `count >= 1`, while the UI copy says `"Done keeps the points once 2 or more are accepted."` | Align either the threshold (`>= 2`) or the UI message. |

### Math, Edge Cases & Minor UI Issues

- **`pcg/core/geometry.py`:** `nice_step()` (L35) divides by zero if `target == 0`; `tick_values()` (L50–55) lets `nan`/`inf` bypass `hi - lo <= 0` and crash `math.ceil`/`floor`; `blend_view()` (L179) divides by zero if `start_scale == 0`; `default_window_size()` (L189–190) returns a negative height when `available_height < WINDOW_FRAME_HEIGHT`.
- **`pcg/core/ac_load.py` & `pcg/core/electrical_limits.py`:** `parallel()` (L110–111) lacks an `a + b == 0` guard; `swing()` (L133–153) doesn't validate finite non-negative `rk_kohm` (`rk_kohm > rac` yields negative `peak_V`); `_power_off_graph()` (L59–74) assumes `watts >= 0`.
- **`pcg/core/operating_params.py`:** `value_range()` (L136–143) can produce `near > far` when `zero_grid_V(line)` is within `0.1 V` of `ordered[-1].plate_V`, causing `grid_bias_at()` to return `None` and `rk_too_small()` (L219–227) to silently return `False`.
- **`pcg/presentation/` & `pcg/strings/`:**
  - `visibility_items.py` (`VisibilityModel.check` L291–297): `all([])` returns `Check.ON` for a group with zero settable leaves.
  - `window_names.py` (`window_item_texts` L25–33): deduplicates against input `names` instead of emitted `texts`, so an existing `"foo (2)"` collides with a second `"foo"`.
  - `help_text.py` (`heading_slug` L44): consecutive spaces collapse to `"--"`.
  - `domain.py`: `_ladder_step()` (L203–211) crashes on `nan`/`inf`; `MENU_ABOUT` (L52) writes `"QT"` instead of `"Qt"`.
  - `terms.py` (`article` L165): assumes non-empty `word` (`word[0]`).
- **UI polish:** `pcg/ui/style.py` (`WARNING_COLOR` `#b00020`, L47) may lack contrast in dark mode; `pcg/ui/level_dialog.py` (`_LostFocus`, L43/165) creates an unparented watcher object.

### Test Infrastructure & `qt_stubs.py` Gaps

- **`tests/test_layers.py`:** Skips `pcg/strings/` entirely, misses `from pcg import ui` (only checks `startswith("pcg.")`), uses non-recursive `os.listdir()`, ignores `shiboken6`/`PyQt*` and `importlib`, and opens files without `with` / `encoding="utf-8"`.
- **`tests/test_no_literal_text.py`:** Ignores lowercase or underscore-containing identifiers, skips `Dict`/`Set`/`NamedExpr`/`.format(...)` in sink arguments, keys allowlists by basename instead of relative path, and omits newer sinks (`ask_choice`, `ask_optional_numbers`, `ask_anyway`, `ask_signal_level`, `QCheckBox`, `drawText`).
- **`tests/test_nested_first.py` & `tests/run_all.py`:** `test_nested_first.py` opens files without `with`/`encoding="utf-8"` and treats any leading constant expression as a docstring. `run_all.py` has no subprocess timeout, uses non-recursive `glob.glob()`, and requires an exact `"ALL OK"` suffix.
- **`tests/qt_stubs.py`:** `Dummy.__bool__()` is always `False`, `Dummy.__getattr__`/`__call__` swallow typos and bad signatures, `QtCore.Signal` never fires callbacks, `FakeItem.scene()` always returns `1`, and `FakeImage.isNull()` is always `False`—so UI unit tests running against stubs can pass even with broken signal wiring or `None` scene checks.

### `CLAUDE.md` Style Drift
The same pattern from the earlier passes continues here: positional arguments in multi-parameter internal calls (across `distortion_data.py`, `graph_data.py`, `idle_hint.py`, `visibility_items.py`, `level_dialog.py`, `ac_load.py`, `electrical_limits.py`, `grid_rules.py`, `operating_params.py`, `tangent_line.py`, and `domain.py`), plus minor blank-line gaps, a one-line 3-pair dict in `signal_level.py` (L57), and two single-line ternaries (`operating_params.py` L216, `electrical_limits.py` L119).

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
