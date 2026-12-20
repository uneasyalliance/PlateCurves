# Warnings: settings outside a limit
A rule of the program: a setting outside a limit is a warning, never a refusal. Only what a calculation can't do
without (two tangents at one place, a resistor of zero or less, a grid voltage out of order while marking, a
grid-current onset above zero, the operating point at or past 0 V grid when the tangents reach it) is refused. A value
that can't be calculated is left out of the readout; it is not an error.

What is warned about now (`graph_data.readout_warnings`, Qt-free; it follows the same operating point as the readout, also
while one is being chosen):
- The operating point past the onset of grid current (`Document.grid_current_onset_V()`): the plate-side grid voltage is
  nearer to 0 V than the onset. Row: "Ec" (the Small-Signal Values), or "Maximum swing" when the readout has no Ec. Its
  explanation gets `READOUT_INFO_WARN_PAST_ONSET`. There is no swing there (the swing rows show zero), so no distortion
  group (the test level stays in the document).
- The operating point outside the outermost grid voltage tangents of the dynamic line (the AC load line's if there is
  one): nothing needing the tangents can be calculated, so those rows are not shown. The warning has no row; the hint in
  the instructions section (`GRID_REQUIREMENT`) says what to do, which is to mark more tangents.
- A distortion test level beyond the swing limits: row "Test level" (it already says "beyond the swing limits", and its
  explanation says the largest levels). The level popup shows the same in red and accepts the level.

Where it shows:
- The red label at the right of the status bar (`MainWindow.warning_label`, a permanent widget: a status message does not
  hide it). The status bar and the popups have the system's colors, so their red is `style.warning_style(widget)`: the dark
  red, or a light red (`WARNING_DARK_MODE_COLOR`) in dark mode (RI#38). The readout rows below keep the dark red, on the
  side panel's fixed cream. It shows the first warning's text, "(+n more)" after it when there are several (`warning_summary`), and the
  tooltip lists all of them. It is empty when nothing is wrong. It is updated with the readout (`_update_side_panel`).
- The readout row (`SidePanel.set_readout(..., warned=)`: the names of the rows) is red, name and value
  (`WARNED_STYLE`, own style sheet on the two labels; `warned_rows()` reads it back).
- The explanation of that row (`readout_info`) has the warning's explanation added after the usual one.

Later (not done): the power limit (a point or a load line past the plate dissipation curve; for a push-pull stage the
average power counts, not where the line crosses the curve), and AB2 stages that swing past 0 V grid.

Tests: `tests/test_limit_warnings.py`; the status bar label in `tests/test_window.py` and `tests_qt/test_real_qt.py`.
