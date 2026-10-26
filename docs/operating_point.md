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
- Choosing (all in the Load Line menu, items grayed out when not applicable): "Select operating point" (standard
  cross-hair pointer `Qt.CrossCursor`, a preview dot follows the pointer snapped to the line, click accepts, Esc
  cancels, no right-click menu meanwhile); "Set operating point by current..." (popup for mA only, limited to the
  visible part of the line, resistor lines only; there is deliberately no entry by plate voltage); "Remove operating
  point"; and "Set operating point" in the right-click menu on the line. Snapping uses `segment_fraction` along the
  visible segment, so it works in any space.
- Drawing: a dot in the load line's color, `OPERATING_DOT_DIAMETER` (3 line widths) screen pixels, `Z_OPERATING_POINT`
  (`OverlayRenderer._draw_operating_point`, `redraw(operating_preview=)`; while the load line is highlighted the dot
  gets a white ring, `OPERATING_DOT_RING_*`). The rows `Eb` | `... V` and `Ib` | `... mA` (Ib has an info icon) are the "Operating Point" table of the data readout of the side panel (see
  `docs/side_panel.md`), always present; the same text with the preview while picking. Hovering within `OPERATING_HIT_PIXELS` of the dot
  shows the tooltip `Operating point: ...`.
