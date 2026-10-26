# The side panel (`side_panel.py`)

- A fixed-width panel (`SIDE_PANEL_WIDTH`) right of the graph, made by `with_side_panel(view, side)` as the window's
  central widget. The graph view takes any change of the window's width (`MIN_GRAPH_WIDTH` in `main_window.py` is the
  narrowest it gets); the panel keeps its width. At the first opening `default_window_size(..., side_width=)` makes the
  window as much wider as the panel, so the graph area keeps its 4:3 size (on a screen too narrow for both, the graph
  gets narrower).
- Two sections of equal height (equal stretch, each a scroll area so that neither asks for more room), no labels, each
  with its own light background (`READOUT_BACKGROUND` pale blue, `INSTRUCTIONS_BACKGROUND` pale cream):
  - **Data readout** (top): `SidePanel.set_readout(text | None)`, regular weight. `MainWindow.redraw_overlays` sets it
    every time from `graph_data.graph_data_text(doc, operating_preview)`, so it follows edits, file opening and
    closing, and the preview while the operating point is being chosen. Always shown; there is no show / hide setting
    (the former graph data label and its menu item and file field are gone). The content is in groups, separated by an
    empty line, in the order the user defines them (or the program derives them); a group with nothing to show is left
    out, and the items move up when one before them is missing: (1) the limits that are defined (hidden ones too), in
    the `ELECTRICAL_LIMITS` order (power, voltage, current): `STR.READOUT_LIMIT`; (2) the load line: `Ra` and `B+`, or
    `Constant current`; (3) the operating point (`STR.OPERATING_READOUT`, two lines `Vp`, `Ip`). Add new data as a
    group in `graph_data.py` at the place in that order where it is defined or derived.
  - **Instructions** (bottom): the prompt label (`show_prompt(text)`, `clear_prompt()`) and, while grid tangents are
    marked, moved or added, the grid tangent panel (`docs/grid_tangents.md`; it has no frame or title of its own, it
    sits on the section's background).
- The host calls tools use: `show_status_message(text)` for informational messages (what happened, what is wrong) on the
  status line; `show_prompt(text)` for what the user is asked to do now (the three axis steps, "Select new ...", "Click
  to place the operating point"), which goes to the instructions section; `clear_prompt()`. A prompt is cleared by the
  tool that showed it when it ends or is cancelled (`AxisTool.cancel`, `LoadLineTool.reset`), by `MainWindow.commit` and
  when the mode changes (`set_mode`). A status message never clears a prompt.
- The side panel never takes the keyboard: its scroll areas have `NoFocus`; the view keeps it.
