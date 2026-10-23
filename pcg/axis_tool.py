"""The axis tool: defining the axes (three clicks), editing the values of an axis point, choosing a
new position for an axis point, and the circle shown when the pointer is near a point.

`AxisTool` is what the window uses. It owns the things the parts share (the view, the temporary
markers and guide lines in `TempItems`) and starts one picking tool at a time: `DefineAxesTool` or
`SelectNewTool`. Editing the values of a point and the hover circle are in `AxisTool` itself.
It belongs to `TemplateMode`, so it exists only in Template mode. The window gives it these
things (`host`): the attributes doc, image and image_item, and the methods show_message(text),
commit(message=), redraw_overlays() and animate_to_fit()."""
from __future__ import annotations

import math
from dataclasses import replace
from typing import TYPE_CHECKING

from PySide6.QtCore import QLineF, QPoint, QPointF
from PySide6.QtWidgets import (
        QGraphicsEllipseItem,
        QGraphicsItem,
        QGraphicsLineItem,
        QGraphicsScene,
        QMessageBox)

from .aliases import Anchor, Point
from .axis_calibration import (
        AXIS_POINT_NAMES,
        MIN_AXIS_FRACTION,
        AxisCalibration,
        axes_acceptable,
        axis_directions,
        nearest_axis_point)
from .constants import X_UNITS, Y_UNITS
from .dialogs import ask_numbers
from .geometry import clip_segment
from .style import MARKER_COLOR, MARKER_SIZE, Z_GUIDE, Z_MARKER, cosmetic_pen

if TYPE_CHECKING:
    from .graph_view import GraphView
    from .main_window import MainWindow

NEAR_RADIUS = MARKER_SIZE / 2  # screen pixels: the pointer is "on" an axis point inside its blue circle
AUTO_ZOOM = 5.0  # while defining axes, zoom this many times the "fit the image" size
AXIS_TOO_SHORT = "Axis too short, use the farthest available reference point for greatest accuracy"

DEFINE_PROMPTS = [
        "Define axes (1/3): click the ORIGIN of the graph, where the X and Y axes cross.  Esc cancels.",
        "Define axes (2/3): click a point ON THE X AXIS whose Plate Volts value you know "
        "(farther from the origin is more accurate).  Esc cancels.",
        "Define axes (3/3): click a point ON THE Y AXIS whose Plate milliamps value you know "
        "(farther from the origin is more accurate). The point snaps to the guide line.  Esc cancels."]
# Steps 2 and 3 of defining axes: the title and the units of the value popup
AXIS_POINT_STEPS = [
        ("X axis reference point", X_UNITS),
        ("Y axis reference point", Y_UNITS)]
SELECT_NEW_WARNINGS = {  # shown in the message area at the bottom of the window
        "origin": "Adjusting the origin reference point will change the X and Y axis reference point, "
        "check for best fit to underlying graph and adjust those points as necessary.",
        "x": "Adjusting the X axis reference point may change the Y axis reference point, "
        "check for best fit to underlying graph",
        "y": "Adjusting the Y axis reference point may change the X axis reference point, "
        "check for best fit to underlying graph"}


class TempItems:
    """The click markers and guide lines now in the scene. They are removed together."""

    def __init__(self, scene: QGraphicsScene) -> None:
        self.scene = scene
        self.items: list[QGraphicsItem] = []

    def marker(self, pt: QPointF) -> QGraphicsEllipseItem:
        """A circle with cross-hairs as long as its diameter, at a picked point. It has the
        same size on the screen at any zoom. The
        cross-hairs are children of the circle, so they go when it goes."""
        r = MARKER_SIZE / 2  # screen pixels
        pen = cosmetic_pen(color=MARKER_COLOR, width=2)
        m = QGraphicsEllipseItem(
                -r,
                -r,
                2 * r,
                2 * r)
        m.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        m.setPos(pt)
        m.setPen(pen)
        m.setZValue(Z_MARKER)
        for x1, y1, x2, y2 in (
                (
                        -r,
                        0,
                        r,
                        0),
                (
                        0,
                        -r,
                        0,
                        r)):
            QGraphicsLineItem(
                    x1,
                    y1,
                    x2,
                    y2,
                    m).setPen(pen)
        self.scene.addItem(m)
        self.items.append(m)
        return m

    def guide_line(self, width: float, line: QLineF | None = None) -> QGraphicsLineItem:
        """A thin guide line in the marker color. Without `line` it is hidden until it is given
        one with setLine()."""
        item = QGraphicsLineItem() if line is None else QGraphicsLineItem(line)
        item.setPen(cosmetic_pen(color=MARKER_COLOR, width=width))
        item.setZValue(Z_GUIDE)
        if line is None:
            item.setVisible(False)
        self.scene.addItem(item)
        self.items.append(item)
        return item

    def drop(self, item: QGraphicsItem | None) -> None:
        if item in self.items:
            self.items.remove(item)
        self.scene.removeItem(item)

    def clear(self) -> None:
        for m in self.items:
            if m.scene() is not None:
                self.scene.removeItem(m)
        self.items.clear()


class DefineAxesTool:
    """Defining the axes: three clicks (origin, X point, Y point), each followed by a popup for
    the data value. `step` is None when idle, else 0..2."""

    cancel_message = "Axis definition cancelled."

    def __init__(self, owner: AxisTool) -> None:
        self.owner = owner  # the AxisTool: view, host, items, popup_anchor(), image_line(), cancel()
        self.step: int | None = None
        self.pending: dict[str, float] = {}  # what has been picked so far
        self.snap_cross: QGraphicsLineItem | None = None  # line across the snap guide that follows the pointer

    def reset(self) -> None:
        self.step = None
        self.pending = {}
        self.snap_cross = None

    def begin(self) -> None:
        self.pending = {}
        self.step = 0
        self.owner.view.set_picking(True)
        self.owner.host.show_message(DEFINE_PROMPTS[0])
        self.show_expected_point(step=0)

    def show_expected_point(self, step: int) -> None:
        """Zoom in (AUTO_ZOOM times the fit size) and pan toward where the point for this step
        is expected. The origin: the bottom left corner of the image is in the bottom left
        corner of the window. The X point: against the right edge, level with the origin. The
        Y point: against the top edge, above the origin."""
        if self.owner.host.image_item is None:
            return

        bounds = self.owner.host.image_item.sceneBoundingRect()
        x: Anchor
        y: Anchor
        if step == 0:
            x, y = "low", "high"
        elif step == 1:
            x, y = "high", self.pending["oy"]
        else:
            x, y = self.pending["ox"], "low"
        self.owner.view.animate_to(
                x=x,
                y=y,
                bounds=bounds,
                magnification=AUTO_ZOOM)

    def _snap_axis_point(self, step: int, pt: QPointF) -> tuple[QPointF, float]:
        """The point picked for step 1 or 2 as it will be used, and its distance from the origin
        along its axis (signed for the Y axis). The X point is used as clicked. The Y point is
        snapped onto the line through the origin at right angles to the X axis."""
        p = self.pending
        dx, dy = pt.x() - p["ox"], pt.y() - p["oy"]
        if step == 1:
            return pt, math.hypot(dx, dy)

        _, (vx, vy) = axis_directions(p["angle"])
        d = dx * vx + dy * vy
        return QPointF(p["ox"] + d * vx, p["oy"] + d * vy), d

    def _min_axis_length(self, step: int) -> float:
        """Shortest allowed axis for step 1 (X, against the image width) or 2 (Y, height)."""
        image = self.owner.host.image
        assert image is not None
        return MIN_AXIS_FRACTION * (image.width() if step == 1 else image.height())

    def _start_snap_guide(self) -> None:
        """For the Y point: draw the line it snaps to (through the origin, at right angles to the
        X axis, as long as the image) and a line across it that follows the pointer."""
        p = self.pending
        _, (vx, vy) = axis_directions(p["angle"])
        guide = self.owner.image_line(
                x=p["ox"],
                y=p["oy"],
                dx=vx,
                dy=vy)
        if guide is not None:
            self.owner.items.guide_line(width=1, line=guide)
        self.snap_cross = self.owner.items.guide_line(width=2)  # shown when the pointer moves

    def hover(self, scene_pt: QPointF) -> None:
        """While picking the X or Y point: show the "not allowed" pointer where the axis would
        be too short, and move the line across the snap guide to where the Y point would go."""
        step = self.step
        if step is None or step == 0:
            return

        pt, length = self._snap_axis_point(step=step, pt=scene_pt)
        self.owner.view.set_blocked(abs(length) < self._min_axis_length(step))
        if step == 2 and self.snap_cross is not None:
            (ux, uy), _ = axis_directions(self.pending["angle"])
            line = self.owner.image_line(
                    x=pt.x(),
                    y=pt.y(),
                    dx=ux,
                    dy=uy)
            self.snap_cross.setVisible(line is not None)
            if line is not None:
                self.snap_cross.setLine(line)

    def click(self, pt: QPointF) -> None:
        """A click at scene position `pt`: take it as the point for the current step."""
        owner, host = self.owner, self.owner.host
        step = self.step
        assert step is not None
        p = self.pending
        if step > 0:
            pt, length = self._snap_axis_point(step=step, pt=pt)
            if abs(length) < self._min_axis_length(step):
                QMessageBox.warning(host, "Define axes", AXIS_TOO_SHORT)
                return
        marker = owner.items.marker(pt)
        near, clearance = owner.popup_anchor(pt)  # popups must not cover the point

        if step == 0:
            vals = ask_numbers(
                    parent=host,
                    title="Origin",
                    fields=[(f"{X_UNITS}:", "0.0"), (f"{Y_UNITS}:", "0.0")],
                    near=near,
                    clearance=clearance)
            if vals is None:
                owner.items.drop(marker)  # stay on this step; click again
                return

            p.update(
                    ox=pt.x(),
                    oy=pt.y(),
                    x0=vals[0],
                    y0=vals[1])
        else:  # steps 1 and 2: the X and Y axis reference points
            title, units = AXIS_POINT_STEPS[step - 1]
            vals = ask_numbers(
                    parent=host,
                    title=title,
                    fields=[(f"{units}:", "")],
                    near=near,
                    clearance=clearance)
            if vals is None:
                owner.items.drop(marker)  # stay on this step; click again
                return

            if vals[0] == p["x0" if step == 1 else "y0"]:
                QMessageBox.warning(
                        host,
                        "Define axes",
                        "This point must have a different value from the origin.")
                owner.items.drop(marker)
                return

            if step == 1:
                # The X axis sets the tilt of the whole rectangle
                angle = math.degrees(math.atan2(p["oy"] - pt.y(), pt.x() - p["ox"]))
                p.update(angle=angle, x_len=length, x1=vals[0])
            else:
                p.update(y_len=length, y1=vals[0])

        if step < 2:
            self.step = step + 1
            host.show_message(DEFINE_PROMPTS[step + 1])
            if step == 1:
                self._start_snap_guide()
            self.show_expected_point(step=step + 1)
            return

        # All three points collected
        try:
            cal = AxisCalibration(**p)
            cal.validate()
        except (TypeError, ValueError) as exc:
            owner.cancel(message=None)
            QMessageBox.warning(host, "Define axes", f"Could not define axes: {exc}")
            return

        owner.cancel(message=None)
        host.doc.axes = cal
        host.doc.axes_visible = True
        host.commit(message="Axes defined and labels added.")
        host.animate_to_fit()  # back to the whole image


class SelectNewTool:
    """Choosing a new position for an axis point (the "Select new <point>" menu item)."""

    cancel_message = "Selecting cancelled."

    def __init__(self, owner: AxisTool) -> None:
        self.owner = owner  # the AxisTool
        self.which: str | None = None  # "origin", "x" or "y" while choosing, else None
        self.original: AxisCalibration | None = None  # the axes before the move
        self.guide: QGraphicsLineItem | None = None  # the line the other point goes on
        self.cross: QGraphicsLineItem | None = None  # the line across it, at the other point's new position

    def reset(self) -> None:
        self.which = None
        self.original = None
        self.guide = None
        self.cross = None

    def begin(self, which: str) -> None:
        """Zoom in on the point (no circle is shown); the next click on the image is the new
        position, and the view zooms back out (Esc cancels and keeps the zoom). Like defining a
        point, a guide shows where the other reference point will go, and the warning is in the
        message area."""
        owner = self.owner
        self.which = which
        self.original = owner.host.doc.axes
        owner.view.set_picking(True)
        image_item = owner.host.image_item
        assert image_item is not None
        pt = owner.axis_point_position(which)
        if which != "origin":
            self._start_guide()
        owner.host.show_message(
                f"Select new {AXIS_POINT_NAMES[which]}: click its new position.  Esc cancels.  "
                f"{SELECT_NEW_WARNINGS[which]}")
        owner.view.animate_to(
                x=pt.x(),
                y=pt.y(),
                bounds=image_item.sceneBoundingRect(),
                magnification=AUTO_ZOOM)

    def _candidate(self, pt: QPointF) -> AxisCalibration:
        """The axes with the point being moved put at scene position `pt`."""
        original, which = self.original, self.which
        assert original is not None and which is not None
        move = {
                "origin": original.with_origin_at,
                "x": original.with_x_end_at,
                "y": original.with_y_end_at}[which]
        return move(pt.x(), pt.y())

    def _acceptable(self, candidate: AxisCalibration) -> bool:
        image = self.owner.host.image
        assert image is not None
        return axes_acceptable(
                axes=candidate,
                width=image.width(),
                height=image.height(),
                lengths=self.which != "origin")

    def _start_guide(self) -> None:
        """Two image-sized lines, drawn when the pointer moves: the line the other reference point
        will be on (through the origin, at right angles to the axis being moved), and a line
        across it, parallel to the axis being moved, at the other point's new position."""
        self.guide = self.owner.items.guide_line(width=1)
        self.cross = self.owner.items.guide_line(width=2)

    def hover(self, pt: QPointF) -> None:
        """The pointer is at scene position `pt`: show whether the point could go there."""
        candidate = self._candidate(pt)
        self.owner.view.set_blocked(not self._acceptable(candidate))
        guide, cross = self.guide, self.cross
        if self.which == "origin" or guide is None or cross is None:
            return

        # the other point and the direction of the axis being moved, after the move
        (ux, uy), (vx, vy) = candidate.directions()
        ox, oy = candidate.ox, candidate.oy
        if self.which == "x":
            other, along, across = candidate.y_end(), (vx, vy), (ux, uy)
        else:
            other, along, across = candidate.x_end(), (ux, uy), (vx, vy)

        for item, (x, y), (dx, dy) in ((guide, (ox, oy), along), (cross, other, across)):
            line = self.owner.image_line(
                    x=x,
                    y=y,
                    dx=dx,
                    dy=dy)
            item.setVisible(line is not None)
            if line is not None:
                item.setLine(line)

    def click(self, pt: QPointF) -> None:
        """A click while choosing a new position. The move and the data values are accepted or rejected
        together: the popup with the point's values (filled in) must be accepted with valid values,
        or nothing changes. There is no popup if the position did not change, or if the origin was
        (0, 0) and is the point moved."""
        owner, host = self.owner, self.owner.host
        which, original = self.which, self.original
        assert which is not None and original is not None
        candidate = self._candidate(pt)
        if not self._acceptable(candidate):
            QMessageBox.warning(
                    host,
                    "Select new point",
                    "That position would put an axis point off the image or make an axis too short.")
            return

        owner.cancel(message=None)
        name = AXIS_POINT_NAMES[which].capitalize()
        if candidate == original:
            host.show_message("No change.")
        else:
            accepted: AxisCalibration | None = candidate
            if not (which == "origin" and original.x0 == 0 and original.y0 == 0):
                accepted = owner.ask_point_values(axes=candidate, which=which, at=pt)

            if accepted is None:
                host.show_message(f"{name} not moved.")
            else:
                host.doc.axes = accepted
                changed = " and its values changed" if accepted != candidate else ""
                host.commit(message=f"{name} moved{changed}.  {SELECT_NEW_WARNINGS[which]}")
        host.animate_to_fit()  # back to the whole image


class AxisTool:
    def __init__(self, view: GraphView, scene: QGraphicsScene, host: MainWindow) -> None:
        self.view = view
        self.scene = scene
        self.host = host
        self.items = TempItems(scene)  # click markers and guide lines now in the scene
        self.define = DefineAxesTool(self)
        self.select_new = SelectNewTool(self)
        self._active: DefineAxesTool | SelectNewTool | None = None  # the picking tool in use, or None
        self.near_point: str | None = None  # Template mode: the axis point the pointer is near ("origin", "x", "y")
        self._near_marker: QGraphicsEllipseItem | None = None  # its circle and cross-hairs

    @property
    def picking(self) -> bool:
        """True while a point is being picked (defining axes or choosing a new position)."""
        return self._active is not None

    def handle_escape(self) -> bool:
        """Esc: cancel what is being picked. Returns False if nothing was being picked."""
        if self._active is None:
            return False

        self.cancel(message=self._active.cancel_message)
        return True

    def start_define(self) -> None:
        if self.host.image is None:
            return

        if self.host.doc.axes is not None:
            return  # axes already defined; they are changed with the right-click menu

        self.cancel(message=None)
        self._active = self.define
        self.define.begin()

    def select_new_axis_point(self, which: str) -> None:
        """Start choosing a new position for an axis point (see SelectNewTool)."""
        if not self.can_edit():
            return

        self.set_near(None)
        self._active = self.select_new
        self.select_new.begin(which)

    def cancel(self, message: str | None) -> None:
        self._active = None
        self.define.reset()
        self.select_new.reset()
        self.near_point = None  # the temp items, with the marker, go now
        self._near_marker = None
        self.view.set_picking(False)
        self.items.clear()
        if message:
            self.host.show_message(message)

    def on_pick_hover(self, scene_pt: QPointF) -> None:
        """The pointer moved while picking."""
        if self._active is not None:
            self._active.hover(scene_pt)

    def on_click(self, pt: QPointF) -> None:
        """A click at scene position `pt` (sent only while picking)."""
        if self._active is not None:
            self._active.click(pt)

    # --------------------------------------------- Helpers the picking tools use
    def popup_anchor(self, pt: QPointF) -> tuple[QPoint, int]:
        """Where a scene point is on the screen, and how far a popup has to stay from it to
        clear the point's marker."""
        near = self.view.viewport().mapToGlobal(self.view.mapFromScene(pt))
        return near, MARKER_SIZE // 2 + 24

    def image_line(
            self,
            x: float,
            y: float,
            dx: float,
            dy: float) -> QLineF | None:
        """The part of the line through (x, y) with direction (dx, dy) that lies on the image,
        as a QLineF, or None if none of it does."""
        image = self.host.image
        assert image is not None
        w, h = image.width(), image.height()
        reach = 3 * math.hypot(w, h)
        seg = clip_segment(
                x1=x - reach * dx,
                y1=y - reach * dy,
                x2=x + reach * dx,
                y2=y + reach * dy,
                left=0,
                top=0,
                right=w,
                bottom=h)
        return None if seg is None else QLineF(*seg)

    def axis_point_position(self, which: str) -> QPointF:
        """Scene position of the "origin", "x" or "y" axis point."""
        a = self.host.doc.axes
        assert a is not None
        x, y = a.axis_points()[which]
        return QPointF(x, y)

    def _point_at(self, here: Point) -> str | None:
        """Which axis point (if any) the viewport position `here` ((x, y) in pixels) is on: within the
        radius of the blue circle shown at a point (NEAR_RADIUS screen pixels, whatever the zoom)."""
        axes = self.host.doc.axes
        assert axes is not None
        points = {name: self.view.viewport_point(x, y) for name, (x, y) in axes.axis_points().items()}
        return nearest_axis_point(
                points=points,
                x=here[0],
                y=here[1],
                radius=NEAR_RADIUS)

    # --------------------------------------------- Editing the axes (right-click menu)
    def can_edit(self) -> bool:
        return self.host.doc.axes is not None and self.host.image is not None and self._active is None

    def axis_point_near(self, global_pos: QPoint) -> str | None:
        """Which axis point (if any) a right click at this screen position is on."""
        return self._point_at(self.view.viewport_point_of_global(global_pos))

    def edit_axis_point(self, which: str) -> None:
        """Change the data value(s) of an axis point, with the popup used to define it (but filled in
        with the current values)."""
        if not self.can_edit():
            return

        a = self.host.doc.axes
        assert a is not None
        new = self.ask_point_values(axes=a, which=which, at=self.axis_point_position(which))
        if new is None:
            return

        if new == a:
            self.host.show_message("No change.")
            return

        self.host.doc.axes = new
        self.host.commit(message=f"{AXIS_POINT_NAMES[which].capitalize()} values changed.")

    def ask_point_values(self, axes: AxisCalibration, which: str, at: QPointF) -> AxisCalibration | None:
        """The popup for the data value(s) of axis point `which` of `axes`, filled in with the
        current values; a marker shows the point at scene position `at`. Returns the axes with the
        new values, or None if the popup was cancelled or the values are not valid (a warning is
        shown then)."""
        marker = self.items.marker(at)
        near, clearance = self.popup_anchor(at)
        if which == "origin":
            title = "Origin"
            fields = [(f"{X_UNITS}:", repr(float(axes.x0))), (f"{Y_UNITS}:", repr(float(axes.y0)))]
        elif which == "x":
            title, units = AXIS_POINT_STEPS[0]
            fields = [(f"{units}:", repr(float(axes.x1)))]
        else:
            title, units = AXIS_POINT_STEPS[1]
            fields = [(f"{units}:", repr(float(axes.y1)))]
        vals = ask_numbers(
                parent=self.host,
                title=title,
                fields=fields,
                near=near,
                clearance=clearance)
        self.items.drop(marker)
        if vals is None:
            return None

        if which == "origin":
            new = replace(axes, x0=vals[0], y0=vals[1])
        elif which == "x":
            new = replace(axes, x1=vals[0])
        else:
            new = replace(axes, y1=vals[0])

        try:
            new.validate()
        except ValueError:
            QMessageBox.warning(
                    self.host,
                    "Edit axes",
                    "A reference point must have a different value from the origin.")
            return None

        return new

    # --------------------------------------------- The circle shown near an axis point
    def set_near(self, which: str | None) -> None:
        """Note which axis point the pointer is near (None = none): its circle and cross-hairs are
        shown, and the axes too if they are hidden."""
        if which == self.near_point:
            return

        was_forced = self.near_point is not None and not self.host.doc.axes_visible
        if self._near_marker is not None:
            self.items.drop(self._near_marker)
            self._near_marker = None
        self.near_point = which
        if which is not None:
            self._near_marker = self.items.marker(self.axis_point_position(which))
        if was_forced != (which is not None and not self.host.doc.axes_visible):
            self.host.redraw_overlays()

    def update_near(self, scene_pt: QPointF) -> None:
        """The pointer moved (while not picking): show the circle when it is near an axis point.
        When picking, or without axes, the circle is taken away."""
        host = self.host
        if self._active is None and host.doc.axes is not None and host.image is not None:
            self.set_near(self._point_at(self.view.viewport_point(scene_pt.x(), scene_pt.y())))
        else:
            self.set_near(None)
