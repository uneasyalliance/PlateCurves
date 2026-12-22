# Input behavior (native feel on macOS, Linux, Windows)
- Wheel / trackpad swipe: scroll. Shift+wheel: horizontal. Ctrl+wheel (Cmd on macOS) and
  trackpad pinch: zoom (one pinch event shrinks by `PINCH_MIN_FACTOR` at most, RI#13; Space+wheel: turns the tangent gauge in a grid voltage tangent session; with Shift ten times as fast), limited to 1/4 to 10 times the baseline size. Arrow keys / Page keys
  scroll (except during a grid tangent session). Pan by grabbing only with Space+drag; dragging without Space does
  not pan. Qt maps the Mac Cmd key to `ControlModifier` (physical Ctrl is `MetaModifier`).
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
- What the steps have picked is kept in `DefineAxesTool.origin` (`PickedOrigin`: the point and the values there) and
  `x_axis` (`PickedXAxis`: tilt, length, volts); the Y point's click builds the `AxisCalibration` from them and its own
  length and value.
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
- Help menu: Using Plate Curve Grapher (first; opens the user guide `help/using.md` (`data_paths.HELP_PATH`) as formatted Markdown in a window of its own, `dialogs.show_markdown`: a `QTextBrowser`, not modal, dark text on a pale blue-gray (`style.GUIDE_LIGHT_STYLE`), or white on black when the system is in dark mode (`GUIDE_DARK_STYLE`; found from the lightness of the window color); links are handled by `dialogs._follow_link` (a web link opens in the browser; `[text](#name)` scrolls to the heading whose `help_text.heading_slug` is `name`, GitHub's way, so the file also works on GitHub; `tests/test_using_guide.py` checks that every such link has a heading); the file is read by `help_text.using_guide`, which replaces the term tokens in it ({anode}, {sym_anode_V}... as in `.claude/docs/terms.md`), so it never writes "plate", "tube" or a symbol itself, and `tests/test_using_guide.py` checks that; an unreadable file gives a notice),
  About, Mouse, Keyboard (two-column tables, Esc closes, text matches the platform
  running). The About window (`dialogs.show_about`, not modal) ends with a "License" link: it opens the plain text file
  `LICENSE` of the program folder (`data_paths.LICENSE_PATH`) in a window of its own (`dialogs.show_text`: read-only,
  fixed-width, not modal, Esc closes), through `MainWindow._show_license`; if the file cannot be read a notice says so.


# Drawing details

- The graph view's render hints are Antialiasing, TextAntialiasing and SmoothPixmapTransform. `setRenderHints`
  replaces the defaults, so TextAntialiasing has to be named (without it the rotated axis titles are drawn rough).
- Label font (`graph_labels.default_label_font`, the only place a label font is made): the system default family (`QFont()`), not bold, for
  every label: axis titles, tick values, limit tags, the load line tag, free labels and grid voltage labels. The text
  height of all but the grid voltage labels is image-relative (`OverlayRenderer._font_px`): `LABEL_SIZE_FRACTION` (1/45) of
  the image's smaller side times `LABEL_SIZE_SCALE` (1.0, the hook for a later size setting per kind of label), at least
  `LABEL_SIZE_LEAST` (10) image pixels; these scale with zoom like the image. Grid voltage labels keep a fixed
  `GRID_LABEL_PIXELS` (20) screen pixels at any zoom.
- The electrical limits (power curve, voltage and current lines) and load line are clipped to the (possibly tilted) plot
  rectangle; their labels are not clipped but kept on the image. Axis ticks point away from the plot, perpendicular to
  each axis; tick labels stay upright; the X and Y titles are rotated to run along their axes. Load line labels:
  `Ra = {} kΩ` (with a second line `Rk = {} kΩ` when the line has a cathode resistor, `overlay._resistor_tag`) and `Ip = {} mA`. Load line width 2 px, bright blue; axes use cosmetic pens.
- The electrical limits are thin (`LIMIT_WIDTH`, 1.5 px) dashed (`style.dashed_cosmetic_pen`, dash and gap equal: `EVEN_DASH` = 4 line widths each, also used for the interpolated tangent) opaque light brown (`LIMIT_COLOR`) lines over a pale halo (`LIMIT_HALO_COLOR`, the same dashes
  `LIMIT_HALO_EXTRA` px wider, a second item under the dashes: `OverlayRenderer._add_limit_stroke`), so they show on black
  curves and on the paper; their tags use the same color and the same text size as every other label
  (see Label font below). The three limit drawers share `OverlayRenderer._limit_label` (each caller checks that the label is shown). The pointer
  counts as on a limit within `NEAR_LIMIT_PIXELS` (5, fixed, so the thin line is as easy to hit as the old thick one).
  The limit is followed as short straight pieces (`limit_geometry.limit_segments`; the power curve by
  `POWER_CURVE_SAMPLES` of them at most), each clipped to the plot rectangle, so where the curve leaves the plot
  between two samples it can still be hit right up to the edge, as far as it is drawn.
