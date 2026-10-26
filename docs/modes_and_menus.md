# Modes and menus
- Modes: `EMPTY`, `TEMPLATE` (a graphic file opened), `LOAD_LINE` (template or `.pcg`
  opened, or a load line being drawn). `Document.modified` drives the "(modified)" title suffix.
- Menus are really added to / removed from the menu bar per mode (hiding top-level menus is unreliable;
  `AppMenus._refresh_menubar`, the rules are each mode's `menu_state()`): File always; Graph in Template and Load Line
  modes (its items are rebuilt from the mode's `graph_menu_entries()` on every update: ONE axes item, a checkable
  "Show axes" ("Define axes" instead in Template mode while there are no axes), then for each electrical limit one of
  "Define max X" / "Remove max X" (Define grayed out without axes) and a checkable "Show max X ..." that is grayed out
  until the limit is defined); Load Line in Load Line mode, and in Template mode only once the axes are defined (Draw
  DC Load Line is how a template moves on); View when a file is open; Help always. Submenus use a disabled stand-in
  item to gray out reliably. "Delete DC load line" (Load Line menu and the load line's right-click menu) is one
  command.
- Draw DC Load Line from a modified template first offers to save it; afterwards the document is
  "(Untitled)". Opening a saved template does the same: it starts an untitled load line graph (the title shows
  "(Untitled)", Save asks for a .pcg name). No route back to template editing. A changed freshly imported
  image shows "(Untitled template)". Save writes silently once the file has a name; Save As
  warns before replacing an existing file. Closing or quitting with unsaved changes asks first.
- Electrical limits (`electrical_limits.py`, one table `ELECTRICAL_LIMITS`): max power (a curve,
  I = 1000 P / V), max voltage (a vertical line) and max current (a horizontal line), each with a value
  and a visible flag in the `Document` and the files. Define / Remove / Show / Hide work the same for
  all three, in both image modes (`ImageMode.define_limit` etc.), from the Graph menu or the right-click
  menu; defining replaces the old value and shows it. The number popup refuses a value that would be
  completely off the graph (the `check` argument of `ask_numbers`, `ElectricalLimit.problem`).
  Wording: "curve" for power, "line" for voltage and current ("Define max power", "Remove max
  power", "Hide max power curve").
- Right click anywhere on the image; the first match wins (`ImageMode.context_menu_entries`): a label
  (`OverlayRenderer.label_at`, which uses the `LabelRef` recorded for each label drawn) > an element of the mode
  (Template: near an axis point, `NEAR_RADIUS`, only "Edit <point>" and "Select new <point>"; Load Line: within
  `NEAR_LINE_PIXELS` (5 screen pixels, as far as the glow reaches) of the drawn load line (`LoadLineTool.near`), or on
  a grid tangent tick: "Set operating point", "Remove operating point" (only within `OPERATING_HIT_PIXELS` of the dot)
  and "Delete DC load line", see `docs/grid_tangents.md` for the tick items) > a limit curve / line
  (`limit_geometry.nearest_limit`, `NEAR_LIMIT_PIXELS`) > the general menu (exactly the Graph menu: the same
  `graph_menu_entries()` list, same grayed-out and checked items, built by `menus.add_entries`). The two "near" tests
  each exist in one mode only, so they never compete. No menu while picking or during a grid tangent session. Axis
  lines have no menu of their own (the general menu has Show axes). Entries are `modes.MenuEntry` tuples (text, slot,
  enabled, checked, items).
  - Label menu: "Hide label" (not for the axis titles, which are shown with the axes) and the submenu "Label
    background" (Opaque / Translucent / Transparent, current one checked). Commands `set_label_shown`,
    `toggle_label_shown`, `set_label_background`; `labels.py` reads and changes any label's display data by
    `LabelRef` (`LabelKind` LIMIT / LOAD_LINE / DATA / X_TITLE / Y_TITLE) so the modes need no per-kind code.
  - Limit menu: "Hide <limit>", checkable "Show <limit> label", "Remove <limit>". Load line menu: "Set operating point",
    "Remove operating point" (on the dot), checkable "Show load line label", "Delete DC load line".
  - Graph > "Change all labels background" is a submenu (Opaque / Translucent / Transparent; `slot` is None for such a
    `MenuEntry`, `add_entries` makes the submenu); it is in the general menu too and present when axes exist.
    `Document.set_label_backgrounds` changes every placement; no change = a status message, no edit.
  - "Show graph data" (checkable, Graph menu and general menu, Load Line mode only) brings back the graph data label;
    grayed out when there is no data to show. The bring-back items are the only way to show a hidden label again.
- While the pointer is within the load line distance the load line gets a soft glow: 8 stacked translucent lines of the
  same blue under it, 10 down to 3 screen pixels wide, reaching `LOAD_LINE_GLOW_REACH` (2 line widths) beyond each edge
  (`LOAD_LINE_GLOW_*` in `style.py`; `LoadLineTool.update_near`, `OverlayRenderer.redraw(load_line_highlighted=)`).
- There is deliberately **no command to remove the axes** (to start over, re-import the image).
