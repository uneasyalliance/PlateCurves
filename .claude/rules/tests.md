---
paths:
  - "tests/**/*.py"
  - "tests_qt/**/*.py"
---
# Test rules

`tests/run_all.py` runs the scripts `tests/test_*.py` against a stand-in for Qt. Read `.claude/docs/tests.md` before
adding or changing a test.

The sandbox has no PySide6, so `tests/` use a stubbed Qt (`tests/qt_stubs.py`) and `tests_qt/test_real_qt.py` uses real
PySide6, headless.
