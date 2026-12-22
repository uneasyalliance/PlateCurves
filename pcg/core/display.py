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

from dataclasses import dataclass
from enum import Enum

from .aliases import ImageVector, JsonDict


class Background(Enum):
    """What is behind a label's text."""

    OPAQUE = "opaque"
    TRANSLUCENT = "translucent"
    TRANSPARENT = "transparent"


DEFAULT_BACKGROUND = Background.TRANSPARENT


class LabeledElementVisibility(Enum):
    """The three states of an element that has a label: both shown, the element alone shown, or both
    hidden. (A label can't be shown without its element, so there is no fourth state.)"""

    SHOWN = "shown"
    LABEL_HIDDEN = "label_hidden"
    HIDDEN = "hidden"

    def element_shown(self) -> bool:
        return self is not LabeledElementVisibility.HIDDEN

    def label_shown(self) -> bool:
        return self is LabeledElementVisibility.SHOWN

    @classmethod
    def from_dict(cls, data: JsonDict) -> LabeledElementVisibility:
        """From the saved object of the element (a limit, the AC load line); shown if it is left out."""
        return cls(data.get("visibility", cls.SHOWN.value))


@dataclass
class LabelAdjustment: # TODO could this have a better name like `LabelEdits`? some variable names referencing it would need to change too.
    """What the user has changed about one label. Whatever has the label (a limit, a load line, the axes, a free
    label) holds one, and code that works on a label keeps a reference to it: it is changed in place, so the
    reference means the same label after a change. Which label is tested by `is`; `==` compares the contents (as
    the limits, load lines and axes that hold one do). Being an offset from the default position, a move is kept
    when the element changes: the label follows it."""

    offset: ImageVector = ImageVector(x=0.0, y=0.0)  # how far it has been moved from its default place
    background: Background = DEFAULT_BACKGROUND  # what is behind its text
    border: bool = False  # a thin black border around the label

    def to_dict(self) -> JsonDict:
        data: JsonDict = {"dx_px": self.offset.x,
                          "dy_px": self.offset.y,
                          "background": self.background.value}
        if self.border:  # (written only when on, so files without borders are unchanged)
            data["border"] = True
        return data

    @classmethod
    def from_dict(cls, data: JsonDict | None) -> LabelAdjustment:
        """From the saved form (the data must already have passed validate_document()); None or
        missing values give the defaults."""
        if data is None:
            return cls()

        return cls(
                offset=ImageVector(x=float(data.get("dx_px", 0.0)), y=float(data.get("dy_px", 0.0))),
                background=Background(data.get("background", DEFAULT_BACKGROUND.value)),
                border=bool(data.get("border", False)))


def labeled_element_to_dict(visibility: LabeledElementVisibility, label_adjustment: LabelAdjustment) -> JsonDict:
    """The saved keys of an element that has a label: what is shown of the two, and the label's adjustment."""
    return {"visibility": visibility.value, "label": label_adjustment.to_dict()}
