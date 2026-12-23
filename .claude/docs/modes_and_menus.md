# Modes and menus
- Modes: `EMPTY` (no file open) and `GRAPH` (a graph is open: opened from an image, a template or a `.pcg`). There is no
  "Template mode" and no stage the work moves through: `GraphMode` owns all the tools (`_axis_tool`, `_load_lines`,
  `_grid_tool`) and what can be done follows from what the document has (axes -> limits and a load line; a load line ->
  grid tangents and an operating point; grid tangents and the operating point can come in either order, and an operating
  point set by parameters needs at least two grid tangents). `Document.modified` drives the "(modified)" title suffix.
  The Load Line menu, like the Graph menu, is plain data: `GraphMode.load_line_menu_entries()` builds its `MenuEntry`
  list on every update (which items there are, which are grayed out, and the mode method each one calls), in groups
  separated by lines: the DC load line, the operating point, the AC load line and the distortion test level, the DC grid
  voltage tangents (with Done / Cancel while marking), the AC grid voltage tangents.
  Load Line > "Distortion test level..." (enabled when the distortion can be estimated, i.e. the dynamic line has 3+ grid voltage tangents and there is an operating point) opens the test level popup; see `.claude/docs/distortion.md`.
  **One item for each thing in the menu bar.** For the DC load line, the AC load line, the DC grid voltage tangents and the
  AC grid voltage tangents the Load Line menu has only an Add item while the thing is absent, or only a Remove item while it
  is present; it is grayed out when it can't be done for other reasons, for example "AC load line..." without an operating
  point. "Draw DC Load Line" is a submenu (resistor, resistor with Rk, constant current). There is one load line of each
  kind: to change a line or its tangents the user removes it and adds it again (drawing over a line, and changing the AC
  load line in place, are gone; with them the old "Replace DC Load Line" question). The operating point is not affected: it
  keeps Select / Set by parameters / Set for maximum swing / Remove, and the distortion test level keeps its item.
  The AC load line (menu items "AC load line..." / "Remove AC load line") is
  available once an operating point exists (see `.claude/docs/operating_point.md`). Its grid voltage tangents have their own
  Load Line items, "Mark AC grid voltage tangents..." (there while nothing is being marked and it has none; enabled with an
  AC load line) and "Remove AC grid voltage tangents", and a right-click menu of the
  AC line (where it alone is under the pointer, see "a load line" below; `GraphMode._ac_load_line_entries`): Mark AC grid
  voltage tangents... (only while it has none, starting at the click), Add AC grid voltage tangent here, Remove AC load line,
  then a separator and "Visibility..." (see below). An AC tangent has the usual Edit grid voltage / Adjust / Remove entries (`GridTool.nearest_point` returns a
  `TangentHit`: which line, and the tangent itself). "Draw DC Load Line" is off (`AllowedOperations.draw_load_line`) while a DC load line exists (with it its AC load line). See `.claude/docs/grid_tangents.md` > AC load line. Wording that exists for both lines is one text with a parameter (`strings/domain.py`): `MENU_REMOVE_LINE` / `LINE_MSG_REMOVED` take `line` (`LINE_DC` = "DC load line", `LINE_AC`); `MENU_GRID_MARK` / `MENU_GRID_ADD` / `MENU_GRID_REMOVE_ALL` take `kind` (`LINE_KIND_DC` = "DC", `LINE_KIND_AC`). The tests build the texts in `tests/helpers.py`. Things are "removed", never "deleted", in the user's wording.
- Menus are really added to / removed from the menu bar per mode (hiding top-level menus is unreliable;
  `AppMenus._refresh_menubar`, the rules are the mode's `menu_state()`): File always; Graph when a graph is open (its
  items are rebuilt from the mode's `graph_menu_entries()` on every update: "Visibility..." (`GraphMode._edit_visibility`, the visibility popup in `.claude/docs/display_data.md`; "Define axes"
  instead while there are no axes), then "Electrical limits..." (one item for all three; grayed out without axes),
  then "Change all labels background" (in the right-click menu "Add label here..." comes first of the two); showing and hiding is done in the visibility popup);
  Load Line once the axes are defined; View when a file is open; Help always. Submenus use a disabled stand-in
  item to gray out reliably. "Remove DC load line" (Load Line menu and the load line's right-click menu) is one
  command.
- Importing an image first asks for the type of graph (`dialogs.ask_choice`: "Triode Plate Curves" or "Pentode Plate Curves", with the image shown scaled down above the choices, nothing
  preselected, and for the pentode a "Screen Grid Voltage" box that appears and must hold a positive number);
  cancelling or Esc imports nothing. The choice is `Document.graph_type`, saved in every file.
- File menu: New Window (Ctrl+N), Import graph image, Load graph template, Open graph, Open Recent, Save, Save As,
  Save as Template, Close, Quit. Save and Save As write `.pcg`; Save as Template writes `.pcg_tmpl` (see `.claude/docs/file_formats.md`). They are
  enabled when the graph has axes and no grid tangent session runs. Opening a template starts an untitled graph;
  a changed freshly imported image is also "(Untitled)" (`GraphMode.document_modified`). Save writes silently once
  the file has a name; Save As warns before replacing an existing file. Closing or quitting with unsaved changes asks
  first (Save / Discard / Cancel); drawing a load line never asks anything. Closing a window while something is in
  progress (grid tangents being marked, a point being picked) drops it only on the way out: just before saving (so it
  is not saved half done, `_maybe_save(before_save=)`) and when the window closes; Cancel leaves it as it was (RI#12).
  Close (`close_file`) and opening another image stop a zoom or pan animation under way (RI#15).
- Several windows: every window is a `MainWindow` with its own graph (`MainWindow.windows` lists them). Opening an image,
  template or graph (also from Open Recent) fills the current window if it is empty and otherwise opens a new window
  (`_graph_window`, moved `NEW_WINDOW_OFFSET` pixels right and down), so nothing is replaced and nothing is asked about
  saving. A saved graph file that is already open in a window is not opened again: that window is brought forward,
  and the window the attempt came from is closed if it is empty (`_window_with_file`; templates are always new graphs). New Window opens an empty window. Close empties one window;
  closing a window asks about that window's changes only; Quit (`quit_all`) closes every window, each asking for its
  own; the program ends with the last window. The recent-files list is shared: one `RecentFiles`
  (`MainWindow._shared_recent`), and every change rebuilds Open Recent in every window (`_refresh_recent_menus`, RI#16).
  Open Recent is off while it is empty and during a grid tangent session (`AppMenus._update_recent_enabled`). The
  actions of the Window and Open Recent menus belong to their menu, and a right-click menu is deleted after use
  (RI#14). The Window menu (between View and Help,
  `AppMenus.refresh_window_menu`) is on the menu bar only while there are several windows; it lists them (`MainWindow.window_name`,
  numbered when names repeat, `presentation/window_names.py`), the window it belongs to checked, and choosing one brings it forward.
- Activity (`pcg/core/activity.py`, Qt-free): `Activity` is IDLE, PICKING_AXES, CHOOSING_OPERATING_POINT, GRID_SESSION or
  EDITING_VISIBILITY;
  `GraphMode.activity()` computes it from the tools (nothing is stored twice). `allowed_operations(doc, image_open,
  activity)` returns the frozen `AllowedOperations` (save, close, define_axes, axis_points_lock_reason,
  draw_load_line, load_line_commands, context_menu). `GraphMode._allowed_operations()` is the one
  source for the menus (`menu_state`, including `busy`), the commands (a command refuses when not allowed), the
  right-click menu and label dragging, `can_save_as` and the idle hint. While not IDLE only that activity's own
  finish/cancel, View, Help and Quit work: Open/Recent, Save*, Close, the Graph menu, the Load Line items and the
  right-click menu are disabled. When IDLE the document decides (axes -> edit/draw/save; load line -> its commands;
  grid voltage tangents -> axis points locked). Clicks, hover and Esc are routed by activity (grid session ->
  grid tool, choosing operating point -> load line tool, picking axes -> axis tool, idle -> default hover); the tools
  call `host.update_menus()` when picking starts or stops. To add a rule: change `allowed_operations` and its table test
  (`tests/test_activity.py`), nothing else.
- The instructions section of the side panel shows the tool's prompt, or while there is none a hint for what to do
  next (`idle_hint(doc, image_open)`: no file / no axes / axes / load line; `SidePanel.set_hint`, set by
  `MainWindow._update_side_panel` whenever the overlays are redrawn or the mode changes; hidden while a grid session
  shows its own panel). The hint is shown only when the activity is IDLE. Wording: no file "Open a graph, a graph
  template, or plate curve graph image"; no axes "Define graph axes"; axes only "Draw a load line or define electrical
  limits"; load line "Mark grid voltage tangents, or choose the operating point" (the limits are not mentioned once a load line exists; with axes only the hint is "Draw a load line or define electrical limits", and just "Draw a load line" (`HINT_AXES_LIMITED`) as soon as any limit is defined). With a cathode resistor: the band hint (`HINT_LOAD_LINE_RK_BAND`: the operating point is somewhere on the highlighted part of the line and will be calculated once grid voltage tangents are marked on both sides of where it will be) until the point is calculated, then empty (`HINT_LOAD_LINE_RK_DONE`), or `HINT_LOAD_LINE_RK_SMALL` when Rk is too small (see `.claude/docs/operating_point.md`). The band hint is shown only for a resistor line with a cathode resistor, no operating point yet, an Rk that is not too small, and none of the higher-priority hints (grid order, a misplaced operating point, AC tangents).
- Electrical limits (`electrical_limits.py`, one table `ELECTRICAL_LIMITS`): max plate dissipation (a curve,
  I = 1000 P / V), max plate voltage (a vertical line) and max plate current (a horizontal line), each with a value
  and a visible flag in the `Document` and the files (the file keys and the internal keys `power`, `voltage`,
  `current` are unchanged). They are set from ONE popup, "Graph > Electrical limits..." (`GraphMode._edit_limits`,
  `dialogs.ask_optional_numbers`): three boxes, each starting with the limit's current value or empty; an empty box
  is no limit. A fourth box, "Grid current starts at (V)" (`Document.grid_current_V`, zero or below; `NumberField.below_zero`),
  is not a limit: empty is the default (-1 V); see `.claude/docs/swing_limits.md`. On OK what changed is applied: a new or changed value is defined and shown (a moved label keeps its
  place), a cleared box removes the limit, an unchanged value is left alone (a hidden limit stays hidden). One status
  message joins the per-limit messages. A new or changed value that would be completely off the graph
  (`ElectricalLimit.problem`) is allowed after a warning popup (`dialogs.ask_anyway`) naming each such limit, with
  "Set anyway" and "Back" (Back returns to the popup with what was entered; Esc also means Back): an off-graph limit is
  kept, written to the file and shown in the readout, but nothing is drawn for it. Showing and hiding a limit is done in
  the visibility popup (there is no menu item for one limit); Remove (right-click menu) works on one limit at a time
  (`_remove_limit`). Wording: "curve" for dissipation, "line" for voltage and current ("Remove max plate voltage").
- Right click anywhere on the image; the first match wins (`GraphMode.context_menu_entries`):
  1. the **operating point** (`LoadLineTool.on_operating_point`: within `OPERATING_HIT_PIXELS` of the dot; with the dot
     hidden it is still a hit while the DC line is shown and an AC load line exists and is shown): the combined menu below;
  2. a **label** (`GraphLabels.label_at`, which gives the `LabelSpec` that was drawn there);
  3. a **grid tangent tick** (see `.claude/docs/grid_tangents.md`);
  4. an **axis point** (`NEAR_RADIUS`): "Edit <point>", "Select new <point>", a separator and "Visibility..." (Axes);
  5. a **load line**: `LoadLineTool.lines_at`: a line counts when the pointer is within `NEAR_LINE_PIXELS` (5 screen
     pixels, as far as the glow reaches) of its drawn part; where both do, the nearer one, or both when neither is nearer
     by `SAME_PLACE_PIXELS` (a line width: they are drawn on top of each other there, as with similar slopes near the
     operating point). The DC line's menu, the AC line's menu, or for both one menu of both lines'
     commands (`_both_lines_entries`, the operating point menu without its operating point group);
  6. the **axes** (`limit_geometry.on_or_outside_axes`: the axes are taken to run from the origin through their end points
     and on without limit: within `NEAR_LIMIT_PIXELS` of either, or left of the Y axis or below the X axis, but not in the
     rest of the quadrant they bound, past their ends included; whether or not the axis items are shown):
     "Visibility..." (Axes), "Add label here...", "Change all labels background";
  7. a **limit** curve or line (`limit_geometry.nearest_limit`, `NEAR_LIMIT_PIXELS`): "Remove <limit>", a separator and
     "Visibility..." (Electrical limits);
  8. otherwise the **general menu** (the Graph menu's `graph_menu_entries()` list, same grayed-out items, built by
     `menus.add_entries`, with "Add label here..." above "Change all labels background").
  There is no menu while picking or during a grid tangent session. The menus have no item that hides or shows one
  thing: that is all in the visibility popup, reached by the "Visibility..." entry that ends each menu.
  - "Visibility..." in a right-click menu opens the visibility popup with only the group that belongs to what was clicked
    (`VisibilityModel(doc, Section)`; `GraphMode._edit_visibility(section, near)`, `_visibility_entry`): `Section.AXES`
    (an axis point, the axes, an axis title: lines, numbers, labels of both axes), `Section.LIMITS` (a limit or a limit's
    label), `Section.DC` / `Section.AC` (the DC or AC load line or its label: line, label, operating point, grid tangents,
    interpolated, grid labels) and `Section.LOAD_LINES` (the operating point's menu: both load line groups under one
    "Load lines" row). The popup is placed with its corner at the click (kept on the screen) instead of over the side
    panel (`VisibilityPopup(near=)`). It is the same live popup (OK / Cancel / Esc as before). Entries are
    `menu_entry.MenuEntry` tuples (text, slot, enabled, checked, items).
  - DC load line menu: Set operating point and (when the grid tangents give it) Set operating point for maximum swing
    while the point is chosen, or the disabled "Operating point (locked by the AC load line)" once an AC load line
    exists; Mark DC grid voltage tangents... (only while there are none, starting at the click); Add DC grid voltage
    tangent here; Remove DC load line (disabled while the AC load line exists); a separator; Visibility... (DC). With a
    cathode resistor and an AC load line, Mark and Add are disabled, as are "Remove DC grid voltage tangents" and the
    Edit / Adjust / Remove entries of a DC tangent (the dot's menu leaves the disabled ones out).
  - AC load line menu: Mark AC grid voltage tangents... (only while there are none), Add AC grid voltage tangent here,
    Remove AC load line, a separator, Visibility... (AC).
  - **Operating point menu** (`_operating_point_entries`): the commands of both load lines in one menu, in groups with a
    separator between the groups that are not empty, and nothing that would be grayed out. Operating point: Set operating
    point, Set operating point for maximum swing (when available), Edit operating point... (when
    `operating_params.may_be_defined`), Remove operating point (only while the point is chosen and not locked, so this group is
    empty with a cathode resistor or an AC load line). DC load line: Mark DC grid voltage tangents... (only while there
    are none), Add DC grid voltage tangent here, Remove DC load line (not while the AC load line exists). AC load line:
    "AC load line..." while there is none (the only thing the AC group could do), else Mark AC grid voltage tangents...
    (only while there are none), Add AC grid voltage tangent here, Remove AC load line. Then one "Visibility..."
    (`Section.LOAD_LINES`).
  - The general menu (right-click away from everything, once axes exist) ends with "Add label here..." (the menus have no
    separator lines) (`GraphLabels._add`): a multi-line text popup (`dialogs.ask_text`; empty or cancelled adds
    nothing) and a label of the user's own (`free_label.FreeLabel`, `Document.free_labels`) at the click. Such a label is
    not attached to anything: its place is image pixels, it has the usual `LabelSettings` (drag, background, border) and is never
    hidden. Its menu: "Edit label text..." (`GraphLabels._edit_text`), "Remove label" (`GraphLabels._delete`, no question), "Label
    background" and "Border". The menu gets the `FreeLabel` from `LabelSpec.free`. Drawn near
    black (`TEXT_LABEL_COLOR`, which the axis titles use too) in the usual label size; included in "Change all labels
    background". A free label's menu has no "Visibility...".
  - Label menu: the submenu "Label background" (Opaque / Translucent / Transparent, current one checked) and the
    checkable "Border" (off by default; a thin black border around the label, `_toggle_border`); then, except for free labels, a separator and "Visibility..." for the label's group
    (`LabelSpec.group`: an axis title gives Axes, a limit label Electrical limits, the DC load line's label DC, the AC load
    line's label AC; a free label has none). Command `set_background`; these items and commands are `GraphLabels`' (`menu_entries(label)`; the mode
    appends "Visibility..."). The commands change the label's
    `LabelSettings`, so the modes need no per-kind code.
  - Graph > "Change all labels background" is a submenu (Opaque / Translucent / Transparent; `slot` is None for such a
    `MenuEntry`, `add_entries` makes the submenu); it is in the general menu and the axes menu too and present when axes
    exist. `Document.set_label_backgrounds` changes every label; no change = no edit.
  - Because nothing hidden can be right-clicked, the Graph menu's "Visibility..." is how a hidden thing is brought back
    (the popup's rows stay grayed out only for what does not exist).
- Esc (`GraphMode.handle_escape`) does what the current activity needs: the visibility popup is cancelled; a grid session
  steps back (the gauge, then the last point) and finally cancels; choosing the operating point is cancelled; picking
  axes steps back or cancels; otherwise nothing (the Help text says: "Cancel current operation (or go back one step in
  a multi-step operation)").
- A load line the pointer is on (`LoadLineTool.lines_at`, so the lines the right-click menu would be for; both when they
  overlap) gets a soft glow: 8 stacked translucent lines of its own color under it (`DC_LOAD_LINE_GLOW_COLOR`,
  `AC_LOAD_LINE_GLOW_COLOR`), 10 down to 3 screen pixels wide, reaching `LOAD_LINE_GLOW_REACH` (2 line widths) beyond each edge
  (`LOAD_LINE_GLOW_*` in `style.py`; `LoadLineTool.update_near`, `OverlayRenderer.redraw(load_line_highlighted=,
  ac_line_highlighted=)`).
- There is deliberately **no command to remove the axes** (to start over, re-import the image).
