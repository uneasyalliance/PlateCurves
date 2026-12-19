# Architecture

## Layer rules (checked by `tests/test_layers.py`)

- `core` imports only `core` (and `strings`); `calc` imports `core` and `calc`; `presentation` imports `core`, `calc` and
  `presentation`. None of them load Qt.
- `ui` and `ui.tools` may import everything. `ui.tools` imports `MainWindow` and `GraphView` only under
  `TYPE_CHECKING`: the window creates the mode, and the mode and its tools call the window back (`host`).
