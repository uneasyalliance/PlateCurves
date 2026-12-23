# Input behavior (native feel on macOS, Linux, Windows)
- Wheel / trackpad swipe: scroll. Shift+wheel: horizontal. Ctrl+wheel (Cmd on macOS) and trackpad pinch: zoom, limited
  to 1/4 to 10 times the baseline size (one pinch event shrinks by `PINCH_MIN_FACTOR` at most, RI#13). Space+wheel turns
  the tangent gauge (`.claude/docs/grid_tangents.md`). Arrow keys / Page keys scroll (except during a grid tangent
  session). Pan by grabbing only with Space+drag; dragging without Space does not pan. Qt maps the Mac Cmd key to
  `ControlModifier` (physical Ctrl is `MetaModifier`).
- A plain click picks points while a multi-step operation (defining axes) asks for them.
- Defining axes animates the view (about 1 s each, `AUTO_ZOOM` = 5x the fit size) to where the next point is
  expected: the image's bottom left corner flush with the window's for the origin; right edge flush, level with the
  origin, for the X point; top edge flush, above the origin, for the Y point (`anchored_center`; this does not follow
  the tilt, on purpose). Esc keeps the current zoom/pan; finishing zooms back to fit the image. Wheel, Space+drag or
  zoom commands interrupt it; clicks during it are ignored. Each picked point is shown as a circle with full-diameter
  cross-hairs (children of the circle, so they share its lifetime).
- The X point is used as clicked (it sets the tilt). The Y point **snaps** onto the line through
  the origin at right angles to the X axis: after the X point, a thin guide line (image-sized,
  marker color) is drawn along that line and a line across it, parallel to the X axis and also
  image-sized, follows the pointer at the snapped position (`DefineAxesTool._start_snap_guide`,
  `hover`); a click is projected onto the guide, the marker and popup go to the snapped
  point, and `y_len_px` is the signed distance along it. Both lines are temp items (removed with the
  markers).
- Minimum axis length: `MIN_AXIS_FRACTION` = 20% of the image width (X) or height (Y). The cursor
  cannot be stopped, so over a too-short spot the picking cursor becomes the "not allowed" pointer
  (`GraphView.set_blocked`), and a click shows `AXIS_TOO_SHORT` and picks nothing. The limit is
  applied only when defining, not when loading files.
- The window always opens 4:3, as tall as the main screen's usable area allows
  (`default_window_size`), centered. Its size and position are deliberately not saved.
- Point-picking uses a custom crosshair cursor (thin dark line with a light edge), `PICK_CURSOR_SIZE`
  (127, odd) screen pixels across on every platform. The picked-point circle (with
  full-diameter cross-hairs, ignoring view transformations) is `MARKER_SIZE` (49, odd) at any zoom; nothing about the
  size depends on the image, font or window. The value popups are placed above and to the right of the picked point,
  clear of its marker (`popup_position`: flips left/below when there is no room).
- Hover inside the plot rectangle (`AxisCalibration.contains`) shows a "V / I" tooltip written like every electrical quantity (3 significant figures, scaled units, see `.claude/docs/small_signal.md`).
- Help menu: Using Plate Curve Grapher (the user guide `help/using.md`, shown as formatted Markdown in a window of its
  own, not modal, light or dark to match the system; web links open in the browser and `[text](#name)` scrolls to a
  heading, GitHub's way, so the file also works on GitHub; its term tokens are resolved, `.claude/docs/terms.md`;
  `tests/test_using_guide.py` checks links and terms), About, Mouse, Keyboard (two-column tables that match the platform).
  About ends with a "License" link that shows the `LICENSE` file of the program folder in its own window.


# Drawing details

- The graph view's render hints are Antialiasing, TextAntialiasing and SmoothPixmapTransform. `setRenderHints`
  replaces the defaults, so TextAntialiasing has to be named (without it the rotated axis titles are drawn rough).
- Label font (`graph_labels.default_label_font`, the only place a label font is made): the system default family, not
  bold, for every label. Label text is sized relative to the image, so it scales with zoom (`LABEL_SIZE_*`;
  `LABEL_SIZE_SCALE` is the hook for a later size setting per kind of label), except the grid voltage labels, which keep a
  fixed size on the screen (`GRID_LABEL_PIXELS`).
- The limits and load line are clipped to the (possibly tilted) plot rectangle; their labels are not clipped but kept on
  the image. Axis ticks point away from the plot, perpendicular to each axis; tick labels stay upright; the axis titles
  run along their axes. The load line's label is `Ra = {} kΩ` (with an `Rk = {} kΩ` line when it has one) or
  `Ip = {} mA`.
- The limits are thin dashed light brown lines (`LIMIT_*` in `style.py`) over a pale halo of the same dashes, so they show
  on black curves and on paper. `NEAR_LIMIT_PIXELS` is fixed, so the thin line is as easy to hit as a thick one. A limit is
  followed as short straight pieces, each clipped to the plot (`limit_geometry.limit_segments`), so the power curve can be
  hit right up to the edge, as far as it is drawn.
