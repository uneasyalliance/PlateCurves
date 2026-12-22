#
#  display.py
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

"""How things are shown on the graph, apart from what they are: whether an element and its label are
visible, where its label has been moved to, and what is behind the label. These are saved in the files
together with the thing they belong to. No Qt."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum

from .aliases import ImageVector, JsonDict


class Background(Enum):
    """What is behind a label's text."""

    OPAQUE = "opaque"
    TRANSLUCENT = "translucent"
    TRANSPARENT = "transparent"


DEFAULT_BACKGROUND = Background.TRANSPARENT


class Visibility(Enum):
    """The three states of an element that has a label: both shown, the element alone shown, or both
    hidden. (A label can't be shown without its element, so there is no fourth state.)"""

    SHOWN = "shown"
    LABEL_HIDDEN = "label_hidden"
    HIDDEN = "hidden"

    def element_shown(self) -> bool:
        return self is not Visibility.HIDDEN

    def label_shown(self) -> bool:
        return self is Visibility.SHOWN


# TODO is this name misleading, because it contains the background too?
# either this should be renamed or the background should be stored separately?
@dataclass(frozen=True)
class Placement:
    """Where a label is relative to its default position (image pixels; 0, 0 = not moved), and what
    is behind its text. Being an offset, a moved label follows its element when the element changes."""

    dx_px: float = 0.0
    dy_px: float = 0.0
    background: Background = DEFAULT_BACKGROUND
    border: bool = False  # a thin black border around the label

    @property
    def offset(self) -> ImageVector:
        """How far the label has been moved from its default place, in image pixels."""
        return ImageVector(x=self.dx_px, y=self.dy_px)

    def with_offset(self, offset: ImageVector) -> Placement:
        return replace(self, dx_px=offset.x, dy_px=offset.y)

    def with_background(self, background: Background) -> Placement:
        return replace(self, background=background)

    def to_dict(self) -> JsonDict:
        data: JsonDict = {"dx_px": self.dx_px,
                          "dy_px": self.dy_px,
                          "background": self.background.value}
        if self.border:  # (written only when on, so files without borders are unchanged)
            data["border"] = True
        return data

    @classmethod
    def from_dict(cls, data: JsonDict | None) -> Placement:
        """From the saved form (the data must already have passed validate_document()); None or
        missing values give the defaults."""
        if data is None:
            return cls()

        return cls(
                dx_px=float(data.get("dx_px", 0.0)),
                dy_px=float(data.get("dy_px", 0.0)),
                background=Background(data.get("background", DEFAULT_BACKGROUND.value)),
                border=bool(data.get("border", False)))


@dataclass
class LabelAdjustment:
    """What the user has changed about one label. Whatever has the label (a limit, a load line, the axes, a free
    label) holds one, and code that works on a label keeps a reference to it: it is changed in place, so the
    reference means the same label after a change. Which label it is goes by `is`; `==` compares the contents (as
    the limits, load lines and axes that hold one do)."""

    placement: Placement = Placement()


@dataclass(frozen=True)
class ElementDisplay:
    """How an element that can be hidden (a max power / voltage / current limit) and its label are shown."""

    visibility: Visibility = Visibility.SHOWN
    adjustment: LabelAdjustment = field(default_factory=LabelAdjustment)  # of the element's label

    def to_dict(self) -> JsonDict:
        return {"visibility": self.visibility.value, "label": self.adjustment.placement.to_dict()}

    @classmethod
    def from_dict(cls, data: JsonDict) -> ElementDisplay:
        # RI#23: `data` is never None: it is the element's own saved object (a limit, the AC load line), which the
        # callers have found present (null there means the element is not defined). Placement.from_dict and
        # LabelDisplay.from_dict take None because a label's placement may be left out of a file.
        return cls(
                visibility=Visibility(data.get("visibility", Visibility.SHOWN.value)),
                adjustment=LabelAdjustment(Placement.from_dict(data.get("label"))))


@dataclass(frozen=True)
class LabelDisplay:
    """How a label that belongs to something that is always shown (the load line, the operating point) is
    shown: whether it is, and what the user has changed about it."""

    visible: bool = True
    adjustment: LabelAdjustment = field(default_factory=LabelAdjustment)

    def to_dict(self) -> JsonDict:
        data: JsonDict = self.adjustment.placement.to_dict()
        if not self.visible:  # (written only when hidden)
            data["visible"] = False
        return data

    @classmethod
    def from_dict(cls, data: JsonDict | None) -> LabelDisplay:
        if data is None:
            return cls()

        # RI#23: `visible` is taken as it is, without bool(...) (validation has checked it is true or false)
        return cls(visible=data.get("visible", True), adjustment=LabelAdjustment(Placement.from_dict(data)))
