#
#  axis_tool.py
#  Copyright (C) John Fetkovich 2026
#
#  This file is part of Plate Curve Grapher.
#
#  Plate Curve Grapher is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  Plate Curve Grapher is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with Plate Curve Grapher. If not, see <http://www.gnu.org/licenses/>.
#

"""The axis tool: defining the axes (three clicks), editing the values of an axis point, choosing a
new position for an axis point, and the circle shown when the pointer is near a point.

`AxisTool` is what the window uses. It owns the things the parts share (the view, the temporary
markers and guide lines in `GuideItems`) and starts one picking tool at a time: `DefineAxesTool` or
`AxisPointTool`. Editing the values of a point and the hover circle are in `AxisTool` itself.
It belongs to `GraphMode`. The window gives it these
things (`host`): the attributes doc, image and image_item, and the methods show_status_message(text),
show_prompt(text), clear_prompt(), commit(message=), redraw_overlays() and animate_to_fit()."""
from __future__ import annotations

import math
from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from PySide6.QtCore import QLineF
from PySide6.QtWidgets import (
        QGraphicsEllipseItem,
        QGraphicsItem,
        QGraphicsLineItem,
        QGraphicsScene,
        QMessageBox)

from ... import strings as STR
from ...core.aliases import Anchor, GlobalPoint, ImagePoint, ImageVector, Rect, Segment, ViewportPoint
from ...core.axis_calibration import (
        AXIS_POINT_NAMES,
        MIN_AXIS_FRACTION,
        AxisCalibration,
        AxisPoint,
        axes_acceptable,
        axis_directions,
        nearest_axis_point)
from ..dialogs import NumberField, ask_numbers
from ..qt_points import qpointf
from ...core.geometry import clip_segment
from ...core.constants import AUTO_ZOOM
from ..style import MARKER_COLOR, MARKER_SIZE, Z_GUIDE, Z_MARKER, cosmetic_pen

if TYPE_CHECKING:
    from ..graph_view import GraphView
    from ..main_window import MainWindow

NEAR_RADIUS = MARKER_SIZE / 2  # screen pixels: the pointer is "on" an axis point inside its blue circle

DEFINE_PROMPTS = [STR.AXES_PROMPT_ORIGIN, STR.AXES_PROMPT_X, STR.AXES_PROMPT_Y]
# Steps 2 and 3 of defining axes: the title and the units of the value popup
AXIS_POINT_STEPS = [
        (STR.AXIS_POINT_X, STR.AXIS_X_UNITS),
        (STR.AXIS_POINT_Y, STR.AXIS_Y_UNITS)]
SELECT_NEW_WARNINGS = {  # shown in the message area at the bottom of the window
        AxisPoint.ORIGIN: STR.AXIS_WARNING_ORIGIN,
        AxisPoint.X: STR.AXIS_WARNING_X,
        AxisPoint.Y: STR.AXIS_WARNING_Y}


def all_prompts() -> list[str]:
    """Every prompt this tool shows in the instructions section."""
    selecting = [
            STR.AXIS_SELECT_NEW_PROMPT.format(name=AXIS_POINT_NAMES[which], warning=SELECT_NEW_WARNINGS[which])
            for which in SELECT_NEW_WARNINGS]
    return [*DEFINE_PROMPTS, *selecting]


class SnappedPoint(NamedTuple):
    """An axis point as it will be used."""
    point: ImagePoint
    length: float  # its distance from the origin along its axis (signed for the Y axis)


class PickedOrigin(NamedTuple):
    """What the origin step of defining axes gave."""
    point: ImagePoint
    x0_V: float  # the volts at the origin
    y0_mA: float  # the milliamps at the origin


class PickedXAxis(NamedTuple):
    """What the X point step of defining axes gave."""
    angle_deg: float  # the tilt of the X axis (it sets the tilt of the whole rectangle)
    x_len_px: float  # the distance from the origin to the X point, in image pixels
    x1_V: float  # the volts at the X point


class PopupAnchor(NamedTuple):
    """Where a popup has to stay clear of."""
    near: GlobalPoint  # the screen position of the point
    clearance: int  # pixels


class GuideItems:
    """The click markers and guide lines now in the scene. They are removed together."""

    def __init__(self, scene: QGraphicsScene) -> None:
        self._scene = scene
        self._items: list[QGraphicsItem] = []

    def marker(self, pt: ImagePoint) -> QGraphicsEllipseItem:
        """A circle with cross-hairs as long as its diameter, at a picked point. It has the
        same size on the screen at any zoom. The
        cross-hairs are children of the circle, so they go when it goes."""
        r = MARKER_SIZE / 2  # screen pixels
        pen = cosmetic_pen(color=MARKER_COLOR, width=2)
        m = QGraphicsEllipseItem(-r, -r, 2 * r, 2 * r)
        m.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        m.setPos(qpointf(pt))
        m.setPen(pen)
        m.setZValue(Z_MARKER)
        for x1, y1, x2, y2 in (
                (-r, 0, r, 0),
                (0, -r, 0, r)):
            QGraphicsLineItem(x1, y1, x2, y2, m).setPen(pen)
        self._scene.addItem(m)
        self._items.append(m)
        return m

    def guide_line(self, width: float, line: QLineF | None = None) -> QGraphicsLineItem:
        """A thin guide line in the marker color. Without `line` it is hidden until it is given
        one with setLine()."""
        item = QGraphicsLineItem() if line is None else QGraphicsLineItem(line)
        item.setPen(cosmetic_pen(color=MARKER_COLOR, width=width))
        item.setZValue(Z_GUIDE)
        if line is None:
            item.setVisible(False)
        self._scene.addItem(item)
        self._items.append(item)
        return item

    def drop(self, item: QGraphicsItem) -> None:
        if item in self._items:
            self._items.remove(item)
        self._scene.removeItem(item)

    def clear(self) -> None:
        for m in self._items:
            if m.scene() is not None:
                self._scene.removeItem(m)
        self._items.clear()


class DefineAxesTool:
    """Defining the axes: three clicks (origin, X point, Y point), each followed by a popup for
    the data value. `step` is None when idle, else 0..2."""

    cancel_message = STR.AXES_MSG_CANCELLED

    def __init__(self, owner: AxisTool) -> None:
        self._owner = owner  # the AxisTool: view, host, _guide_items, popup_anchor(), image_line(), cancel()
        self._step: int | None = None
        self._picked_origin: PickedOrigin | None = None  # what has been picked so far: after step 0
        self._picked_x_axis: PickedXAxis | None = None  # after step 1 (the Y point completes the axes)
        self._snap_cross: QGraphicsLineItem | None = None  # line across the snap guide that follows the pointer

    def reset(self) -> None:
        self._step = None
        self._picked_origin = None
        self._picked_x_axis = None
        self._snap_cross = None

    def _origin(self) -> PickedOrigin:
        """The origin picked in step 0 (the steps after it need it)."""
        assert self._picked_origin is not None
        return self._picked_origin

    def _x_axis(self) -> PickedXAxis:
        """The X point picked in step 1 (step 2 needs it)."""
        assert self._picked_x_axis is not None
        return self._picked_x_axis

    def begin(self) -> None:
        self._picked_origin = None
        self._picked_x_axis = None
        self._step = 0
        self._owner.view.set_picking(True)
        self._owner.host.show_prompt(DEFINE_PROMPTS[0])
        self._show_expected_point(step=0)

    def _show_expected_point(self, step: int) -> None:
        """Zoom in (AUTO_ZOOM times the fit size) and pan toward where the point for this step
        is expected. The origin: the bottom left corner of the image is in the bottom left
        corner of the window. The X point: against the right edge, level with the origin. The
        Y point: against the top edge, above the origin."""
        if self._owner.host.image_item is None:
            return

        bounds = self._owner.host.image_item.sceneBoundingRect()
        x: Anchor
        y: Anchor
        if step == 0:
            x, y = "low", "high"
        elif step == 1:
            x, y = "high", self._origin().point.y
        else:
            x, y = self._origin().point.x, "low"

        self._owner.view.animate_to(
                x=x,
                y=y,
                bounds=bounds,
                magnification=AUTO_ZOOM)

    def _snap_axis_point(self, step: int, pt: ImagePoint) -> SnappedPoint:
        """The point picked for step 1 or 2 as it will be used, and its distance from the origin
        along its axis (signed for the Y axis). The X point is used as clicked. The Y point is
        snapped onto the line through the origin at right angles to the X axis."""
        origin = self._origin().point
        away = origin.vector_to(pt)
        if step == 1:
            return SnappedPoint(point=pt, length=away.length)

        v = axis_directions(self._x_axis().angle_deg).y
        d = away.dot_product(v)
        return SnappedPoint(point=origin.moved(vector=v, factor=d), length=d)

    def _min_axis_length(self, step: int) -> float:
        """Shortest allowed axis for step 1 (X, against the image width) or 2 (Y, height)."""
        image = self._owner.host.image
        assert image is not None
        return MIN_AXIS_FRACTION * (image.width() if step == 1 else image.height())

    def _start_snap_guide(self) -> None:
        """For the Y point: draw the line it snaps to (through the origin, at right angles to the
        X axis, as long as the image) and a line across it that follows the pointer."""
        origin = self._origin().point
        v = axis_directions(self._x_axis().angle_deg).y
        guide = self._owner.image_line(through=origin, direction=v)
        if guide is not None:
            self._owner._guide_items.guide_line(width=1, line=guide)
        self._snap_cross = self._owner._guide_items.guide_line(width=2)  # shown when the pointer moves

    def hover(self, scene_pt: ImagePoint) -> None:
        """While picking the X or Y point: show the "not allowed" pointer where the axis would
        be too short, and move the line across the snap guide to where the Y point would go."""
        step = self._step
        if step is None or step == 0:
            return

        pt, length = self._snap_axis_point(step=step, pt=scene_pt)
        self._owner.view.set_blocked(abs(length) < self._min_axis_length(step))
        if step == 2 and self._snap_cross is not None:
            u = axis_directions(self._x_axis().angle_deg).x
            line = self._owner.image_line(through=pt, direction=u)
            self._snap_cross.setVisible(line is not None)
            if line is not None:
                self._snap_cross.setLine(line)

    def click(self, pt: ImagePoint) -> None:
        """A click at scene position `pt`: take it as the point for the current step."""
        owner, host = self._owner, self._owner.host
        step = self._step
        assert step is not None
        if step > 0:
            pt, length = self._snap_axis_point(step=step, pt=pt)
            if abs(length) < self._min_axis_length(step):
                QMessageBox.warning(host, STR.AXES_DEFINE, STR.AXIS_TOO_SHORT)
                return

        marker = owner._guide_items.marker(pt)
        near, clearance = owner.popup_anchor(pt)  # popups must not cover the point

        if step == 0:
            vals = ask_numbers(
                    parent=host,
                    title=STR.AXIS_ORIGIN_TITLE,
                    fields=[NumberField(label=f"{STR.AXIS_X_UNITS}:", text="0.0"),
                            NumberField(label=f"{STR.AXIS_Y_UNITS}:", text="0.0")],
                    near=near,
                    clearance=clearance)
            if vals is None:
                owner._guide_items.drop(marker)  # stay on this step; click again
                return

            self._picked_origin = PickedOrigin(point=pt, x0_V=vals[0], y0_mA=vals[1])
        else:  # steps 1 and 2: the X and Y axis reference points
            title, units = AXIS_POINT_STEPS[step - 1]
            vals = ask_numbers(
                    parent=host,
                    title=title,
                    fields=[NumberField(label=f"{units}:", text="")],
                    near=near,
                    clearance=clearance)
            if vals is None:
                owner._guide_items.drop(marker)  # stay on this step; click again
                return

            origin = self._origin()
            origin_value = origin.x0_V if step == 1 else origin.y0_mA
            if vals[0] == origin_value:
                QMessageBox.warning(
                        host,
                        STR.AXES_DEFINE,
                        STR.AXIS_SAME_VALUE)
                owner._guide_items.drop(marker)
                return

            if step == 1:
                # The X axis sets the tilt of the whole rectangle
                angle = origin.point.vector_to(pt).angle_deg
                self._picked_x_axis = PickedXAxis(angle_deg=angle, x_len_px=length, x1_V=vals[0])

        if step < 2:
            self._step = step + 1
            host.show_prompt(DEFINE_PROMPTS[step + 1])
            if step == 1:
                self._start_snap_guide()
            self._show_expected_point(step=step + 1)
            return

        # All three points collected: this click is the Y point, so `length` and `vals[0]` are its own
        origin, x_axis = self._origin(), self._x_axis()
        cal = AxisCalibration(
                origin_x_px=origin.point.x,
                origin_y_px=origin.point.y,
                angle_deg=x_axis.angle_deg,
                x_len_px=x_axis.x_len_px,
                y_len_px=length,
                x0_V=origin.x0_V,
                y0_mA=origin.y0_mA,
                x1_V=x_axis.x1_V,
                y1_mA=vals[0])
        try:
            cal.validate()
        except ValueError as exc:
            owner.cancel(message=None)
            QMessageBox.warning(host, STR.AXES_DEFINE, STR.AXES_DEFINE_FAILED.format(detail=exc))
            return

        owner.cancel(message=None)
        host.doc.axes = cal
        host.commit(message=STR.AXES_MSG_DEFINED)
        host.animate_to_fit()  # back to the whole image


class AxisPointTool:
    """Choosing a new position for an axis point (the "Select new <point>" menu item)."""

    cancel_message = STR.AXES_MSG_SELECT_CANCELLED

    def __init__(self, owner: AxisTool) -> None:
        self._owner = owner  # the AxisTool
        self._which: AxisPoint | None = None  # the axis point being moved while choosing, else None
        self._original: AxisCalibration | None = None  # the axes before the move
        self._guide: QGraphicsLineItem | None = None  # the line the other point goes on
        self._cross: QGraphicsLineItem | None = None  # the line across it, at the other point's new position

    def reset(self) -> None:
        self._which = None
        self._original = None
        self._guide = None
        self._cross = None

    def begin(self, which: AxisPoint) -> None:
        """Zoom in on the point (no circle is shown); the next click on the image is the new
        position, and the view zooms back out (Esc cancels and keeps the zoom). Like defining a
        point, a guide shows where the other reference point will go, and the warning is in the
        message area."""
        owner = self._owner
        self._which = which
        self._original = owner.host.doc.axes
        owner.view.set_picking(True)
        image_item = owner.host.image_item
        assert image_item is not None
        pt = owner.axis_point_position(which)
        if which is not AxisPoint.ORIGIN:
            self._start_guide()
        owner.host.show_prompt(
                STR.AXIS_SELECT_NEW_PROMPT.format(
                        name=AXIS_POINT_NAMES[which],
                        warning=SELECT_NEW_WARNINGS[which]))
        owner.view.animate_to(
                x=pt.x,
                y=pt.y,
                bounds=image_item.sceneBoundingRect(),
                magnification=AUTO_ZOOM)

    def _candidate(self, pt: ImagePoint) -> AxisCalibration:
        """The axes with the point being moved put at scene position `pt`."""
        original, which = self._original, self._which
        assert original is not None and which is not None
        move = {AxisPoint.ORIGIN: original.with_origin_at,
                AxisPoint.X: original.with_x_end_at,
                AxisPoint.Y: original.with_y_end_at}[which]
        return move(pt)

    def _acceptable(self, candidate: AxisCalibration) -> bool:
        image = self._owner.host.image
        assert image is not None
        return axes_acceptable(
                axes=candidate,
                width=image.width(),
                height=image.height(),
                lengths=self._which is not AxisPoint.ORIGIN)

    def _start_guide(self) -> None:
        """Two image-sized lines, drawn when the pointer moves: the line the other reference point
        will be on (through the origin, at right angles to the axis being moved), and a line
        across it, parallel to the axis being moved, at the other point's new position."""
        self._guide = self._owner._guide_items.guide_line(width=1)
        self._cross = self._owner._guide_items.guide_line(width=2)

    def hover(self, pt: ImagePoint) -> None:
        """The pointer is at scene position `pt`: show whether the point could go there."""
        candidate = self._candidate(pt)
        self._owner.view.set_blocked(not self._acceptable(candidate))
        guide, cross = self._guide, self._cross
        if self._which is AxisPoint.ORIGIN or guide is None or cross is None:
            return

        # Moving one reference point turns both axes, so the other reference point moves too. Two lines show where
        # it would go: `guide` along its axis, through the origin, and `cross` at right angles to that, through the
        # point itself. All of this is as it would be after the move: `other_point` is the reference point that is not
        # being moved, `other_axis` the direction of its axis, `moved_axis` that of the point being moved.
        x_axis, y_axis = candidate.directions()
        if self._which is AxisPoint.X:
            other_point, other_axis, moved_axis = candidate.y_end(), y_axis, x_axis
        else:
            other_point, other_axis, moved_axis = candidate.x_end(), x_axis, y_axis

        for item, through, direction in ((guide, candidate.origin(), other_axis), (cross, other_point, moved_axis)):
            line = self._owner.image_line(through=through, direction=direction)
            item.setVisible(line is not None)
            if line is not None:
                item.setLine(line)

    def click(self, pt: ImagePoint) -> None:
        """A click while choosing a new position. The move and the data values are accepted or rejected
        together: the popup with the point's values (filled in) must be accepted with valid values,
        or nothing changes. There is no popup if the position did not change, or if the origin was
        (0, 0) and is the point moved."""
        owner, host = self._owner, self._owner.host
        which, original = self._which, self._original
        assert which is not None and original is not None
        candidate = self._candidate(pt)
        if not self._acceptable(candidate):
            QMessageBox.warning(
                    host,
                    STR.AXIS_SELECT_NEW_TITLE,
                    STR.AXIS_OFF_IMAGE)
            return

        owner.cancel(message=None)
        name = AXIS_POINT_NAMES[which].capitalize()
        if candidate == original:
            host.show_status_message(STR.NO_CHANGE)
        else:
            accepted: AxisCalibration | None = candidate
            if not (which is AxisPoint.ORIGIN and original.x0_V == 0 and original.y0_mA == 0):
                accepted = owner.ask_point_values(axes=candidate, which=which, at=pt)

            if accepted is None:
                host.show_status_message(STR.AXIS_MSG_NOT_MOVED.format(name=name))
            else:
                host.doc.axes = accepted
                moved = STR.AXIS_MSG_MOVED_VALUES if accepted != candidate else STR.AXIS_MSG_MOVED
                host.commit(message=moved.format(name=name, warning=SELECT_NEW_WARNINGS[which]))

        host.animate_to_fit()  # back to the whole image


class AxisTool:
    def __init__(self, view: GraphView, scene: QGraphicsScene, host: MainWindow) -> None:
        self.view = view
        self._scene = scene
        self.host = host
        self._guide_items = GuideItems(scene)  # click markers and guide lines now in the scene
        self._define = DefineAxesTool(self)
        self._axis_point_tool = AxisPointTool(self)
        self._active: DefineAxesTool | AxisPointTool | None = None  # the picking tool in use, or None
        self.near_point: AxisPoint | None = None  # the axis point the pointer is near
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
        self._active = self._define
        self._define.begin()
        self.host.update_menus()

    def select_new_axis_point(self, which: AxisPoint) -> None:
        """Start choosing a new position for an axis point (see AxisPointTool)."""
        if not self._can_edit():
            return

        self.set_near(None)
        self._active = self._axis_point_tool
        self._axis_point_tool.begin(which)
        self.host.update_menus()

    def cancel(self, message: str | None) -> None:
        self._active = None
        self._define.reset()
        self._axis_point_tool.reset()
        self.near_point = None  # the temp items, with the marker, go now
        self._near_marker = None
        self.view.set_picking(False)
        self._guide_items.clear()
        self.host.clear_prompt()
        if message:
            self.host.show_status_message(message)
        self.host.update_menus()

    def on_pick_hover(self, scene_pt: ImagePoint) -> None:
        """The pointer moved while picking."""
        if self._active is not None:
            self._active.hover(scene_pt)

    def on_click(self, pt: ImagePoint) -> None:
        """A click at scene position `pt` (sent only while picking)."""
        if self._active is not None:
            self._active.click(pt)

    # --------------------------------------------- Helpers the picking tools use
    def popup_anchor(self, pt: ImagePoint) -> PopupAnchor:
        """Where a scene point is on the screen, and how far a popup has to stay from it to
        clear the point's marker."""
        near = self.view.global_point(pt)
        return PopupAnchor(near=near, clearance=MARKER_SIZE // 2 + 24)

    def image_line(self, through: ImagePoint, direction: ImageVector) -> QLineF | None:  # `direction`: a unit vector
        """The part of the line through `through` in `direction` that lies on the image, as a QLineF, or None if
        none of it does."""
        image = self.host.image
        assert image is not None
        w, h = image.width(), image.height()
        reach = 3 * math.hypot(w, h)
        seg = clip_segment(
                segment=Segment(
                        start=through.moved(vector=direction, factor=-reach),
                        end=through.moved(vector=direction, factor=reach)),
                area=Rect(top_left=ImagePoint(x=0, y=0), bottom_right=ImagePoint(x=w, y=h)))
        if seg is None:
            return None

        return QLineF(qpointf(seg.start), qpointf(seg.end))

    def axis_point_position(self, which: AxisPoint) -> ImagePoint:
        """Scene position of an axis point."""
        a = self.host.doc.axes
        assert a is not None
        return a.axis_points()[which]

    def _point_at(self, here: ViewportPoint) -> AxisPoint | None:
        """Which axis point (if any) the viewport position `here` ((x, y) in pixels) is on: within the
        radius of the blue circle shown at a point (NEAR_RADIUS screen pixels, whatever the zoom)."""
        axes = self.host.doc.axes
        assert axes is not None
        points = {which: self.view.viewport_point(point) for which, point in axes.axis_points().items()}
        return nearest_axis_point(
                points=points,
                point=here,
                radius=NEAR_RADIUS)

    # --------------------------------------------- Editing the axes (right-click menu)
    def _can_edit(self) -> bool:
        return self.host.doc.axes is not None and self.host.image is not None and self._active is None

    def axis_point_near(self, global_pos: GlobalPoint) -> AxisPoint | None:
        """Which axis point (if any) a right click at this screen position is on."""
        return self._point_at(self.view.viewport_point_of_global(global_pos))

    def edit_axis_point(self, which: AxisPoint) -> None:
        """Change the data value(s) of an axis point, with the popup used to define it (but filled in
        with the current values)."""
        if not self._can_edit():
            return

        a = self.host.doc.axes
        assert a is not None
        new = self.ask_point_values(axes=a, which=which, at=self.axis_point_position(which))
        if new is None:
            return

        if new == a:
            self.host.show_status_message(STR.NO_CHANGE)
            return

        self.host.doc.axes = new
        self.host.commit(message=STR.AXIS_MSG_VALUES_CHANGED.format(name=AXIS_POINT_NAMES[which].capitalize()))

    def ask_point_values(self,
                         axes: AxisCalibration,
                         which: AxisPoint,
                         at: ImagePoint) -> AxisCalibration | None:
        """The popup for the data value(s) of axis point `which` of `axes`, filled in with the
        current values; a marker shows the point at scene position `at`. Returns the axes with the
        new values, or None if the popup was cancelled or the values are not valid (a warning is
        shown then)."""
        marker = self._guide_items.marker(at)
        near, clearance = self.popup_anchor(at)
        if which is AxisPoint.ORIGIN:
            title = STR.AXIS_ORIGIN_TITLE
            fields = [NumberField(label=f"{STR.AXIS_X_UNITS}:", text=repr(float(axes.x0_V))),
                      NumberField(label=f"{STR.AXIS_Y_UNITS}:", text=repr(float(axes.y0_mA)))]
        elif which is AxisPoint.X:
            title, units = AXIS_POINT_STEPS[0]
            fields = [NumberField(label=f"{units}:", text=repr(float(axes.x1_V)))]
        else:
            title, units = AXIS_POINT_STEPS[1]
            fields = [NumberField(label=f"{units}:", text=repr(float(axes.y1_mA)))]

        vals = ask_numbers(
                parent=self.host,
                title=title,
                fields=fields,
                near=near,
                clearance=clearance)
        self._guide_items.drop(marker)
        if vals is None:
            return None

        if which is AxisPoint.ORIGIN:
            new = replace(axes, x0_V=vals[0], y0_mA=vals[1])
        elif which is AxisPoint.X:
            new = replace(axes, x1_V=vals[0])
        else:
            new = replace(axes, y1_mA=vals[0])

        try:
            new.validate()
        except ValueError:
            QMessageBox.warning(
                    self.host,
                    STR.AXES_EDIT,
                    STR.AXIS_REFERENCE_SAME_VALUE)
            return None

        return new

    # --------------------------------------------- The circle shown near an axis point
    # TODO can the following 2 functions be combined?

    # TODO rename set_near_point
    def set_near(self, which: AxisPoint | None) -> None:
        """Note which axis point the pointer is near (None = none): its circle and cross-hairs are
        shown, and the axes too if they are hidden."""
        if which == self.near_point:
            return

        was_forced = self.near_point is not None and self.host.doc.axes_hidden()
        if self._near_marker is not None:
            self._guide_items.drop(self._near_marker)
            self._near_marker = None
        self.near_point = which
        if which is not None:
            self._near_marker = self._guide_items.marker(self.axis_point_position(which))
        if was_forced != (which is not None and self.host.doc.axes_hidden()):
            self.host.redraw_overlays()

    # TODO rename update_near_point
    def update_near(self, scene_pt: ImagePoint) -> None:
        """The pointer moved (while not picking): show the circle when it is near an axis point.
        When picking, or without axes, the circle is taken away."""
        host = self.host
        if (self._active is None
            and host.doc.axes is not None
            and host.image is not None):
            self.set_near(self._point_at(self.view.viewport_point(scene_pt)))
        else:
            self.set_near(None)
