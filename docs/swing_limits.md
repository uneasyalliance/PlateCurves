# Swing limits (`pcg/calc/swing_limits.py`, Qt-free)
How far the plate voltage and the input voltage can swing around the operating point, from the grid voltage tangents of
the DYNAMIC load line. Shown in the readout as the group "Swing Limits" (the last group).

Which line (user's decisions): the dynamic line is the AC load line if there is one, otherwise the DC line (a DC line
with a cathode resistor then counts as having Rk not bypassed: the DC line's slope is Ra + Rk). With an AC load line
only the AC tangents count; the DC tangents give no swing, and until the AC line has tangents there are no rows (the
instructions section says "Mark grid voltage tangents on the AC load line": `HINT_AC_TANGENTS`). Nothing is calculated
unless the line has at least two tangents with the grid voltages in order and the operating point is between the
outermost ones (no extrapolation, as everywhere). `dynamic_line(line)` builds what the calculation needs (tangents,
current along the line, where the line's current reaches 0, the unbypassed Rk).

Limits (`bounds`, independent of the operating point): along the line, going right, the grid voltage and the plate
current fall.
- Down (lower plate voltage): the grid reaches the onset of grid current (`Limit.GRID_CURRENT`, found by interpolating
  the grid voltage between the tangents). If even the first tangent is past the onset, the tangents end first
  (`Limit.TANGENTS`, at the first tangent).
- Up (higher plate voltage): the line's current reaches zero (`Limit.CUTOFF`) when the last tangent is at (nearly)
  cutoff: its current is at most `CUTOFF_REACHED_FRACTION` (5%) of the line's current at 0 V. Otherwise the last tangent
  ends it (`Limit.TANGENTS`: more swing may be possible). A constant current line has no cutoff.
- The onset is `Document.grid_current_V` (the datasheet value, entered in "Graph > Electrical limits..." as a fourth box;
  must be zero or below; empty = the default `DEFAULT_GRID_CURRENT_V` = -1 V, a rule of thumb: grid current starts a
  little below 0 V; saved only when entered, as `grid_current_V`; shown in the Electrical Limits readout group only when
  entered). The operating point's own refusal margin (`ZERO_GRID_MARGIN_V`, a point too near 0 V grid) is separate.

Rows (`graph_data._swing_rows`, explanations `_swing_info`): "Swing up" and "Swing down" (the plate voltage's distances
to the two limits), "Maximum swing" (the smaller of the two: the largest symmetric swing of the output, shown as the peak
and "(x rms)" of a sine wave with that peak), "Maximum input" (the same for the input voltage: the grid voltage plus,
for an unbypassed Rk, the voltage across it; the smaller of how far it can fall and rise) and "Limited by" ("cutoff",
"grid current" or "grid tangents"; its explanation says what to mark when the tangents end first). While an AC line has
tangents the AC group's older "Peak swing" row (an upper bound from Eb and Ib only) is not shown (the row and its
explanation come back when there is no swing).

Maximum swing operating point: Load Line > "Set operating point for maximum swing" (and the right-click menu on the
load line, only when it is possible) puts the point halfway between the two ends (`maximum_swing_plate_V`, kept inside
the tangents), where the swing is the same both ways. Only for a DC line whose point is chosen: not with a cathode
resistor (its point is calculated), not while an AC line locks the point; it needs the tangents (so none is offered
without them). It is "maximum swing", not the "best" point: another choice may give less distortion.

An operating point past the onset (or outside the tangents) is allowed and warned about (`docs/warnings.md`): the swing there is 0.

Tests: `tests/test_swing_limits.py` (an ideal triode, every value known exactly).
The distortion estimate built on the same line is in `docs/distortion.md`. Not done (later): power and dissipation.
