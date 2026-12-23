---
paths:
  - "pcg/**/*.py"
  - "plate_curve_grapher.py"
---
# Code rules

- Calls to the app's own functions with **more than one parameter** pass arguments by name
  (including `anchored_center` and `blend_view`). Single-parameter calls stay positional, except
  the approved keeps: `message=` for `AxisTool.cancel()` and `commit()`, `step=` for
  `_show_expected_point`, `key=` for `keyboard_help_rows`. Qt/library calls stay positional
  (so `GraphView(self.scene)`). These calls stay positional too, because names add nothing to them: interchangeable
  parameters (`parallel(ra_kohm, rl_kohm)`); a number with a `UNIT_` constant (`STR.scaled(v, STR.UNIT_VOLT)`, also `given`,
  `both_units`); a `MenuEntry`'s text and slot (its other fields stay named: `enabled=`, `checked=`,
  `items=`); `_explained(STR.READOUT_INFO_..., numbers)`; `_optional(value, formatter)`; `Key(Part.X, limit.key)`
  and `Row(node, depth)`.
- **Nothing in `pcg/` exists only for tests**: no function, method or member that only tests use. Tests may use private
  names instead.
- **Public only when `pcg/` needs it**: a function, method or attribute used only inside its own module or class has a
  leading underscore (dataclass and `NamedTuple` fields that are read, Qt overrides, protocol methods and `main` keep
  their names).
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
- A constant used by one module is defined in that module (e.g. `NEAR_LINE_PIXELS` in `load_line_tool`,
  `ZOOM_MAX` in `graph_view`); `constants.py` keeps only shared ones
  (`VERSION`, `WINDOW_FRAME_HEIGHT`, `AUTO_ZOOM`; the axis unit names "Plate Volts" / "Plate milliamps" are wording, in `STR`); `MARKER_SIZE` and `PICK_CURSOR_SIZE` are in `style.py`.
- **No redundant data:** what can be computed is not stored (the operating point is its plate voltage; the current comes
  from the line).
- **How things are shown is stored with the thing it belongs to**, never in separate flags on the document, so invalid
  combinations (a label shown without its element) cannot be represented.
- **A setting outside a limit is a warning, never a refusal** (`.claude/docs/warnings.md`). Only what a calculation can't
  do without is refused (two tangents at one place, a resistor of zero or less, a grid voltage out of order while
  marking, a grid-current onset above zero, the operating point at or past 0 V grid when the tangents reach it). A value
  that can't be calculated is left out of the readout; it is not an error.
- To add a rule about what can be done when, change `allowed_operations` (`core/activity.py`) and its table test
  (`tests/test_activity.py`), nothing else.
