# Moving the wording into `pcg/text/` (in progress)

Rules are in CLAUDE.md ("No hard-coded user-facing text"). Delivered in stages; delete this file when done.

Done: the package; `general.py` (menus File / View / Help, window title, open / save / unsaved-changes messages, the
image a file refers to, number entry); in `domain.py` the application name, About, "Save template?", the Load Line menu
title. Migrated code: `files.py`, `dialogs.py` (except the help tables' rows), `menus.py` (File, View, Help, top-level
titles), `main_window.py` (title, unsaved changes, save, about, help titles).

To do, in this order:
1. `menus.py` / `main_window.py` / `filekinds.py` rest: Load Line menu items, file kind titles, status messages
   ("File > Import graph image to begin...", "Image imported...").
2. `modes.py`, `axis_tool.py`, `load_line_tool.py`: axes, electrical limits, load line, operating point wording (the
   limit commands become functions in `domain.py`).
3. `grid_tool.py`, `grid_panel.py`, `grid_rules.py`: grid tangents wording (the largest group).
4. `file_validation.py`, `electrical_limits.py`, `axis_calibration.py`, `label_drag.py`, `labels.py`,
   `overlay.py`, `graph_view.py`: the rest.
5. `help_text.py` -> `text/help.py`.
6. A test that scans `pcg/` (outside `text/`) for leftover user-facing literals, then delete this file.
