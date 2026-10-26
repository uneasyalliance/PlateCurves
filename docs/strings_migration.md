# Moving the wording into `pcg/text/` (in progress)

Rules are in CLAUDE.md ("No hard-coded user-facing text"). Delivered in stages; delete this file when done.

Done: the package; `general.py` (menus File / View / Help, window title, open / save / unsaved-changes messages, the
image a file refers to, number entry); in `domain.py` the application name, About, "Save template?", the Load Line menu
title. Migrated code: `files.py`, `dialogs.py` (except the help tables' rows), `menus.py` (File, View, Help, top-level
titles), `main_window.py` (title, unsaved changes, save, about, help titles).

Also done (delivery 2): the Load Line menu, the file kinds (`filekinds.py`), the status messages of `main_window.py`,
and the load line / operating point / grid tangent entries of the right-click menus in `modes.py`.

To do, in this order:
1. `modes.py` rest, `axis_tool.py`, `load_line_tool.py`: axes, electrical limits, labels, operating point wording (the
   limit commands become functions in `domain.py`).
2. `grid_tool.py`, `grid_panel.py`, `grid_rules.py`: grid tangents wording (the largest group).
3. `file_validation.py`, `electrical_limits.py`, `axis_calibration.py`, `label_drag.py`, `labels.py`,
   `overlay.py`, `graph_view.py`: the rest.
4. `help_text.py` -> `text/help.py`.
5. A test that scans `pcg/` (outside `text/`) for leftover user-facing literals, then delete this file.
