# Moving the wording into `pcg/text/` (in progress)

Rules are in CLAUDE.md ("No hard-coded user-facing text"). Delivered in stages; delete this file when done.

Done: the package; `general.py` (menus File / View / Help, window title, open / save / unsaved-changes messages, the
image a file refers to, number entry); in `domain.py` the application name, About, "Save template?", the Load Line menu
title. Migrated code: `files.py`, `dialogs.py` (except the help tables' rows), `menus.py` (File, View, Help, top-level
titles), `main_window.py` (title, unsaved changes, save, about, help titles).

Also done (delivery 2): the Load Line menu, the file kinds (`filekinds.py`), the status messages of `main_window.py`,
and the load line / operating point / grid tangent entries of the right-click menus in `modes.py`.

Also done (delivery 3): the rest of `modes.py`, `axis_tool.py`, `load_line_tool.py`, plus the wording in
`electrical_limits.py`, `labels.py` and `axis_calibration.py` (axes, electrical limits with `limit_description`, labels,
load line drawing, operating point). Left as data on purpose: `constants.py` (`X_UNITS` "Plate Volts", `Y_UNITS`), and the
background names shown in menus (`Background.value.capitalize()`).

Also done (delivery 4): the grid tangent wording (`grid_tool.py`, `grid_panel.py`, `grid_rules.py`), the alias
constants that only repeated a `text` name are gone (`AXIS_TOO_SHORT`, `PICK_PROMPT`, `UNTITLED_*`, the grid prompts and
problems), and the tests refer to `text.NAME` for conceptual checks. Still mappings on purpose: `DEFINE_PROMPTS`,
`SELECT_NEW_WARNINGS`, `PANEL_TITLES` / `PANEL_HELPS` / `PANEL_NOTES` (they pick a text by step or kind).

To do, in this order:
1. `file_validation.py`, `label_drag.py`, `overlay.py`, `graph_view.py`, `document.py` and any other leftovers.
2. `help_text.py` -> `text/help.py`.
3. A test that scans `pcg/` (outside `text/`) for leftover user-facing literals, then delete this file.
