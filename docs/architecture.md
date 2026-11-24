# Architecture diagrams

The diagrams are in `docs/diagrams/`: a `.dot` source for each, which is kept with the project, and the `.svg` drawn
from it, which is build output and is not part of the project zip (the two pictures below show nothing until it is built). They are drawn from the imports in
`pcg/` by `python3 docs/diagrams/make_diagrams.py` (run it from the project folder; the `.svg` files need Graphviz's
`dot` on the path, the `.dot` files do not). Run it again after changing what modules import. The numbers in the
boxes are the lines in the module. A dashed line is an import that is only for type checking (`TYPE_CHECKING`).
`runtime.dot` is drawn by hand (it is a string in the script): it is who owns and calls whom, not an import graph.

| Diagram | Shows |
|---|---|
| `layers.svg` | The layers and how many modules import across each border. `strings` (dotted lines) is imported by nearly every module and is left out of the other diagrams. |
| `core.svg` | The modules of `core` and what they import from each other. `aliases`, `constants` and `display` are at the bottom, `file_validation` and `document` at the top. |
| `calc.svg` | The modules of `calc` and the `core` modules they use. |
| `presentation.svg` | The modules of `presentation` and the `core` and `calc` modules they use. `graph_data` is the one the side panel reads. |
| `ui.svg` | The imports between the `ui` and `ui.tools` modules (`style` is left out: nearly all import it). `main_window` and `modes` are the hubs. |
| `ui_uses.svg` | Which `ui` and `ui.tools` modules use `calc` and `presentation`. |
| `runtime.svg` | The running program: `MainWindow` owns the `Document`, the view, the menus and the current mode (`EmptyMode` or `GraphMode`); the mode owns the tools; the tools call back into the window (`host.commit`, `redraw_overlays`, `update_menus`...). |

## Layer rules (checked by `tests/test_layers.py`)

- `core` imports only `core` (and `strings`); `calc` imports `core` and `calc`; `presentation` imports `core`, `calc` and
  `presentation`. None of them load Qt.
- `ui` and `ui.tools` may import everything. `ui.tools` imports `MainWindow` and `GraphView` only under
  `TYPE_CHECKING` (the dashed lines in `ui.svg`): the window creates the mode, and the mode and its tools call the
  window back (`host`).

![layers](diagrams/layers.svg)

![runtime](diagrams/runtime.svg)
