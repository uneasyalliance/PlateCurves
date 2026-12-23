# Grid tangents (needs a load line)
Nomenclature (user's): users see "grid voltage tangent(s)" (menus, popups, messages, panel text, hints), because the
curves on the image are the grid voltage for a given plate voltage and current. Inside the code, and in the file keys
(`grid_tangents`), it stays "grid tangent" (`GridTool`, `STR.GRID_*`), so the file format is unchanged. The electrical
quantity stays "grid voltage" (popup field "Grid voltage (V):", `grid_V`).
Axes lock: while any grid voltage tangent exists the axis points can't be edited or re-picked (the tangents' places
depend on the axes). The right-click entries stay; choosing one shows a notice (`STR.AXES_LOCKED_BY_TANGENTS`) and
starts nothing. Remove the grid voltage tangents first (Load Line menu).

## Data and rules
- `TangentSet` (`pcg/core/tangent_set.py`) holds the tangents of one line: `LoadLine.tangents` (DC) and `AcLoadLine.tangents` (AC). `marked: list[GridTangent]` (`grid_V`, `plate_V`, `slope_mA_per_V`: all three required and finite;
  the slope of the plate curve at that point of the load line, in data units; the current is computed from the line,
  never stored) ordered by increasing plate voltage, with `visible` and `labels_visible` (default True; a saved value is respected, an absent one means True). Saved in `load_line` as
  `grid_tangents` only when there are tangents, `grid_tangents_visible` and `grid_labels_visible` only when false. They are valid for that line only, so they go with
  it (no warning). Validation: every point on the line (`spans`), plate voltages strictly increase, grid voltages
  strictly decrease are the rules marking and adding keep. A file is refused when the plate voltages do not increase or a tangent is off the line (`grid_rules.plate_order_problem`); grid voltages out of order are accepted (a user edit may have saved them, see "Editing a grid voltage"). The minimum spacing on the screen is not checked when reading a file.
- Rule (`grid_rules`, Qt-free): going right along a load line the grid voltage falls, so grid voltages strictly decrease
  as plate voltages increase; `_allowed_range` / `grid_problem` (text like "Must be between -2 V and -4 V.") /
  `same_place` / `suggested_grid_V` / `with_tangent`. `skip` leaves out the point being moved.

## Sessions and menus
- A session (marking, adding, or moving one tangent) is a `MarkingSession`, `AddingSession` or `AdjustingSession`
  (`grid_tool.py`, dataclasses on the base `GridTangentSession`): the base holds the tool that runs it (`tool`), the line it
  works on and the gauge (center, angle, adjusted), and answers as the simplest kind does; each kind adds only what it
  needs (marking: the tangents from before, `moved`, `taken_back`, `done_shown`; moving: the tangent being moved) and its
  own rules and flow: `position_problem` (the base's `crowded(plate_V, others)` says whether a tangent is nearer than
  `GRID_MIN_SPACING` screen pixels to one of `others`), `touched`, `_adjust_warning`, `restore`, `accept` (the shared checks, then the
  kind's `_place`: ask the grid voltage and store the tangent), `escape`, `request_cancel`, `enter`, and marking's own
  `finish`, `can_finish`, `can_cancel`, `refresh_done`, `next_center`. `GridTool` keeps the gauge (slide, turn, step,
  wheel, drawing), the popups' helpers (`ask_voltage`, `slope`, `current_theta`, `show_center`, `update`,
  `end_session`, `panel`, which the sessions use; `GridTangentSession.viewport_point(plate_V)` is the session's own), the hit test, editing and removing, and forwards `_accept`, `finish`,
  `_request_cancel`, `can_finish`, `can_cancel`, `handle_escape` and `handle_enter` to the session; it asks no session
  what kind it is, except `GridTool.marking` (an `isinstance`, for the menus). The class is the kind, and nothing
  stores the kind a second time. Whether the line had no tangents before is not stored either: marking derives it from
  `saved`, adding reads its tangents before it stores the new one. `GridTool.session` holds it while it runs and is None
  otherwise (there is no idle state), so a new session always starts from nothing: no field of the last one is left.
- Menu bar rule: Load Line shows "Mark ... grid voltage tangents..." only while the line has none and "Remove ... grid voltage tangents" only while it has some (`GraphMode.load_line_menu_entries`); changing them is remove and mark again (see `.claude/docs/modes_and_menus.md`).
- Load Line > "Mark grid tangents..." (a load line exists) becomes "Done marking grid tangents" while marking. Marking picks points left to right, at least `GRID_MIN_SPACING` (1 screen pixel, `grid_tool.py`) apart in the viewport. Each accept opens
  a popup up and to the right of the tangent (empty box for the first two tangents, then the last step is pre-filled;
  buttons OK, "Done selecting grid tangents", Cancel). Ctrl/Cmd + Enter or Done keeps the session's tangents (a new session replaces the old ones) and the view zooms smoothly back to the whole image (`host.animate_to_fit()`, at the end of `GridTool.finish()`: the DC and the AC load line alike; accepting an added or adjusted tangent does the same; Cancel leaves the zoom alone).
  The requirement (user's rule, `grid_rules`): calculations need at least `MIN_TANGENTS` = 2 grid voltage tangents with
  the operating point between them (`operating_between`: within the lowest and highest plate voltage, on a tangent
  counts; `operating_misplaced(line)`: tangents and an operating point exist but it is not between). So in a marking
  session Done (button, menu, Ctrl/Cmd + Enter, the popup's Done button) works with 1 or more tangents (one already
  narrows the operating point's band; `grid_rules.can_finish`), counting the gauge if it was adjusted (`GridTool._touched()`: moved or turned; `can_finish`). Done with an adjusted gauge
  places it first, through the same checks and questions as Accept (`accept(finish=True)`; the grid voltage popup has
  no Done button then) and ends the session; an untouched gauge is only a first guess and is dropped. Done with none
  shows `STR.GRID_MSG_NEED_MORE`. Cancel (panel button or menu: `GridTool._request_cancel`) is always possible: it
  throws away the session's tangents and brings back the earlier ones; if the session has tangents of its own it asks
  first (`STR.GRID_CANCEL_DISCARD_MESSAGE`, buttons "Discard" and "Keep marking", the default). Esc (`handle_escape`)
  steps back one level at a time: an adjusted gauge goes back to the first guess (`MarkingSession._reset_to_guess`: the next place and
  the previous tangent's angle); then the last tangent placed turns back into an adjusted gauge at its place and angle
  (`MarkingSession._take_back_last`; its grid voltage is the popup's first text when it is accepted again); with nothing placed it
  cancels the session without a question. Done with 2 or more tangents and an operating point that
  is not between two of them asks `STR.GRID_OPERATING_BETWEEN` with the buttons "Done" and "Continue adding" (the
  default). The panel says the rule under its Done hint (`STR.GRID_PANEL_REQUIREMENT`); the idle hint uses `STR.GRID_REQUIREMENT`. Placing the operating point (any way) where it is not
  between two tangents (when tangents exist) is allowed, with an OK-only notice (`LoadLineTool._set_operating_point`).
  Moving, adding or removing tangents never asks: whenever the operating point is not between two tangents the idle
  hint (information panel) is `STR.GRID_REQUIREMENT` instead of the usual hint (`idle_hint`). Files with fewer
  tangents or the operating point outside are valid (the rule is for the calculations, not the file). Closing the graph
  or quitting drops a session quietly and restores the earlier tangents. Moving or adding one tangent (one-click
  sessions) keep Esc and the panel's Cancel. While marking, the operating dot stays visible and the
  grid labels are forced on. The labels flag is never changed by marking, moving or adding; only the visibility popup changes it,
  and removing the last tangent puts it back to the default (True).
- When a new tangent starts (a marking session starts, and after each accepted one) the view slides, keeping its
  zoom, to put the first guess in the middle (`GridTool.show_center` -> `MainWindow.center_view_on`; the image
  limits how far it can pan).
- The starts from the right-click menu ("Mark ... grid tangents...", "Add ... here" and "Adjust ...") also zoom in on the
  gauge, to `AUTO_ZOOM` times the fit size as when an axis point is picked (`show_center(AUTO_ZOOM)`); a view that is
  zoomed in further keeps its zoom and is only centered. The Load Line menu's "Mark ..." does not zoom.
- Afterwards: right-click a tangent = "Edit grid voltage..." (below), "Adjust this grid voltage tangent" (a one-click
  session, `GridTool.start_adjust`, an `AdjustingSession`: the gauge starts at the stored tangent and has to be turned again;
  it slides, turns or both, and no voltage popup follows; the tangent stays between its neighbours and keeps its voltage;
  this replaces the old "Move") and "Remove this
  grid tangent". Right-click the load line = "Mark grid tangents..." while there are no grid tangents (the session starts at the clicked
  place: the pin snaps to the nearest point of the line, counts as moved, and the view zooms in on it; the Load Line menu's
  item has no click and starts at the first guess), and always "Add grid
  tangent here" (a one-click session: the gauge starts at the clicked place, the line has to be turned, and after the
  accept the popup appears, empty, showing the allowed range). A tangent and the operating dot in reach together give one
  combined menu (operating items, separator, tangent items). Load Line > "Remove grid tangents".
- While a session runs (marking, moving or adding) only View, Help, Done / Cancel (as the rule above allows) and Quit work (Quit cancels first),
  and the right-click menu is off. `MenuState.busy` makes `AppMenus._set_busy` gray out File (except Quit), Open Recent
  and the Graph menu. The load line commands of `GraphMode` check `allowed_operations().load_line_commands` themselves
  too (RI#10), and `GridTool.remove_tangent` does nothing during a session (RI#11).
- The commands on one tangent (`start_adjust`, `edit_voltage`, `remove_tangent`) take the `GridTangent` itself (with the kind of
  line), from a `TangentHit`, not a place in the list. `GridTool._locate` finds it again by identity (`is`, not equality), so
  a hit that is out of date (the tangent was removed, or replaced by an adjustment or a voltage edit) finds nothing and the
  command does nothing, and an equal copy is not that tangent. Only `grid_rules` (`skip`, `insert_index`) and the code
  that changes the list speak in places; `AdjustingSession._position` gives the place of the tangent being moved.
- Apart from the above the session does not zoom; the user zooms with the View commands. While a tangent is marked, added or moved, the menu and keyboard zoom keep the gauge's pin still on the screen (`GridTool.zoom_pivot` -> `MainWindow.zoom_in/out` -> `GraphView.zoom_by(pivot=...)`; a pin out of view is first brought to the middle). The wheel and pinch zoom about the pointer as always; Fit to window is unchanged. Other modes have no pivot (`EmptyMode.zoom_pivot` is None): their candidate is the pointer. A toggle or other aid for seeing the
  labels while zoomed in is still open. The pointer is the standard arrow (`set_picking(arrow_cursor=True)`).

## The panel (`grid_panel.py`)
- `GridTangentPanel(parent, view, set_height)` lives in the instructions section of the side panel
  (`.claude/docs/side_panel.md`): the window makes it once, when the first session needs it (the `MainWindow.grid_panel`
  property, with `host.side_panel.instructions_parent()` as its parent, added with `add_instructions`), so opening graph
  after graph leaves one panel, not one per `GridTool`, and a window that never marks a tangent has none. Each tool
  makes the panel act for it with `bind(on_cancel, on_done, on_accept, on_step)` when its first session starts (until
  then the buttons do nothing). `show_panel(setup)` also measures the panel's height for that setup (once
  per setup, remembered) and passes it to `set_height` (`SidePanel.set_panel_height`) before it shows. It no longer
  floats over the graph, so it needs no placement code. It still passes the keyboard to the view (`view` is its focus
  proxy and its buttons take no focus). The old status line prompts for marking are gone: the panel carries them.
  `show_panel(setup)` with the session's `panel_setup` (a class attribute of each session class) sets its own help
  and notes text from the `PanelSetup` (`help`, `note`, and `marking`: Done, the count and the hint show;
  `test_grid_tool.py` checks only `MarkingSession` has it); marking has Done
  (`set_done_button(enabled, hint)`: enabled from 1 tangent on, counting an adjusted gauge), Cancel (always enabled), Accept, the "Tangents placed" count and a hint line ("Done will place this tangent." for an adjusted gauge, "Done will skip this tangent." for a first guess, "Done needs a tangent adjusted to a curve" while Done is disabled), then, always, the rule for the calculations on a second line (`STR.GRID_PANEL_REQUIREMENT`; the panel's notes above keep only Shift, Accept and Done); adding and moving have only Cancel and Accept. The gauge is drawn dashed (even dashes) while it is only a guess and solid once adjusted (`Gauge.adjusted`).
- The panel is a table: columns Slide | Turn (`STEP_COLUMNS`: a `StepColumn` each, with its `StepBtnDefn`s: glyph, key, direction); rows (step buttons, with no row head), Keys (each arrow centered under the button it matches: `STEP_WIDTH`, `STEP_SPACING`), Mouse ("click or drag" | "hold Space,
  scroll"). The vertical spacing is tight: none between the table's rows, the notes sit 2 px under the table, and the hint right under the count. Accept is the default button and is always enabled (problems are shown in popups, see ACCEPT below). Look: no frame or title bar (the section behind it is the background), system buttons (a
  stylesheet on a button flattens it). Its height is whatever the layout needs; the instructions section scrolls if it
  is taller than the room.
- The panel and its buttons never keep the keyboard: buttons have `NoFocus`, the panel and the buttons have the view as
  focus proxy, and `GraphView.focus_view` is called at the start of every session, after the grid-voltage popup and
  after each panel button press.

## The tangent gauge (user's name for it)
- While a grid tangent is picked, a long thin line in orange (`GAUGE_COLOR`, as wide as the load line, with a pale
  translucent band `GAUGE_HALO_*` under it as a separate item so it shows on black curves; `GAUGE_FRACTION` = 28% of
  the view's shorter side, at least `GAUGE_LEAST` = 84 px; a `GAUGE_GAP` gap in the middle) is drawn through the place where the
  crossing would go (the center, "the pin"); the user slides it along the load line and turns it to be tangent to the
  plate curve (`mode.grid_gauge()`, `redraw(gauge=)`; it stays when the pointer leaves and goes when the session ends).
- Controls (user's choices): a mouse press on the view puts the pin at the nearest point of the load line and dragging
  slides it (`GraphView.clicked` / `dragged` -> `mode.on_click / on_drag` -> `GridTool._pin`); Space + scroll turns the
  line about the pin (`GraphView.wheelEvent` while `_space_down`, `WHEEL_DEGREES` = 0.25 per notch, Shift: `FAST` = 10
  times as much, trackpad momentum ignored; Space + drag still pans); the arrow keys (left / right slide, up / down turn: `gauge_geometry.StepKind`, the one place the two kinds are named, used by `GAUGE_KEYS`, `STEP_COLUMNS` and `GridTool.step`) and the panel's step buttons
  (held down they repeat) move it in steps of `STEP_PIXELS` = 0.5 screen pixels (a turn step moves the line's ends that
  far, `gauge_geometry.end_step`), Shift = `FAST` (10) times. `GraphView.viewport_point` uses the float
  `viewportTransform`, not `mapFromScene`, because half-pixel steps must not round away. Plain pointer movement does
  nothing. There are no modes, Tab, right-click or Ctrl/Cmd mouse behavior and no rotate gesture.
- ACCEPT: Enter or the panel's Accept button (`GridTool._accept` -> `GridTangentSession.accept`; a click on the view does not accept). DONE (marking):
  Ctrl/Cmd + Enter or the Done button (`handle_enter(finish=True)`). Esc steps back (see above).
- `GridTangentSession.accept()` (Enter or the Accept button) checks in this order: (1) `position_problem()`: not to the right of
  the last tangent / too close / same place / between neighbours (moving) gives a modal popup (`dialogs.show_notice`,
  OK button); the session stays open and nothing is stored. (2) `_adjust_warning()`: a gauge that was not adjusted gives
  the question `dialogs.ask_anyway` with the buttons "Accept anyway" and "Keep adjusting" (the default; Esc is the same).
  Marking asks for the pin to have been moved (`_moved`: clicked, dragged or slid since the gauge appeared at its
  suggested start) and turned (`_adjusted`); adding and moving ask only for a turn (any turn key or scroll counts).
  "Accept anyway" stores the current angle (at right angles to the load line if it was never turned). (3) Otherwise it
  is stored. Done with an adjusted gauge runs these same steps (see above). All popup texts are in `STR` (`GRID_*`,
  `GRID_WARN_*`).
- The angle left by the previous crossing is carried over only as the starting position (the first starts at right
  angles to the load line); the next crossing is again unmoved and unturned. In a marking session the next pin starts a rough guess to
  the right (`MarkingSession.next_center`): `FIRST_GUESS` = 5% along the visible line for the first, `FIRST_GAP` = 7.5% of the line
  right of the first for the second, then `GAP_SHRINK` = 0.9 times the last gap (plate curves bunch up toward the right), never nearer than `MIN_GAP_PIXELS`,
  never beyond the right end. Add starts at the right-clicked place; Adjust starts at the stored tangent.
- `gauge_geometry` (Qt-free): the angle `theta` is the picture angle in (-90, 90]; `slope_of / theta_of` convert with
  the axis calibration (tilted and unequally scaled axes), and the gauge is kept within `GAUGE_LIMIT` = 89 degrees of
  the volts axis (a plate curve is never vertical). No readout of the angle (the user asked for none).

## Drawing
- `OverlayRenderer._draw_grid_tangents`, `redraw(grid_labels_forced=)`: each tangent is a line along its stored
  slope (`grid_geometry.tangent_direction`), through its place on the load line, `tangent_length(image
  height)` = `TANGENT_FRACTION` (8%) of the image height, in IMAGE pixels (it scales with the zoom like the axes
  and the load line; the line is a cosmetic pen, the same width at any zoom), `Z_GRID_TICK`. A label (value only, `{:g}`, `GRID_LABEL_PIXELS` = 20 viewport px, load line color,
  transparent, not movable, not hit-tested, not a `LabelSpec`) placed at the tangent's upper end (the end that points up the screen) and moved out by `GRID_LABEL_GAP` screen pixels, along the tangent but tilted at
  most `MAX_LABEL_TILT` (67.5 degrees; a constant current line gets north-northeast text); `grid_geometry` does the
  directions.
  Visibility against the dark grid curves: under every tangent is a pale layer (`GRID_HALO_COLOR`, `GRID_HALO_EXTRA` = 2 px
  wider, same dash, `Z_GRID_HALO`), and behind every label a pale outline of the same text (`GRID_LABEL_HALO_WIDTH`,
  `Z_GRID_LABEL_HALO`); the load line itself is unchanged. The layer items are in the renderer's items like the rest.
  Load line labels (DC and AC, `OverlayRenderer._draw_load_line_label`): the default place is by the line (by the middle of
  its visible part; above the right end for a constant current DC line), lifted straight off the line to its upper side (the normal pointing up the screen) by half a tangent
  length plus a grid label's height (`OverlayRenderer._label_lift`), so that it is clear of any tangent and label
  marked later, wherever. It does not depend on the tangents, and nothing moves it afterwards; the user's drag
  offset is added to this default. The label's height is a size on the screen, so it is taken as when the whole image
  fits the view (`fit_scale`, passed to `redraw` by `MainWindow._fit_scale`).
  Showing and hiding the labels is done in the visibility popup ("Grid voltage labels"); the menus have only
  "Remove grid tangents".

## Code
- `GridTool` (`grid_tool.py`, owned by `GraphMode._grid_tool`) has the states IDLE / MARKING / ADJUSTING / ADDING
  (`active` = any session, and so is `busy`; ADDING is the one-click session of "Add grid tangent here", started by
  `start_add(here)`). While a session runs the mode's `menu_state()` is the busy one, `_menu_blocked()` and
  `can_save_as()` say no, clicks go to `GridTool.on_click`, and the labels are forced via
  `mode.grid_labels_forced()` into `redraw` (the operating dot stays). Esc (`handle_escape`) and Enter
  (`handle_enter`, from `MainWindow.keyPressEvent`) work a session; `reset()` (scene cleared, mode exited, window
  closing) drops it quietly, restoring the earlier tangents. The popup is `dialogs.ask_numbers_or_extra` (`ask_numbers`
  is a wrapper) with the extra button "Done selecting grid tangents"; screen spacing is checked in viewport pixels
  (`GRID_MIN_SPACING` = 1 screen pixel, in `grid_tool.py`); right-clicking a tangent hits its line (within `GRID_HIT_PIXELS` = 4), same-place with `grid_rules.same_place`. The tool binds the window's panel on its first session (`make_panel`, the test seam).

## AC load line
The AC load line (`.claude/docs/operating_point.md`) can have grid voltage tangents of its own, marked and handled like the DC
ones; the tool does not branch on the kind of line.
- Interface (`core/line_with_tangents.py`, Qt-free): `LineWithTangents` (a Protocol: `tangents()`, `set_tangents`, `tangents_visible`,
  `labels_visible` and their setters, `line_visible`, `current_at`, `spans`, `visible_part`, `volts_at_fraction`,
  `operating_V`) with `DcLineWithTangents` and `AcLineWithTangents`, thin objects made from the
  `LoadLine` by `lines_with_tangents(line)` (the DC one, plus the AC one when there is an AC load line and an operating point). The
  data stays in the `TangentSet` of `LoadLine` (DC) and of `AcLoadLine` (`marked`, `visible`, `labels_visible`; saved with
  the AC line, see `.claude/docs/file_formats.md`). `GridTool` works on `GridTool.target`, `GridTangent` lives in
  `core/grid_tangent.py`. AC `spans(v)`: `v >= 0` and the AC current at `v` is not negative.
- Same rules (increasing plate voltage, decreasing grid voltage, `GRID_MIN_SPACING`, Done with at least one), the same
  popups, panel and gauge. The AC marking asks the same question as the DC marking when the operating point is not
  between two of the tangents (for both lines the swing limits, the distortion estimate and, when the DC tangents can't
  be used, the small-signal values all need it, and without it the Swing Limits group is not shown at all).
- Hiding while a session runs (display only, no flag changes): marking on the AC line hides the DC line, its tangents and
  labels; marking on the DC line hides the AC line, its tangents and labels (`GridTool.hidden_kind()` ->
  `Mode.grid_hidden_line()` -> `redraw(hidden_line=)`); the operating dot stays.
- Sticky: when AC tangents are first defined (none before the session, some after; marking or adding) the DC
  set's `visible` and the line's `interpolated_tangent_visible` are switched off. The visibility popup shows them again.
- Locks: AC tangents also lock the axis points (`core/activity.py`), and "Set AC Load Line" (editing RL / Rk bypass) does
  nothing while they exist. Removing the AC load line takes its tangents with it.
- Locks: while an AC load line exists on a DC line with a cathode resistor, the DC tangents can't be changed at all
  (they give the operating point; `GridTool.locked`, see `.claude/docs/operating_point.md`).
- Not in this version: an interpolated AC tangent of its own. (The small-signal values are calculated from the AC tangents
  when the DC line has no usable ones: `.claude/docs/small_signal.md`; the interpolated tangent that is then drawn is the one of the DC
  group's setting.)

## Editing a grid voltage (`GridTool.edit_voltage`)
- Right-click a tangent (either line) > "Edit grid voltage...": the grid voltage popup with the current value filled in,
  OK / Cancel, no session and no panel. Any finite number is accepted (`GridTool.ask_voltage(strict=False)`: the popup does not
  apply the neighbour range). One change is committed (`STR.GRID_MSG_VOLTAGE_EDITED`). Slope and place are changed only by
  Adjust; Adjust never asks for a voltage.
- If the grid voltages are then not in order (`grid_rules.grid_order_problem`: they must decrease as the plate voltages
  increase) a warning is asked (`STR.GRID_UNORDERED`, the one text also used by the save warning and the idle hint; it names the line or lines that are out of order, `{lines}` = "DC load line", "AC load line" or `GRID_LINES_BOTH`, and says that calculations from that line's tangents can't be done; buttons "Keep it" and "Edit again", which reopens the popup with
  what was entered). Kept, the tangents stay out of order until the user edits again or removes them.
- Everything that calculates from the DC tangents checks `TangentSet.ordered()` (`grid_rules.grid_ordered`) and takes `TangentSet.calculable()` (none
  when they are out of order), and treats out-of-order tangents as
  unusable: `tube_calc.small_signal` (so no readout values and no interpolated tangent, unless the AC line has usable tangents:
  they are used then), `operating_params` (`may_be_defined`,
  `_zero_grid_V`, `possible_plate_V_span`, the solvers). The idle hint says so (`STR.GRID_UNORDERED`). AC tangents
  are used by the swing limits, the distortion estimate and, when the DC ones can't be used, the small-signal values. A file with such tangents loads (grid order is
  not a file error).
- Saving: Save, Save As and Save as Template first warn when either line's tangents are out of order
  (`MainWindow._confirm_tangent_order`, `grid_rules.unordered_lines`; buttons "Save anyway" and "Don't save"). Save As asks
  before the file name.
