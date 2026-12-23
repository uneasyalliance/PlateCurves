# Modes and menus
- Modes: `EMPTY` (no file open) and `GRAPH` (a graph is open: from an image, a template or a `.pcg`). There is no separate
  template mode and no stage the work moves through: what can be done follows from what the document has (axes -> limits
  and a load line; a load line -> grid tangents and an operating point, in either order; an operating point set by
  parameters needs at least two tangents) and from the current activity. `Document.modified` drives the "(modified)"
  title suffix.
- The Graph and Load Line menus are plain data (`graph_menu_entries()`, `load_line_menu_entries()`: `MenuEntry` lists
  built on every update). The Load Line menu is grouped by separators: DC load line, operating point, AC load line and
  distortion test level, DC grid voltage tangents, AC grid voltage tangents.
- **One item for each thing in the menu bar** (both load lines and both sets of grid voltage tangents): an Add item while
  the thing is absent, a Remove item while it is present, grayed out when it can't be done for other reasons (an AC load
  line needs an operating point, AC tangents an AC load line). There is one load line of each kind: to change a line or
  its tangents the user removes it and adds it again. "Draw DC Load Line" is a submenu (resistor, resistor with Rk,
  constant current). The operating point is not affected by this rule.
- Wording for both lines is one text with a parameter (`MENU_REMOVE_LINE`, `LINE_MSG_REMOVED`, `MENU_GRID_*` in
  `strings/domain.py`; the tests build the texts in `tests/helpers.py`). Things are "removed", never "deleted".
- Menus are added to / removed from the menu bar per mode, because hiding top-level menus is unreliable
  (`AppMenus._refresh_menubar`): File and Help always; Graph and View when a graph is open; Load Line once the axes are
  defined. The Graph menu is "Visibility..." ("Define axes" while there are none), "Electrical limits..." (grayed out
  without axes) and "Change all labels background" (a submenu, present once axes exist). Submenus use a disabled stand-in
  item to gray out reliably. "Remove DC load line" (menu bar and right-click) is one command.

## Files and windows
- Importing an image first asks for the type of graph ("Triode Plate Curves" or "Pentode Plate Curves", with the image
  shown above the choices, nothing preselected; a pentode also needs a positive "Screen Grid Voltage"); cancelling
  imports nothing. The choice is `Document.graph_type`, saved in every file.
- Save and Save As write `.pcg`; Save as Template writes `.pcg_tmpl` (`.claude/docs/file_formats.md`). They are enabled
  when the graph has axes and no grid tangent session runs. Opening a template starts an untitled graph; a changed,
  freshly imported image is also "(Untitled)". Save writes silently once the file has a name; Save As warns before
  replacing a file. Closing or quitting with unsaved changes asks (Save / Discard / Cancel); drawing a load line never
  asks anything.
- Closing a window while something is in progress (marking, picking) drops it only on the way out: just before saving, so
  it is not saved half done, and when the window closes; Cancel leaves it as it was (RI#12). Close and opening another
  image stop a zoom or pan animation under way (RI#15).
- Every window is a `MainWindow` with its own graph. Opening an image, template or graph (also from Open Recent) fills
  the current window if it is empty, else opens a new one, so nothing is replaced or asked about. A saved graph that is
  already open is not opened again: its window is brought forward, and the window the attempt came from is closed if
  empty (templates are always new graphs). Close empties one window; closing a window asks about its changes only; Quit
  closes every window, each asking for its own; the program ends with the last window.
- The recent-files list is shared, and every change rebuilds Open Recent in every window (RI#16). Open Recent is off while
  empty and during a grid tangent session. The actions of the Window and Open Recent menus belong to their menu, and a
  right-click menu is deleted after use (RI#14). The Window menu is on the menu bar only while there are several windows;
  it lists them (numbered when names repeat), the current one checked.

## Activity
- `core/activity.py` (Qt-free): IDLE, PICKING_AXES, CHOOSING_OPERATING_POINT, GRID_SESSION or EDITING_VISIBILITY,
  computed from the tools (nothing is stored twice). `allowed_operations(doc, image_open, activity)` is the one source
  for the menus, the commands (a command refuses when not allowed), the right-click menu, label dragging, `can_save_as`
  and the idle hint. While not IDLE only that activity's own finish / cancel, View, Help and Quit work. Clicks, hover and
  Esc are routed by activity; the tools call `host.update_menus()` when picking starts or stops. To add a rule, change
  `allowed_operations` and its table test (`tests/test_activity.py`), nothing else.
- Esc cancels the visibility popup or the choosing of the operating point, steps back a grid session
  (`.claude/docs/grid_tangents.md`) or the picking of axes, and otherwise does nothing.

## Electrical limits
- Max plate dissipation (a curve, I = 1000 P / V), max plate voltage (a vertical line) and max plate current (a
  horizontal line), one table `ELECTRICAL_LIMITS`, each with a value and a visibility in the `Document` and the files.
- All are set from one popup, "Graph > Electrical limits...": an empty box is no limit, and a fourth box, "Grid current
  starts at (V)", is not a limit (empty = the default; `.claude/docs/swing_limits.md`). On OK only what changed is
  applied: a new or changed value is defined and shown (a moved label keeps its place), a cleared box removes the limit,
  and an unchanged one is left alone (a hidden limit stays hidden). One status message joins the per-limit messages.
- A value that would be completely off the graph is allowed after a warning naming each such limit ("Set anyway" /
  "Back", which returns to the popup with what was entered; Esc is Back): it is kept, saved and shown in the readout,
  but nothing is drawn for it.
- Showing and hiding is done in the visibility popup; Remove (right-click) works on one limit at a time.

## Right-click menus
Right-click anywhere on the image; the first match wins (`GraphMode.context_menu_entries`). There is no menu while
picking or during a grid tangent session. No menu hides or shows one thing: that is the visibility popup, reached by the
"Visibility..." entry that ends each menu (except a free label's) and, because nothing hidden can be right-clicked, by
the Graph menu (`.claude/docs/display_data.md`).
1. The **operating point** dot (within `OPERATING_HIT_PIXELS`; with the dot hidden it still counts while the DC line is
   shown and an AC load line exists and is shown).
2. A **label**.
3. A **grid tangent** (within `GRID_HIT_PIXELS` of its line): "Edit grid voltage...", "Adjust this grid voltage tangent", "Remove this grid tangent". A tangent
   and the dot both in reach give one menu (operating point items, then tangent items).
4. An **axis point** (`NEAR_RADIUS`): "Edit <point>", "Select new <point>", "Visibility..." (Axes).
5. A **load line**: a line counts within `NEAR_LINE_PIXELS` of its drawn part (as far as the glow reaches). Where both
   do, the nearer one, or both, in one menu, when neither is nearer by `SAME_PLACE_PIXELS` (they are drawn on top of each
   other there).
6. The **axes** (`limit_geometry.on_or_outside_axes`: within `NEAR_LIMIT_PIXELS` of either axis, or left of the Y axis or
   below the X axis, but not in the rest of the quadrant they bound, past their ends included; whether or not the axis
   items are shown): "Visibility..." (Axes), "Add label here...", "Change all labels background".
7. A **limit** curve or line (`NEAR_LIMIT_PIXELS`): "Remove <limit>", "Visibility..." (Electrical limits).
8. Otherwise the **general menu**: the Graph menu's entries, with "Add label here..." above "Change all labels
   background".

The load line menus:
- DC: Set operating point and (when the tangents give it) Set operating point for maximum swing; Mark DC grid voltage
  tangents... (only while there are none); Add DC grid voltage tangent here; Remove DC load line; Visibility... (DC).
  While an AC load line exists, Remove is disabled and the operating point items are replaced by a disabled "Operating
  point (locked by the AC load line)"; with a cathode resistor, the DC tangent commands are disabled too.
- AC: Mark AC grid voltage tangents... (only while there are none); Add AC grid voltage tangent here; Remove AC load
  line; Visibility... (AC).
- Where both lines are, and on the operating point dot, one menu with the commands of both, grouped (operating point, DC,
  AC; `_both_lines_entries`, `_operating_point_entries`). The dot's menu leaves out what would be disabled, has Edit
  operating point... (when `operating_params.may_be_defined`) and Remove operating point (only for a chosen, unlocked
  point), offers "AC load line..." while there is none, and ends with one "Visibility..." for both lines.

Labels:
- "Add label here..." asks for text (several lines; empty or cancelled adds nothing) and puts a label of the user's own
  (`FreeLabel`) at the click. It is drawn near black in the usual label size and is never hidden. Its menu: "Edit label
  text...", "Remove label" (no question), "Label background" and "Border".
- A label's menu (`GraphLabels.menu_entries`): the submenu "Label background" (Opaque / Translucent / Transparent) and
  the checkable "Border" (off by default), then, except for free labels, "Visibility..." for the label's group. The
  commands change the label's `LabelSettings`, so the modes need no per-kind code.
- "Change all labels background" changes every label (no change = no edit).

## Load line glow
The load lines the pointer is on (`LoadLineTool.lines_at`, so the lines the right-click menu would be for) get a soft
glow in their own color (`LOAD_LINE_GLOW_*`, `*_LOAD_LINE_GLOW_COLOR` in `style.py`).

There is deliberately **no command to remove the axes** (to start over, re-import the image).
