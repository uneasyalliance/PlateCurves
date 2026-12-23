# Operating point (needs a load line)
- `LoadLine.operating_point_plate_V` (`core/load_line_model.py`, Qt-free; None = no point) is the plate voltage of the
  operating point. Principle: no redundant data, so the plate voltage alone places the point and the current is computed
  (`LoadLine.current_at`). One per load line, so removing the line removes the point. The point is always on the line
  (snapped to the part inside the plot) and saved only in `.pcg` files; a saved point off the line is a validation error.
  Later features (gm, power) should build on `LoadLine`.

## A cathode resistor (`LoadLine.rk_kohm`, resistor lines only, 0 = none)
There is only ever one Rk, so a resistor line is one of two kinds, chosen by the command that draws it: "Resistor Loaded"
(no Rk) or "Resistor Loaded (specify cathode resistor)" (asks B+, Ra and a required Rk, B+ first).
- *No Rk*: the line runs from (0 V, B+/Ra) to (B+, 0) and the operating point is chosen. The Rk shown (Small-Signal
  Values) is the calculated -Ec / Ib; the line is then a small approximation (the drop across Rk is not in it).
- *With Rk*: the line runs from (0 V, B+/(Ra + Rk)) to (B+, 0). The operating point is **calculated, not chosen and not
  stored**: `LoadLine.operating_V()` is the plate voltage where -Ec = Rk * Ib between the grid tangents
  (`operating_params.bias_plate_V`), None until at least 2 tangents span it. Everything that reads the point uses
  `operating_V()`. Choosing, setting by parameters, removing and dragging are unavailable
  (`LoadLineTool.operating_chosen()`), and the readout shows Rk once, in the Load Line group.
- Stages with fixed bias and an unbypassed Rk are not covered: draw them with "Resistor Loaded".
- *The band.* While there is no calculated point, `operating_params.possible_plate_V_span(line)` gives the part of the
  line the point must be on: the whole line before there is a usable tangent, then narrower with each one. It is drawn
  under the line, a pale orange stroke with square ends (so its ends are exactly where the limits are). Rk = -Ec / Ib
  rises to the right and |Ec| grows to the right, so a tangent with r = -Ec / Ib below Rk puts the solution to its right,
  no further than where Ib = |Ec| / Rk; one above Rk puts it to its left, no nearer than that. The span is the overlap
  over all the tangents; a tangent with no plate current says nothing. Once the point can be calculated the band is not
  shown. Nothing of it is stored.
- `rk_too_small(line)`: the tangents reach 0 V and Rk is below the Rk of the first allowed place (`ZERO_GRID_MARGIN_V`
  past the zero volt grid place, where -Ec / Ib is only ~0.02 ohm for the usual lines), so the point is refused whatever
  the tangents: no band, hint `HINT_LOAD_LINE_RK_SMALL`. Only an absurdly small Rk gets here.
- A changed line cannot keep its tangents, so lines are never edited: "Draw DC Load Line" is off while one exists
  (`AllowedOperations.draw_load_line`). Removing the line takes its operating point and tangents along.
- File: see `.claude/docs/file_formats.md`; no operating point is written for a line with Rk, and one read is ignored.

## Choosing
- "Select operating point": a cross-hair and a preview dot that follows the pointer along the line; click accepts, Esc
  cancels, no right-click menu meanwhile. Right-click on the line > "Set operating point" sets it at the clicked place.
- "Set operating point for maximum swing" (menu bar and right-click): halfway between the ends of the swing
  (`.claude/docs/swing_limits.md`). Only for a chosen, unlocked point with tangents that give the ends.
- "Set operating point by parameters..." (menu bar; "Edit operating point..." on the dot): needs `MIN_TANGENTS` = 2
  tangents. Three boxes: "Cathode resistor", "Plate current", "Grid voltage", opening with the present values (empty
  without a point). The user changes ONE; the others are grayed and show what that number would give. Clearing it or
  putting back the starting text brings the others back (a cleared box stays empty, so something new can be entered).
  OK is enabled only for a changed box with a valid value; each box shows the range the tangents allow, and a value
  outside it shows a red warning and is refused. Plate current is always grayed on a constant current line.
  `core/operating_params.py` finds the plate voltage: from Ib by the line; from Ec by inverting the piecewise-linear
  interpolation between adjacent tangents; from Rk = -Ec / Ib per tangent segment (Rk rises steadily, so there is one
  answer). Only the part between the outermost tangents is covered; nothing is extrapolated.
- Dragging: press and hold on the dot (like a label), then drag it along the line (`operating_drag.py`, tried before the
  label drag). The readout and small-signal values follow; release commits (nothing if it did not move), Esc puts the dot
  back. A press released early, or moved away before the time is up, does nothing.
- "Remove operating point": menu bar, and the dot's right-click menu (`.claude/docs/modes_and_menus.md`).

## Locks
- While an AC load line exists (`LoadLine.operating_locked`) the point can't be moved, picked again, edited or removed,
  and the DC load line can't be removed. Remove the AC load line first; the tooltip still works. Lines and operating
  points are changed by removing and adding again.
- With a cathode resistor the DC grid tangents give the operating point, so they are locked too
  (`LoadLine.dc_tangents_locked`, `GridTool.locked`): no mark, add, edit, adjust or remove. The AC tangents stay free,
  and so do the DC tangents of a line without a cathode resistor.

## Refusals and warnings
- With grid voltage tangents the point should be between two of them: elsewhere is allowed with a notice
  (`.claude/docs/grid_tangents.md`).
- Its grid voltage has to be negative. When the tangents run up to 0 V, plate voltages below `_first_allowed_V` (the
  zero volt grid place plus `ZERO_GRID_MARGIN_V`, so Ec shows as a few millivolts, not as zeros) are refused: a click
  there shows a notice and goes on choosing, a drag stops at the limit, and the popup's ranges start there. A saved point
  already there loads as it is. Tangents that don't reach 0 V refuse nothing.
- A point between the onset of grid current and 0 V, or outside the tangents, is allowed and warned about
  (`.claude/docs/warnings.md`).

## Drawing
An orange dot (the gauge's orange; a white ring while a load line is highlighted; the load line's blue while tangents are
being marked). Eb and Ib are the readout's "Operating Point" group (with the preview while picking). Hovering over the
dot shows `X V, Y mA` and, when Ec is known, the grid voltage.

## The AC load line (`core/ac_load_line.py`, Qt-free; `LoadLine.ac_load_line`)
- Capacitor-coupled stages only (no transformer coupling). It needs an operating point (chosen or calculated) and goes
  through it with the slope -1/Rac; no position is stored. "AC load line..." asks for the load RL (for a line with Rk a
  second button says Rk is not bypassed). One AC load line: to change it, remove it and set it again.
- Rac = Ra || RL (RL alone replaces Ra for a constant current line), plus Rk when it is not bypassed (`rac_kohm`).
- "No load" (a popup checkbox, not for a constant current line): `rl_kohm` is None, Rac = Ra (plus an unbypassed Rk), and
  the RL row reads "none".
- Drawn as a solid emerald green line over a pale halo (`style.AC_LOAD_LINE_*`). The visibility popup has its group,
  a peer of the DC one.
- Readout group "AC Load Line": RL, "AC load" (Rac, the combined load the signal sees; the name follows the tube manuals'
  "a-c load"), Ib at Eb = 0, the largest undistorted swing (replaced by the "Swing Limits" group once the AC tangents
  give it) and, when the small-signal values exist, "Loaded gain" (`.claude/docs/small_signal.md`). The line's slope, Eb
  at cutoff and the swing power are in `AcSwing` but not shown. No distortion figures.
