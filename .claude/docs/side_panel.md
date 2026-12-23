# The side panel (`side_panel.py`)

- A fixed-width panel (`SIDE_PANEL_WIDTH`) right of the graph, made by `with_side_panel(view, side)` as the window's
  central widget. The graph view takes any change of the window's width (`MIN_GRAPH_WIDTH` in `main_window.py` is the
  narrowest it gets); the panel keeps its width. At the first opening `default_window_size(..., side_width=)` makes the
  window as much wider as the panel, so the graph area keeps its 4:3 size (on a screen too narrow for both, the graph
  gets narrower).
- Two sections, no labels, each a scroll area on the same pale cream background. The lower (instructions) section has a
  fixed height, so it does not move while a hint or prompt comes and goes: the height of the longest hint or prompt,
  measured once at start-up (`SidePanel.fit_instructions`). While a grid session shows its panel it has the height that
  kind of session needs (`GridTangentPanel.show_panel` measures it and calls `set_panel_height`), so it changes only when
  a session starts and ends. The upper (readout) section takes the rest.
  - **Data readout** (top): `graph_data.graph_data_groups(doc, operating_preview)` gives a list of `(heading, rows)`, rows
    being `(name, value)` with the unit in the value. It is set at every redraw, so it follows edits, files and the preview
    while the operating point is being chosen; there is no show / hide setting. Each row is laid out by itself (name left,
    value right, then the info icon's place, always reserved), so a long value only takes room from its own name. When
    only values or explanations differ, the existing labels are changed in place (no flicker while dragging).
    **Warnings** (`.claude/docs/warnings.md`): a row whose value is outside a limit is red (name and value; `set_readout(warned=)`),
    its explanation says why, and the red label at the right of the status bar (`MainWindow._warning_label`) gives the text.
    **Info icons** (`ui/info_icon.py`): every value has a small light gray circled "i", painted, not a glyph. Resting the
    pointer on it for `HOVER_DELAY_MS` shows the explanation as a note that goes when the pointer leaves; clicking it
    opens a popup that stays until a click elsewhere, or until the icon is hidden (RI#26). The popup sets its own text
    color with its cream background, so it reads the same in dark mode. A value the user entered or picked says where it
    comes from; a calculated one says what it is, its formula, and the formula with this graph's numbers (just the first
    two where it can't be calculated). Division is " / "; a negative number after an operator is bracketed
    (`STR.operand`); a definition goes after "where:" on an indented line. The texts are `STR.READOUT_INFO_*`, built by
    row name (`graph_data.readout_info`), so row names are unique across groups.
    Groups, in this order, each only when it has data: the graph type (the heading alone for a triode; a pentode has the
    row "Ec2", the screen grid voltage); (1) Electrical Limits (defined ones, hidden ones too); (2) Load Line (`Ra`, `Rk`
    if any, `B+`, or `Constant current`); (3) Operating Point; (4) Small-Signal Values (`.claude/docs/small_signal.md`);
    (5) AC Load Line; (6) Swing Limits (`.claude/docs/swing_limits.md`); (7) Distortion (`.claude/docs/distortion.md`).
    Add new data as a group in `graph_data.py` at the place in that order where it is defined or derived.
  - **Instructions** (bottom): the tool's prompt or the grid tangent panel (`.claude/docs/grid_tangents.md`), and
    otherwise, only when the activity is IDLE, a hint for what to do next.

## Prompts, status messages and hints
- `show_status_message(text)` is for information (what happened, what is wrong) on the status line;
  `show_prompt(text)` for what the user is asked to do now, in the instructions section; `clear_prompt()`. A prompt is
  cleared by the tool that showed it, by `MainWindow.commit` and by a mode change; a status message never clears one.
- Status messages are for file operations and changes to the graph's data (axes, limits, load line, operating point, grid
  tangents). Display changes (show / hide, label text, place, background, font) give none: `commit()` without a message.
- The idle hint (`idle_hint`) follows the next step: open a file; define the axes; draw a load line or define limits
  (just "Draw a load line" once a limit exists); mark grid tangents or choose the operating point. Instead of the last:
  - a resistor line with a cathode resistor shows that the operating point is somewhere on the highlighted band
    (`HINT_LOAD_LINE_RK_BAND`), nothing once it is calculated, or `HINT_LOAD_LINE_RK_SMALL`;
  - tangents out of order (`STR.GRID_UNORDERED`), an operating point not between two tangents (`STR.GRID_REQUIREMENT`)
    and AC tangents still to be marked (`HINT_AC_TANGENTS`) take priority over all of these;
  - a missing distortion test level (`HINT_DISTORTION_LEVEL`) takes the place of the last hint, once the distortion can
    be estimated.
- The side panel never takes the keyboard: the view keeps it.
