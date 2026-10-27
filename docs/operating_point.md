# Operating point (needs a load line)
- `Document.load_line` is a `LoadLine` (`pcg/load_line_model.py`, Qt-free); its optional `operating_point_plate_V` is
  the plate voltage of the operating point (a plain number, None = no point; the user sees "Operating point").
  Principle: no redundant data, so the plate voltage alone places a point on the line and the current is computed
  (`LoadLine.current_at(plate_V)`); there is no point type with a (V, mA) pair. One per load line, so deleting the line
  deletes the point and a new pick replaces the old one. The point is always on the line (snapped to the part inside the
  plot rectangle) and saved only in `.pcg` files, inside `load_line`; a saved point that is off the line
  (`LoadLine.spans(plate_V)`: a resistor line from 0 V to B+, a constant current line anywhere) is a validation error.
  `LoadLine` holds the calculations (`data_ends`, `visible_part`, `volts_at_fraction`, `volts_at_ma`, `current_at`,
  `spans`, and the texts `text` / `readout_rows` / `values` for a plate voltage); later features (cathode resistor, gm,
  power) should build on `LoadLine`.
- With grid voltage tangents, the operating point should be between two of them (`grid_rules.operating_misplaced`, see
  `docs/grid_tangents.md`): placing it elsewhere is allowed but shows an OK notice, and the side panel hint becomes the
  requirement text while it is not between.
- Choosing:
  - Load Line > "Select operating point" (standard cross-hair pointer `Qt.CrossCursor`, a preview dot follows the pointer
    snapped to the line, click accepts, Esc cancels, no right-click menu meanwhile). Snapping uses `segment_fraction`
    along the visible segment, so it works in any space. Right-click on the line > "Set operating point" puts it at
    the clicked place at once.
  - Load Line > "Set operating point by parameters..." and, right-click on the dot, "Edit operating point...": the popup
    "Set Operating Point" (`dialogs.ask_one_of`) has three boxes, "Cathode resistor", "Plate current" and "Grid
    voltage". Needs at least `grid_rules.MIN_TANGENTS` = 2 grid tangents (otherwise grayed out: only the graphical
    methods are left). The boxes open with the present values of the operating point (in the units of the labels, 3
    significant figures; empty if there is no point yet). The user changes ONE: it becomes the active box and the others
    are grayed out; while it holds a valid number they show the values that number would give (`results` in
    `LoadLineTool.ask_operating_by_parameters`, passed to the popup as `others`). Changing it back to its starting text,
    or clearing it, brings the others back (a cleared box stays empty so that something new can be typed). OK is
    enabled only for a changed box with a valid value. Each box shows the range the grid tangents allow, in gray (e.g.
    "-4 V to -2.5 mV"); a value outside the range shows a red warning and OK is refused.
    The Plate current box is always grayed on a constant current line. `pcg/operating_params.py` (Qt-free) finds the
    plate voltage: Ib from `volts_at_ma`; Ec by inverting the piecewise-linear interpolation between adjacent
    tangents; Rk = -Ec / Ib by solving it per tangent segment (Rk rises steadily along the line, so there is one
    answer). Only the part between the outermost tangents is covered (their own values included); nothing is
    extrapolated.
  - Dragging: press and hold (`HOLD_MS`, like a label) on the dot, then drag it along the line (`OperatingDrag` in
    `operating_drag.py`; the view forwards the left button events through `view.operating_drag`, tried before the label
    drag; the move pointer shows when it is armed). While dragging `LoadLineTool.preview` holds the plate voltage, so the
    dot, the readout and the small-signal values follow; release commits (one change, nothing if it did not move), Esc
    puts the dot back. A press released early, or moved away before the time is up, does nothing.
  - "Remove operating point" is a separate item (and in the right-click menu on the dot).
- The grid voltage of the operating point has to be negative. When the grid tangents run up to 0 V
  (`operating_params.zero_grid_V`: the plate voltage where the interpolated Ec reaches zero; when the first tangent is
  at or above 0 V and the last below), plate voltages below `first_allowed_V` (that plus `ZERO_GRID_MARGIN_V` = 0.1 V,
  so Ec shows as a few millivolts, not as zeros) are refused: a click or the right-click "Set
  operating point" there shows a notice (`OPERATING_GRID_NEGATIVE`) and, while choosing, goes on choosing; a drag
  stops at that limit; the popup's ranges and checks start there. A saved file whose point is already
  there loads as it is. Tangents that don't reach 0 V refuse nothing.
- Drawing: a dot in the load line's color, `OPERATING_DOT_DIAMETER` (3 line widths) screen pixels, `Z_OPERATING_POINT`
  (`OverlayRenderer._draw_operating_point`, `redraw(operating_preview=)`; while the load line is highlighted the dot
  gets a white ring, `OPERATING_DOT_RING_*`). The rows `Eb` | `... V` and `Ib` | `... mA` (Ib has an info icon) are the "Operating Point" table of the data readout of the side panel (see
  `docs/side_panel.md`), always present; the same text with the preview while picking. Hovering within `OPERATING_HIT_PIXELS` of the dot
  shows the tooltip `Operating point: ...`.
