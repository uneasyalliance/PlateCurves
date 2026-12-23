---
paths:
  - "tests/**/*.py"
  - "tests_qt/**/*.py"
---
# Test rules

`tests/run_all.py` runs each `tests/test_*.py` as a script against a stand-in for Qt, stopping one that runs longer than
`TIMEOUT_S` (60 s) as failed; the Qt-free tests (`test_axis_calibration.py`, `test_display.py`,
`test_limit_geometry.py`, `test_grid_points.py` (except its one fake host), `test_electrical_limits.py`,
`test_file_validation.py`, `test_geometry.py`) assert PySide6 is never imported. New or substantially extended test
scripts keep going after a failed check: a `Checks` helper records the failure (file, line, message) and carries on,
stops reporting after 20 failures, prints a count, and exits non-zero at the end. (Older scripts still stop at their
first failed `assert`.)

In the test scripts (`tests/test_*.py`, `tests_qt/test_real_qt.py`) the checks are in `test_...` functions, called at
the end of the script. Each function sets up the state it uses, so it can run alone and in any order; at file level
there are only imports, values no test changes, classes, helpers and `check`. Modules of the program are changed only
with `helpers.patched` (which puts them back) or a helper built on it (`helpers.grid_popups`, and a script's own
`bench`, `drawing` or `fakes`). A helper that is used by one test may be defined inside it. In
`tests_qt/test_real_qt.py` every test runs inside `fake_ui()`, which fakes what would wait for the user, gives it new
settings and data folders and closes its windows at the end; a test gets its window from a helper (`shown_window`,
`image_window`, `axes_window`, ...).

Each test script (`tests/test_*.py`, `tests_qt/test_real_qt.py`) labels its sections with a banner, a line of `#` above
and below `## <CATEGORY> > <subcategory>`, so `grep -rn '^## GRID TANGENTS' tests tests_qt` finds every test of one
category. New tests go under a fitting banner, or get one.

Tests of wording compare against `STR.NAME` for a plain message and `STR.TEMPLATE.format(...)` with the expected values
for a template; a literal string stays only where the assembly logic itself is tested (plurals, capitals,
`background_name`).

The sandbox has no PySide6, so `tests/` use a stubbed Qt (`tests/qt_stubs.py`) and `tests_qt/test_real_qt.py` uses real
PySide6, headless.
