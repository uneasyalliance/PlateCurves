# The side panel (`side_panel.py`)

- A fixed-width panel (`SIDE_PANEL_WIDTH`) right of the graph, made by `with_side_panel(view, side)` as the window's
  central widget. The graph view takes any change of the window's width (`MIN_GRAPH_WIDTH` in `main_window.py` is the
  narrowest it gets); the panel keeps its width. At the first opening `default_window_size(..., side_width=)` makes the
  window as much wider as the panel, so the graph area keeps its 4:3 size (on a screen too narrow for both, the graph
  gets narrower).
- Two sections, no labels, each a scroll area (so neither asks for more room) on the same pale cream background
  (`BACKGROUND`). The lower (instructions) section has a fixed height, so it does not change while a hint, prompt or session runs: while a
  tool's own panel is showing (the grid tangent panel during a session, found by a show / hide event filter on the panels
  added with `add_instructions`) the height that panel needs for that session; otherwise the height of the longest hint
  or prompt (`idle_hint.IDLE_HINTS`, `axis_tool.all_prompts()`, `OPERATING_PICK_PROMPT`: `main_window.instruction_texts()`),
  measured once at start-up by `SidePanel.fit_instructions` (called by `MainWindow._fit_instructions`). The panel's height
  is set by the panel itself: `GridTangentPanel.show_panel(setup)` measures the setup (kind of session) it is shown for
  (marking with the longest hint under Done and the widest count; adding and moving have no count or hint, so they are
  shorter), remembers it for that setup, and calls `SidePanel.set_panel_height` before it shows, so the section changes
  height only when a session starts and ends. The width is `INSTRUCTIONS_INNER_WIDTH`. The upper (readout) section takes all the rest of the height. Both have the same side margins
  (`SECTION_MARGIN`, 8 px):
  - **Data readout** (top): its first group is the graph type ("Triode Plate Curves" / "Pentode Plate Curves", from
    `Document.graph_type`; `graph_data._graph_type_rows`; the heading alone for a triode, and for a pentode the row
    "Ec2", the screen grid voltage, with an info icon; no group without a type). `SidePanel.set_readout(groups, info)`. `MainWindow.redraw_overlays` sets it every time from
    `graph_data.graph_data_groups(doc, operating_preview)` (a list of `(heading, rows)`, rows are `(name, value)`;
    units are in the value, e.g. "12.5 W"), so it follows edits, file opening and closing, and the preview while the
    operating point is being chosen. Always shown; there is no show / hide setting. Each group is a bold heading
    (`QLabel#heading`) above its rows; every row is laid out by itself (`QHBoxLayout`: the name left, the value
    right-aligned, regular weight, then the info icon's place, always reserved so that the values line up), so a long
    value only takes room from its own row's name and never moves the other rows; nothing is done when the
    content is the same, and when only values or explanations differ (the rows are the same) the existing labels and
    icons are changed in place (no flicker while the operating point is dragged); the tables are rebuilt only when the
    rows changed. The groups and tables use `QSizePolicy.Ignored` horizontally, so the panel's width rules and a long
    value can't push the right-aligned numbers and icons sideways. The long labels (and the longest rows, with their value and icon) need the room: the margin is small.
    **Warnings** (`.claude/docs/warnings.md`): a row whose value is outside a limit is red (name and value; `set_readout(warned=)`),
    its explanation says why, and the red label at the right of the status bar (`MainWindow.warning_label`) gives the text.
    **Info icons** (`pcg/ui/info_icon.py`): every value has a small circled "i" (`InfoIcon`, painted by hand, not a glyph,
    light gray, `ICON_COLOR`, its own definition) in the third column. Resting the pointer on the icon for `HOVER_DELAY_MS` (400 ms) shows the explanation as a note (`InfoPopup` with
    `hover=True`: a tooltip window, no focus, the pointer passes through it) in the same place as the click popup
    (`show_beside`: below the icon, its right edge under the icon's, or above it if there is no room); it goes when the pointer leaves the icon (or the icon is
    hidden or rebuilt), and is cancelled if the pointer leaves before the delay. Clicking the icon opens an `InfoPopup`
    (a Qt popup window, so a click elsewhere closes it) instead, which stays; no note shows while it is
    open. A new click closes the one before, and hiding the icon closes it (RI#26). The popup sets its text color
    (`POPUP_TEXT`) with its cream background, so it reads the same in dark mode. Either way: the row's name in bold and the explanation. A value the user entered or
    picked (the limits, Ra, B+, Constant current, Eb) says where it comes from; a calculated one (Ib and the Small-Signal
    Values) says what it is, its formula, and the formula with this graph's numbers in it (just the first two where a
    value can't be calculated). In the formulas division is " / ", a negative number that starts the expression or a
    bracketed part has no brackets and one after an operator does (`STR.operand`), and a formula with a definition
    (Ec) puts it after "where:" on an indented line. The texts are `STR.READOUT_INFO_*`;
    `graph_data.readout_info(doc, operating_preview)` builds them by row name (so the names are unique across groups)
    and `set_readout` shows an icon for each row whose name is in that dict. Tests read the icons back with
    `readout_info_icons()`. Groups, in this order, each only when it has data:
    (1) Electrical Limits (the limits that are defined, hidden ones too, in the `ELECTRICAL_LIMITS` order: Max power,
    Max voltage, Max current); (2) Load Line (`Ra`, `Rk` only when the line has one, `B+`, or `Constant current`); (3) Operating Point (`Eb`, `Ib`, from
    `LoadLine.readout_rows`); (4) Small-Signal Values (only when the operating point is between two grid voltage
    tangents; see `.claude/docs/small_signal.md`); (5) AC Load Line; (6) Swing Limits (the dynamic line's tangents; see
    `.claude/docs/swing_limits.md`); (7) Distortion (an estimate for the test level; see `.claude/docs/distortion.md`). Texts are `STR.READOUT_*`. Add new data as a group in `graph_data.py` at the place in
    that order where it is defined or derived. Tests read it back with `readout_groups()` and
    `readout_headings_bold()`.
  - **Instructions** (bottom): the prompt label (`show_prompt(text)`, `clear_prompt()`) and, while grid tangents are
    marked, moved or added, the grid tangent panel (`.claude/docs/grid_tangents.md`; it has no frame or title of its own, it
    sits on the section's background).
- The host calls tools use: `show_status_message(text)` for informational messages (what happened, what is wrong) on the
  status line; `show_prompt(text)` for what the user is asked to do now (the three axis steps, "Select new ...", "Click
  to place the operating point"), which goes to the instructions section; `clear_prompt()`. A prompt is cleared by the
  tool that showed it when it ends or is cancelled (`AxisTool.cancel`, `LoadLineTool.reset`), by `MainWindow.commit` and
  when the mode changes (`set_mode`). A status message never clears a prompt.
  Status messages are for file operations and changes to the graph's data (axes, limits, load line, operating point,
  grid tangents). Display changes (showing or hiding something, label text, place, background or font) give none:
  they call `commit()` without a message.
- The side panel never takes the keyboard: its scroll areas have `NoFocus`; the view keeps it.

- The instructions section shows the active tool's prompt; with none, and only when the activity is IDLE, it shows the hint for what to do next (`idle_hint`, `SidePanel.set_hint`). See `.claude/docs/modes_and_menus.md`. When grid voltage tangents and an operating point exist but it is not between two tangents, the hint is the requirement (`STR.GRID_REQUIREMENT`) instead.
