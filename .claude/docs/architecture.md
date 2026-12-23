# Architecture

## Layer rules (checked by `tests/test_layers.py`)

- `core` imports only `core` (and `strings`); `calc` imports `core` and `calc`; `presentation` imports `core`, `calc` and
  `presentation`; `strings` (the wording) imports only `strings`, and every package may use it. None of these four
  load Qt: any of PySide6, shiboken6, PyQt5 or PyQt6 counts, imported directly or through another module, and
  `from pcg import ui` counts as importing `ui` (RI#39).
- `ui` and `ui.tools` may import everything. `ui.tools` imports `MainWindow` and `GraphView` only under
  `TYPE_CHECKING`: the window creates the mode, and the mode and its tools call the window back (`host`).

## Coordinate frames

A position is one of five `NamedTuple`s in `pcg/core/aliases.py` (they unpack and index like `(x, y)`); the type says
which frame it is in, and a function takes and returns the frame it works in (`FramePoint` is a type variable over
four of them, for the helpers that work in any one: `nearest_axis_point`, `clip_segment`,
`Segment[...]`, `Rect[...]`). Those helpers also call `assert_same_frame`, a run-time check of what mypy checks before it:
as plain tuples, points of different frames compare equal, so a mix would otherwise go unnoticed (tests pass typed points).
- `ImagePoint(x, y)`: image pixels, x right and y down from the scan's top left corner (pixel i spans i..i+1). These are
  also the scene's coordinates, and the frame the axis points are saved in. It does not change with zoom or pan.
- `ViewportPoint(x, y)`: pixels in the graph view's drawing area (top left is (0, 0)) as zoomed and panned now,
  not rounded. The pointer, the hit distances (`GRID_HIT_PIXELS`, `NEAR_RADIUS`), the minimum spacing and the gauge's
  steps are in this frame.
- `DataPoint(x, y)`: the graph's data units along its X and Y axes (now plate volts and plate milliamps). The data
  models (`LoadLine`, the limits, `tube_calc`) keep their own V and mA names and make a `DataPoint` at the edge.
- A vector (a displacement or a direction: the difference of two positions of one frame, or a unit vector along a
  line) has a type for the frames that use them: `ImageVector` (the axes' `Directions`, a grid tangent's
  `tangent_direction`, a label's `LabelSettings.offset`, `LabelDrag._shift`) and `ViewportVector` (the load line's
  direction on the screen). Both have `scaled(factor)` and `length`; a position has `moved(vector, factor)` and
  `vector_to(other)`, both vectors have `dot_product`, `ImageVector` also has `plus` and `angle_deg`, a `Segment` has
  `middle`, and no operators are overloaded (they would change the tuple's own `+` and `*`). `FrameVector`
  is a type variable over the two, for `perpendicular`. The stored `dx_px` / `dy_px` of a label stay as they are in
  the files (`LabelSettings` holds them as the vector `offset`).
- A size is not a position or a vector, and has its own type: `ViewportSize(width, height)` (`GraphView.viewport_extent()`, screen
  pixels) and `ImageSize(width, height)` (`qt_points.image_size_of(image)`, image pixels) and `GlobalSize(width, height)` (a popup's size
  among the monitors: `popup_position`). `gauge_length` takes the `ViewportSize` of the view. `Point` no longer exists.
- `gauge_geometry.Scales` (image pixels per volt, per milliamp) is a conversion between frames, not a vector.
- `AxisFramePoint(x, y)`: image pixels measured along the axes from the origin, each positive toward that axis's
  reference point (`AxisCalibration.along_axes`; the axes menu's hit test). The any-frame helpers don't take it
  (`FramePoint` is over the other four).
- `GlobalPoint(x, y)`: global desktop (screen) coordinates, Qt's `QPoint` frame. A right-click's place
  (`GraphView.context_requested`), a popup's anchor (`near`, `PopupAnchor`), the `global_pos` of the right-click menus
  and a monitor's available area (`Rect[GlobalPoint]`, `popup_position`) are `GlobalPoint`s; a `QPoint` is made from
  one only for Qt (`qpoint_of`: `menu.exec`, `mapFromGlobal`, `screenAt`). Widget code that places itself from
  `mapToGlobal` (the info popup) keeps Qt's points.
- `Segment[F]` is a piece between two points of one frame (it replaces the old `Line`, which was always image pixels);
  `Rect[F]` is two corners (`top_left`, `bottom_right`, with `left` / `top` / `right` / `bottom` as properties).

The only ways across frames: `AxisCalibration.to_image(DataPoint) -> ImagePoint` and
`to_data(ImagePoint) -> DataPoint`; `GraphView.viewport_point(ImagePoint) -> ViewportPoint`, `scene_point_of_global`
(to `ImagePoint`), `viewport_point_of_global` (to `ViewportPoint`), `global_point(ImagePoint) -> GlobalPoint`. A visible part
of a load line is a `Segment[DataPoint]`; `limit_segments` gives `Segment[ImagePoint]`; `LoadLineTool.ends_on` gives
`Segment[ViewportPoint]`.

The Qt side: `pcg/ui/qt_points.py` makes Qt's points from ours and back (`qpointf(ImagePoint)`, `image_point_of(QPointF)`,
`viewport_point_of(QPoint | QPointF)`, `image_rect_of`, `global_point_of`, `global_rect_of`, and `qpoint_of(GlobalPoint)`). Qt points are made only where
something is drawn (the overlay, the markers) or a Qt event is read (`GraphView`); everything else, including the signals `GraphView.clicked`, `dragged` (an `ImagePoint`) and
`hovered` (an `ImagePoint` and a `ViewportPoint`, declared `Signal(object)`), the modes and the drags, handles `ImagePoint`
and `ViewportPoint` and reads `.x` / `.y`, not `.x()` / `.y()`.
