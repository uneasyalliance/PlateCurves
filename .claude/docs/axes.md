# Axes model (tilted scans)
- The scan may be tilted, so the axes are a **rectangle that may be rotated**; the axes are always
  exactly at 90 degrees (no parallelogram/skew). Page curvature is not modeled.
- `AxisCalibration` (Qt-free) stores, all in **image pixels** (scene coordinates: 1 unit = 1 pixel
  of the image as loaded, x right, y down, pixel i spans i..i+1; never screen pixels, never
  dependent on zoom or window): `origin` (saved as `origin_x_px, origin_y_px`); `angle_deg` (degrees, X axis direction,
  counterclockwise as seen on the screen, 0 = right, so a scan whose X axis climbs to the right is
  positive); `x_len_px` (> 0, origin to X reference point); `y_len_px` (signed, origin to Y reference
  point along the Y axis = X axis turned 90 degrees counterclockwise; negative = other side);
  and the data values `x0_V, y0_mA` (at the origin), `x1_V` (at the X point), `y1_mA` (at the Y point).
- The three points that define the axes are `AxisPoint.ORIGIN`, `X` and `Y` (an enum; `axis_points()` gives the positions
  by it, `nearest_axis_point` and the axis tool's `which` / `near_point` use it). `AXIS_POINT_NAMES` and
  `SELECT_NEW_WARNINGS` map it to wording.
- All later calculations go through `to_image(DataPoint)` and `to_data(ImagePoint)` (plus `corners`,
  `data_rect`, `contains` and `along_axes`: a position's distances along the axes in image pixels, positive toward each
  reference point, which the axes menu's hit test uses). Load line and power curve are stored in data units and follow
  the calibration. Clipping to the plot is done with a polygon of the four corners, and in data units where the visible
  part of a line is needed.
- Image orientation: images are read with EXIF auto-rotation on (`_read_image_file`), so the pixel
  grid is the oriented image. Undecided whether to use the raw pixel grid instead.


# Editing the axes (any time axes are defined; the axis tool is part of `GraphMode`)
- "On" an axis point = within the radius of the blue circle shown there (`NEAR_RADIUS` = `MARKER_SIZE` / 2
  = 24.5 screen pixels, so it does not depend on the zoom; `AxisTool._point_at`, `nearest_axis_point`). While the
  pointer is near one (`MainWindow._on_hover` -> `AxisTool.update_near_point`), its blue circle with
  cross-hairs is shown and the axes are drawn even if hidden (`OverlayRenderer` `axes_forced`; the document is not
  changed). It goes when the pointer leaves the point or the view (not while the context menu is open), and when
  Select new starts. No dragging of points.
- Both commands are refused while grid voltage tangents exist (`AllowedOperations.axis_points_lock_reason`): the entries stay in the
  menu, and choosing one shows a notice that says to remove the tangents first. Defining axes is only possible while there
  are none, and only when nothing else is under way.
- Edit: the same popup as when defining the point, filled in with the current values (no zoom).
  Same rule as defining: a reference value must differ from the origin's value.
- Select new <point> (`AxisTool.select_new_axis_point`): behaves like defining the point.
  The view zooms in on the point (`AUTO_ZOOM`) and the point's circle/cross-hairs are hidden (also
  the hover ones); the picking cursor is on (`AxisPointTool` is the active tool), the next click is the new
  position, Esc cancels (keeps the zoom). The warning text (`SELECT_NEW_WARNINGS`, one per point) is in
  the message area at the bottom of the window (no popups; also appended to the "moved" message). A
  click then brings up the Edit popup (`AxisTool.ask_point_values`, filled in with the current values) with
  a marker at the new position; the move and the values are accepted or rejected **together** (Cancel or
  invalid values reject the whole move). No popup if the position did not change ("No change."), or when
  the point moved is the origin and it was defined as (0, 0). The view zooms back out to fit afterwards.
  - X point: free click, it sets the tilt (`with_x_end_at`: angle and `x_len_px` follow, the Y axis turns
    with it keeping `y_len_px`). While hovering, a guide shows where the Y point will be: a line through
    the origin at right angles to the new X axis, and a line across it, parallel to the X axis, at the
    Y point's new position (`AxisPointTool.hover`, same look as the define-axes snap guide).
  - Y point: mirror image (`with_y_end_at`: Y direction, so the angle, and `y_len_px` follow, the X axis
    turns with it keeping `x_len_px` and its side); the guide shows where the X point will go.
  - Origin: the whole rectangle moves (angle and lengths stay); no guide.
  - Over a spot that would put a point off the image, or make the X/Y axis shorter than
    `MIN_AXIS_FRACTION`, the cursor is the "not allowed" pointer and a click shows a message and does
    nothing.
