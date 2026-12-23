# Operating point (needs a load line)
- `Document.load_line` is a `LoadLine` (`pcg/core/load_line_model.py`, Qt-free); its optional `operating_point_plate_V` is
  the plate voltage of the operating point (a plain number, None = no point; the user sees "Operating point").
  Principle: no redundant data, so the plate voltage alone places a point on the line and the current is computed
  (`LoadLine.current_at(plate_V)`); there is no point type with a (V, mA) pair. One per load line, so deleting the line
  removes the point and a new pick replaces the old one. The point is always on the line (snapped to the part inside the
  plot rectangle) and saved only in `.pcg` files, inside `load_line`; a saved point that is off the line
  (`LoadLine.spans(plate_V)`: a resistor line from 0 V to B+, a constant current line anywhere) is a validation error.
  `LoadLine` holds the calculations (`data_ends`, `visible_part`, `volts_at_fraction`, `volts_at_ma`, `current_at`,
  `spans`, and the texts `text` / `readout_rows` / `values` for a plate voltage); later features (cathode resistor, gm,
  power) should build on `LoadLine`.
- **A cathode resistor (`LoadLine.rk_kohm`, resistor lines only, 0 = none).** There is only ever one Rk, so a resistor
  line is in one of two states, chosen by which Load Line > Draw DC Load Line command draws it: "Resistor Loaded" (no
  Rk) or "Resistor Loaded (specify cathode resistor)" (the popup asks for B+, Ra and a required Rk, in that order, B+ first; only this one has
  the Rk box):
  - *No Rk*: the line runs from (0 V, B+/Ra) to (B+, 0) and the operating point is chosen as described here. The Rk
    shown (Small-Signal Values) is the calculated -Ec / Ib. The line is then a small approximation (the drop across
    Rk is not in it).
  - *With Rk*: the line runs from (0 V, B+/(Ra + Rk)) to (B+, 0) (`_dc_kohm()` = Ra + Rk is what the geometry uses). The
    operating point is **calculated, not chosen, and not stored**: `LoadLine.operating_V()` is the plate voltage
    where -Ec = Rk * Ib between the grid tangents (`operating_params.bias_plate_V`, the same solver as the popup's Rk
    box), None until at least 2 tangents span it (and the grid voltage is below zero). Everything that reads the
    operating point uses `operating_V()`; only the chosen-point code uses `operating_point_plate_V`. Select
    operating point, Set by parameters, Remove, the right-click "Set operating point" and dragging the dot are
    unavailable for such a line (`LoadLineTool.operating_chosen()`), the idle hint is `HINT_LOAD_LINE_RK_BAND` (see `.claude/docs/modes_and_menus.md`), and the
    readout shows Rk once, in the Load Line group (the calculated Rk row is left out of Small-Signal Values).
    Stages with fixed bias and an unbypassed Rk are not covered: draw them with "Resistor Loaded".
  - *The band.* While a line with Rk has no calculated point yet, `operating_params.possible_plate_V_span(line)` gives the
    part of the line (plate voltages) the point must be on: the whole line before there is a usable tangent, then
    narrower with each one. The overlay draws it under the line (`OverlayRenderer._draw_dc_load_line`): a pale halo
    (`OPERATING_BAND_HALO_COLOR`, `OPERATING_BAND_HALO_EXTRA` wider) and a pale orange stroke (`OPERATING_BAND_COLOR`,
    `OPERATING_BAND_WIDTH` = 6 line widths) with square ends (`style.flat_cosmetic_pen`, so its ends are exactly where the
    limits are), z `Z_LOAD_LINE_GLOW`; the idle hint is `HINT_LOAD_LINE_RK_BAND` all along. Rk = -Ec / Ib rises to the
    right and |Ec| grows to the right (the tangents' order rule), so a tangent with r = -Ec / Ib below Rk puts the
    solution to its right and no further than where Ib = |Ec| / Rk, one above Rk to its left and no nearer than that.
    The span is the overlap of the limits of all the tangents; a tangent with no plate current says nothing. Tangents
    that contradict each other (the order rule makes that impossible) give no span. Once the point can be calculated
    it is shown, the band is not and the hint is empty. Nothing of it is stored.
  - `rk_too_small(line)`: the tangents reach 0 V and Rk is below the Rk of the first allowed place (the allowed places
    start `ZERO_GRID_MARGIN_V` of plate volts past the zero volt grid place, where Rk = -Ec / Ib is only ~0.02 ohm for
    the usual lines), so the point is refused whatever the tangents: no band, hint `HINT_LOAD_LINE_RK_SMALL`. In
    practice only an absurdly small Rk gets here.
  - The grid tangents are crossings of one specific line, so a changed line cannot keep them. Lines are never edited:
    there is one load line, so "Draw DC Load Line" is off while it exists (`AllowedOperations.draw_load_line`; the
    Load Line menu shows "Remove DC load line" instead) and `LoadLineTool._ask_and_set` does nothing then. To
    change a line the user removes it, which takes its operating point and tangents along, and draws it again.
  - File: `rk_kohm` is an optional number above zero in a resistor `load_line` (not allowed on a constant current line);
    no `operating_point_plate_V` is written for such a line, and one read is ignored.
- With grid voltage tangents, the operating point should be between two of them (`grid_rules.operating_misplaced`, see
  `.claude/docs/grid_tangents.md`): placing it elsewhere is allowed but shows an OK notice, and the side panel hint becomes the
  requirement text while it is not between.
- Choosing:
  - Load Line > "Select operating point" (standard cross-hair pointer `Qt.CrossCursor`, a preview dot follows the pointer
    snapped to the line, click accepts, Esc cancels, no right-click menu meanwhile). Snapping uses `segment_fraction`
    along the visible segment, so it works in any space. Right-click on the line > "Set operating point" puts it at
    the clicked place at once.
  - Load Line > "Set operating point for maximum swing" (and the same item in the right-click menus on the line and on the
    dot, only when possible): the point goes halfway between the ends of the swing (`LoadLineTool.set_operating_for_maximum_swing`,
    `.claude/docs/swing_limits.md`). On only for a line whose point is chosen, not locked, with at least two grid tangents that
    give the ends.
  - Load Line > "Set operating point by parameters..." and, right-click on the dot, "Edit operating point..." (left out of the menu when it can't be done): the popup
    "Set Operating Point" (`dialogs.ask_one_of`) has three boxes, "Cathode resistor", "Plate current" and "Grid
    voltage". Needs at least `grid_rules.MIN_TANGENTS` = 2 grid tangents (otherwise grayed out: only the graphical
    methods are left). The boxes open with the present values of the operating point (in the units of the labels, 3
    significant figures; empty if there is no point yet). The user changes ONE: it becomes the active box and the others
    are grayed out; while it holds a valid number they show the values that number would give (`results` in
    `LoadLineTool.ask_operating_by_parameters`, passed to the popup as `others`). Changing it back to its starting text,
    or clearing it, brings the others back (a cleared box stays empty so that something new can be entered). OK is
    enabled only for a changed box with a valid value. Each box shows the range the grid tangents allow, in gray (e.g.
    "-4 V to -2.5 mV"); a value outside the range shows a red warning and OK is refused.
    The Plate current box is always grayed on a constant current line. `pcg/core/operating_params.py` (Qt-free) finds the
    plate voltage: Ib from `volts_at_ma`; Ec by inverting the piecewise-linear interpolation between adjacent
    tangents; Rk = -Ec / Ib by solving it per tangent segment (Rk rises steadily along the line, so there is one
    answer). Only the part between the outermost tangents is covered (their own values included); nothing is
    extrapolated.
  - Dragging: press and hold (`HOLD_MS` in `hold_drag.py`, like a label) on the dot, then drag it along the line (`OperatingDrag` in
    `operating_drag.py`; the view forwards the left button events through `view.operating_drag`, tried before the label
    drag; the move pointer shows when it is armed). While dragging `LoadLineTool.preview` holds the plate voltage, so the
    dot, the readout and the small-signal values follow; release commits (one change, nothing if it did not move), Esc
    puts the dot back. A press released early, or moved away before the time is up, does nothing.
  - "Remove operating point" is a separate item (and in the right-click menu on the dot).
  - Right-click on the dot gives one menu that combines the operating point's own commands with those of the DC and AC
    load lines (leaving out what could not be done) and one "Visibility..." for both lines: see `.claude/docs/modes_and_menus.md`.
    This hit test comes before the labels and the lines.
  - Locked by the AC load line: while one exists (`LoadLine.operating_locked`, `LoadLineTool.operating_locked`) the
    point can't be moved, picked again, edited or removed: the drag does not start, the Load Line menu items Select
    operating point, Set by parameters and Remove are grayed out, `_set_operating_point` and the other commands do
    nothing, and the right-click menu on the line has just a disabled "Operating point (locked by the AC load
    line)" item (`MENU_OPERATING_LOCKED`) in place of Set / Edit / Remove (the dot's menu has no operating point group). Remove the AC load line first; the
    tooltip still works. Lines and operating points are changed by removing and adding again, never moved. The
    DC load line can't be removed while the AC load line exists either: "Remove DC load line" is grayed out in the Load
    Line menu and disabled in the line's right-click menu and left out of the dot's (the AC load line is removed from the Load Line menu or from its own right-click menu).
  - With a cathode resistor the DC line's grid tangents give the operating point, so they are locked too
    (`LoadLine.dc_tangents_locked`, `GridTool.locked`): mark, add, edit grid voltage, adjust, remove and remove all are
    disabled and do nothing. The AC tangents stay free, and so do the DC tangents of a line without a cathode resistor.
- The grid voltage of the operating point has to be negative. When the grid tangents run up to 0 V
  (`operating_params._zero_grid_V`: the plate voltage where the interpolated Ec reaches zero; when the first tangent is
  at or above 0 V and the last below), plate voltages below `_first_allowed_V` (that plus `ZERO_GRID_MARGIN_V` = 0.1 V,
  so Ec shows as a few millivolts, not as zeros) are refused: a click or the right-click "Set
  operating point" there shows a notice (`OPERATING_GRID_NEGATIVE`) and, while choosing, goes on choosing; a drag
  stops at that limit; the popup's ranges and checks start there. A saved file whose point is already
  there loads as it is. Tangents that don't reach 0 V refuse nothing.
  A point between the onset of grid current and 0 V, or outside the tangents, is allowed and warned about (`.claude/docs/warnings.md`).
- Drawing: an orange dot (`OPERATING_DOT_COLOR` = the gauge orange; a white ring `OPERATING_DOT_RING_*` while a load line is highlighted), `OPERATING_DOT_DIAMETER` (3 line widths) screen pixels, `Z_OPERATING_POINT`
  (`OverlayRenderer._draw_operating_point`, `redraw(operating_preview=)`; while grid tangents are being marked the dot is the
  load line's blue). The rows `Eb` | `... V` and `Ib` | `... mA` (Ib has an info icon) are the "Operating Point" table of the data readout of the side panel (see
  `.claude/docs/side_panel.md`), always present; the same text with the preview while picking. Hovering within `OPERATING_HIT_PIXELS` of the dot
  shows the tooltip `Operating point:` / the reading `X V, Y mA` / `Grid: Ec V` (the grid line only when Ec is known:
  interpolated between the tangents, or -Rk*Ib for a line with Rk).

## The AC load line (`pcg/core/ac_load_line.py`, Qt-free; `LoadLine.ac_load_line`)
- Capacitor-coupled stages only (no transformer coupling). It needs an operating point (the chosen one, or the
  calculated one of a line with a cathode resistor) and goes through it with the slope -1/Rac; no position is stored.
  Set with "AC load line..." (the load RL in kilohms; for a line with Rk a second button says Rk is not bypassed),
  removed with "Remove AC load line" (the menu shows one of the two; there is one AC load line, so to change it the user removes it and sets it again). While it exists the
  operating point is locked (see "Locked by the AC load line" above): remove the AC load line to change the point.
- Rac = Ra || RL (Ra alone is replaced by RL for a constant current line), plus Rk when it is not bypassed (`rac_kohm`).
- "No load" (a checkbox in the AC load line popup, not for a constant current line): `rl_kohm` is None, Rac = Ra (plus an
  unbypassed Rk), and the RL row reads "none".
- Stored: `rl_kohm` (None: no load), `rk_bypassed` (default true), `visibility: LabeledElementVisibility` (one item, the line with its label below;
  `shown`, `label_hidden`, `hidden`) and `label_settings`. Drawn by `OverlayRenderer._draw_ac_load_line` as a solid emerald green line 2 px wide (`style.AC_LOAD_LINE_*`) over a pale halo, clipped by
  `LoadLine.ac_visible_part`. The visibility popup has the group "AC load line" (a peer of "DC load line") with the rows "Line" and
  its label (`KEY_AC_LINE`, `KEY_AC_LABEL`).
- Readout group "AC Load Line" (`graph_data._ac_rows`): RL, "AC load" (Rac, in the formulas: the combined load the
  signal sees; the name follows the tube manuals' "a-c load"), Ib at Eb = 0, the largest undistorted swing (peak = the
  smaller of Eb and Ib x Rac; replaced by the "Swing Limits" group once the AC tangents give it) and, when the small-signal values exist, "Loaded gain" (`tube_calc.loaded_gain`). The line's
  slope, Eb at cutoff and the swing power are still in `AcSwing` but not shown. No distortion figures.
