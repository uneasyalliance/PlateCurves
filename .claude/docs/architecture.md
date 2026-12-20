# Architecture

## Layer rules (checked by `tests/test_layers.py`)

- `core` imports only `core` (and `strings`); `calc` imports `core` and `calc`; `presentation` imports `core`, `calc` and
  `presentation`; `strings` (the wording) imports only `strings`, and every package may use it. None of these four
  load Qt: any of PySide6, shiboken6, PyQt5 or PyQt6 counts, imported directly or through another module, and
  `from pcg import ui` counts as importing `ui` (RI#39).
- `ui` and `ui.tools` may import everything. `ui.tools` imports `MainWindow` and `GraphView` only under
  `TYPE_CHECKING`: the window creates the mode, and the mode and its tools call the window back (`host`).
