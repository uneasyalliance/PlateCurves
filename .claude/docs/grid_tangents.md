# Grid tangents (needs a load line)
Nomenclature (user's): users see "grid voltage tangent(s)", because the curves on the image are the grid voltage for a
given plate voltage and current. Inside the code and in the file keys (`grid_tangents`) it stays "grid tangent"
(`GridTool`, `STR.GRID_*`), so the file format is unchanged. The electrical quantity stays "grid voltage".

## Data and rules
- `TangentSet` (`core/tangent_set.py`) holds the tangents of one line: `LoadLine.tangents` (DC) and
  `AcLoadLine.tangents` (AC). `marked` is a list of `GridTangent` (`grid_V`, `plate_V`, `slope_mA_per_V`: the slope of the
  plate curve at that point of the load line, in data units; the current is computed from the line, never stored),
  ordered by plate voltage, with `visible` and `labels_visible` (both True unless saved as false). The tangents are valid
  for that line only, so they go with it, without a warning.
- Rules (`grid_rules`, Qt-free): every tangent is on its line (`spans`), and going right along the line the plate
  voltages strictly increase and the grid voltages strictly decrease. Marking and adding keep to this. A file is refused
  when the plate voltages do not increase or a tangent is off the line (`grid_rules.plate_order_problem`); grid voltages
  out of order are accepted, because editing a grid voltage can save them (below). The minimum spacing on the screen
  (`GRID_MIN_SPACING`, 1 pixel) is not checked when reading a file.
- Calculations need at least `MIN_TANGENTS` = 2 tangents with the operating point between them (`operating_between`;
  on a tangent counts). Files with fewer tangents, or the operating point outside, are valid: the rule is for the
  calculations, not the file. Placing the operating point outside the tangents (any way) is allowed with an OK-only
  notice; moving, adding or removing tangents never asks. Whenever tangents and an operating point exist and the point
  is not between two, the idle hint is `STR.GRID_REQUIREMENT`.
- Axes lock: while any tangent (either line) exists the axis points can't be edited or re-picked, because the tangents'
  places depend on the axes. The right-click entries stay; choosing one shows `STR.AXES_LOCKED_BY_TANGENTS`.
- While an AC load line exists on a DC line with a cathode resistor, the DC tangents can't be changed at all (they give
  the operating point; `GridTool.locked`, `.claude/docs/operating_point.md`).

## Sessions
- A session is a `MarkingSession`, `AddingSession` or `AdjustingSession` (`grid_tool.py`, on the base
  `GridTangentSession`), held in `GridTool.session`; it is None otherwise, so there is no idle state and a new session
  starts from nothing. The class is the kind, and nothing stores the kind a second time: `GridTool` asks no session what
  kind it is, except `GridTool.marking` (for the menus). The base holds the line and the gauge and answers as the
  simplest kind does; each kind adds only its own rules and flow. `GridTool` keeps the gauge, the popups' helpers, the
  hit test, editing and removing, and forwards the finish / cancel / Esc / Enter commands to the session. Whether the
  line had no tangents before is derived, not stored.
- While a session runs only View, Help, its own Done / Cancel and Quit work (Quit cancels first), and the right-click
  menu is off. The `GraphMode` load line commands check `allowed_operations().load_line_commands` themselves too
  (RI#10), and `GridTool.remove_tangent` does nothing during a session (RI#11). `reset()` (scene cleared, mode exited,
  window closing) drops a session quietly and restores the earlier tangents.
- While marking, the operating dot stays visible and the grid labels are forced on. Marking, moving and adding never
  change the labels flag (only the visibility popup does; removing the last tangent puts it back to True).

### Marking
- Marking picks tangents left to right, at least `GRID_MIN_SPACING` screen pixels apart. Each accept opens the grid
  voltage popup up and to the right of the tangent (empty for the first two, then pre-filled with the last step; buttons
  OK, "Done selecting grid tangents", Cancel).
- Done (button, menu, Ctrl/Cmd + Enter, the popup's button) works with 1 or more tangents (`grid_rules.can_finish`; one
  already narrows the operating point's band), counting the gauge if it was moved or turned. Done with an adjusted gauge
  places it first, through the same checks and questions as Accept (the popup then has no Done button); an untouched
  gauge is only a first guess and is dropped. Done with none shows `STR.GRID_MSG_NEED_MORE`. Done with 2 or more and an
  operating point not between two of them asks `STR.GRID_OPERATING_BETWEEN` ("Done" / "Continue adding", the default).
- Done keeps the session's tangents (a new session replaces the old ones).
- Cancel is always possible: it throws away the session's tangents and brings back the earlier ones; if the session has
  tangents of its own it asks first ("Discard" / "Keep marking", the default).
- Esc steps back one level at a time: an adjusted gauge goes back to the first guess; then the last tangent placed turns
  back into an adjusted gauge at its place and angle (its grid voltage is the popup's first text when accepted again);
  with nothing placed it cancels without a question. Adding and moving have Esc and the panel's Cancel.

### Starting, and the view
- From the Load Line menu: "Mark ... grid voltage tangents..." (starts at the first guess, no zoom). From the right-click
  menus (`.claude/docs/modes_and_menus.md`):
  - "Mark ..." starts at the clicked place: the pin snaps to the nearest point of the line and counts as moved.
  - "Add ... here" is a one-click session: the gauge starts at the clicked place, the line has to be turned, and after
    the accept the popup appears, empty, showing the allowed range.
  - "Adjust this grid voltage tangent" (`GridTool.start_adjust`): the gauge starts at the stored tangent and has to be
    turned again; it slides, turns or both; the tangent stays between its neighbours and keeps its voltage.
  - All three zoom in on the gauge to `AUTO_ZOOM` times the fit size; a view already zoomed in further is only centered.
- When a new tangent starts (session start, and after each accepted one) the view slides, keeping its zoom, to put the
  guess in the middle (`GridTool.show_center`; the image limits the pan).
- A finished session (marking, adding or adjusting, DC and AC alike) zooms smoothly back to the whole image; Cancel
  leaves the zoom alone.
- Menu and keyboard zoom keep the gauge's pin still on the screen during a session (`GridTool.zoom_pivot`; a pin out of
  view is first brought to the middle). Wheel and pinch zoom about the pointer; Fit to window is unchanged. A toggle or
  other aid for seeing the labels while zoomed in is still open.
- Commands on one tangent (`start_adjust`, `edit_voltage`, `remove_tangent`) take the `GridTangent` itself, not a place
  in the list. It is found again by identity (`is`), so a hit that is out of date (the tangent was removed or replaced)
  does nothing, and an equal copy is not that tangent.

## The panel (`grid_panel.py`)
- `GridTangentPanel` lives in the instructions section of the side panel (`.claude/docs/side_panel.md`). The window makes
  it once, when the first session needs it, so a window has at most one; each `GridTool` binds it to its callbacks on its
  first session. `show_panel(setup)` takes its texts from the session class's `PanelSetup`; only marking shows Done, the
  "Tangents placed" count and the hint.
- Marking has Done (enabled from 1 tangent on; the hint says whether Done will place or skip the gauge's tangent, or what
  it needs), Cancel, Accept, the count, the hint, and always the rule for the calculations (`STR.GRID_PANEL_REQUIREMENT`).
  Adding and moving have Cancel and Accept. Accept is the default button and always enabled (problems are shown in
  popups).
- It is a table with columns Slide | Turn (`STEP_COLUMNS`) and rows of step buttons, keys (each arrow centered under its
  button) and mouse actions, tightly spaced, with no frame or title bar, and system buttons (a stylesheet flattens them).
- The panel and its buttons never keep the keyboard: buttons take no focus, the view is the focus proxy, and the view is
  focused at the start of each session, after the popup and after each button press.

## The tangent gauge (user's name for it)
- A long thin orange line (`GAUGE_*` in `style.py`, with a pale band under it so it shows on black curves) with a gap in
  the middle, drawn through the place where the crossing would go (the center, "the pin"). The user slides it along the
  load line and turns it to be tangent to the plate curve. It stays when the pointer leaves and goes when the session
  ends. It is dashed while only a guess and solid once adjusted.
- Controls (user's choices): a mouse press puts the pin at the nearest point of the line and dragging slides it;
  Space + scroll turns the line about the pin (`WHEEL_DEGREES` per notch; trackpad momentum ignored; Space + drag still
  pans); the arrow keys (left / right slide, up / down turn) and the panel's step buttons (held down they repeat) move it
  `STEP_PIXELS` = 0.5 screen pixels per step (for a turn, at the line's ends). Shift makes keys, buttons and wheel `FAST`
  (10) times faster. `GraphView.viewport_point` uses the float `viewportTransform`, not `mapFromScene`, so half-pixel
  steps are not rounded away. Plain pointer movement does nothing. There are no modes, Tab, right-click or Ctrl/Cmd mouse
  behavior and no rotate gesture.
- ACCEPT is Enter or the Accept button (a click on the view does not accept). DONE (marking) is Ctrl/Cmd + Enter or the
  Done button.
- `GridTangentSession.accept()` checks in this order: (1) `position_problem()` (not right of the last tangent, too close,
  same place, outside the neighbours when moving): a notice, the session stays open, nothing is stored. (2) a gauge not
  adjusted asks "Accept anyway" / "Keep adjusting" (the default; Esc too). Marking wants the pin moved and turned; adding
  and moving only turned (any turn key or scroll counts). "Accept anyway" stores the current angle (at right angles to
  the load line if never turned). (3) Otherwise it is stored.
- The last crossing's angle is only the next one's starting position (the first starts at right angles to the load line),
  and the next is again unmoved and unturned. In marking the next pin starts at a rough guess to the right
  (`MarkingSession.next_center`): `FIRST_GUESS` along the visible line, then `FIRST_GAP` right of the first, then
  `GAP_SHRINK` times the last gap (plate curves bunch up toward the right), never nearer than `MIN_GAP_PIXELS`, never
  beyond the right end.
- `gauge_geometry` (Qt-free): `theta` is the picture angle in (-90, 90]; `slope_of` / `theta_of` convert with the axis
  calibration (tilted and unequally scaled axes); the gauge stays within `GAUGE_LIMIT` = 89 degrees of the volts axis (a
  plate curve is never vertical). No readout of the angle (the user asked for none).

## Drawing
- `OverlayRenderer._draw_grid_tangents`: each tangent is a line along its stored slope through its place on the load
  line, `TANGENT_FRACTION` of the image height long, in IMAGE pixels (it scales with zoom like the load line; a cosmetic
  pen keeps its width). Its label (value only, a fixed size on the screen, load line color, not movable or hit-tested,
  not a `LabelSpec`) is at the end that points up the screen, moved out along the tangent but tilted at most
  `MAX_LABEL_TILT` (a constant current line gets north-northeast text); `grid_geometry` does the directions.
- To show against the dark grid curves, every tangent has a pale layer under it and every label a pale outline behind it;
  the load line itself is unchanged.

## AC load line
The AC load line (`.claude/docs/operating_point.md`) has tangents of its own, marked and handled like the DC ones; the
tool does not branch on the kind of line.
- `LineWithTangents` (`core/line_with_tangents.py`, Qt-free) is a Protocol with `DcLineWithTangents` and
  `AcLineWithTangents`, thin objects made from the `LoadLine` by `lines_with_tangents(line)` (the AC one only with an AC
  load line and an operating point). The data stays in the two `TangentSet`s. AC `spans(v)`: `v >= 0` and the AC current
  at `v` is not negative.
- Same rules, popups, panel and gauge. For both lines the swing limits, the distortion estimate and (when the DC tangents
  can't be used) the small-signal values need the operating point between two tangents; without it the Swing Limits group
  is not shown at all.
- While marking on one line the other line, its tangents and labels are hidden (display only, no flag changes;
  `GridTool.hidden_kind()`); the operating dot stays.
- Sticky: when AC tangents are first defined (none before the session, some after) the DC set's `visible` and the line's
  `interpolated_tangent_visible` are switched off. The visibility popup shows them again.
- AC tangents also lock the axis points, and "AC load line..." does nothing while they exist. Removing the AC load line
  takes its tangents with it.
- Not in this version: an interpolated AC tangent of its own (the one drawn belongs to the DC group's setting, also when
  calculated from the AC tangents: `.claude/docs/small_signal.md`).

## Editing a grid voltage (`GridTool.edit_voltage`)
- Right-click a tangent > "Edit grid voltage...": the popup with the current value, OK / Cancel, no session and no panel.
  Any finite number is accepted (the popup does not apply the neighbour range). Slope and place change only by Adjust,
  and Adjust never asks for a voltage.
- If the grid voltages are then out of order (`grid_rules.grid_order_problem`) a warning is asked (`STR.GRID_UNORDERED`,
  also used by the save warning and the idle hint; it names the line or lines; "Keep it" / "Edit again", which reopens
  the popup with what was entered). Kept, they stay out of order until edited again or removed.
- Out-of-order tangents are unusable: what calculates from a set checks `TangentSet.ordered()` or takes
  `TangentSet.calculable()` (none when out of order), so the small-signal values (unless the other line's tangents can be
  used), the interpolated tangent, the operating point solvers and the swing limits do without them. A file with such
  tangents loads (grid order is not a file error).
- Save, Save As and Save as Template first warn when either line's tangents are out of order
  (`MainWindow._confirm_tangent_order`; "Save anyway" / "Don't save"). Save As asks before the file name.
