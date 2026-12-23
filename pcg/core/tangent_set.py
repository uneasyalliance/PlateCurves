#
#  tangent_set.py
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

"""The grid voltage tangents of one load line, DC or AC, and whether they and their grid voltages are shown. No Qt."""
from __future__ import annotations

from dataclasses import dataclass, field

from .aliases import JsonDict
from .grid_rules import calculable, grid_ordered
from .grid_tangent import GridTangent

# The keys of a tangent set in the saved files: they are written among those of the load line that has it
TANGENT_FLAG_KEYS = ("grid_tangents_visible", "grid_labels_visible")  # (true or false; written only when false)
TANGENT_KEYS = ("grid_tangents", *TANGENT_FLAG_KEYS)


@dataclass
class TangentSet:
    """The tangents marked where a load line crosses the grid voltage curves (see grid_rules.py). They are valid for that
    line only and go with it."""

    # always by increasing plate voltage (marking inserts in place, a file is checked, and editing a grid voltage keeps
    # the plate voltage), so the grid voltages should decrease
    points: list[GridTangent] = field(default_factory=list)
    visible: bool = True  # the tangents are drawn
    labels_visible: bool = True  # the grid voltages are written next to them

    def ordered(self) -> bool:
        """True if the grid voltages of the tangents decrease as their plate voltages increase (editing a grid voltage
        can break it, after a warning, and a file may have it broken)."""
        return grid_ordered(self.points)

    def calculable(self) -> list[GridTangent]:
        """The tangents to calculate from: all of them if their grid voltages are in order, else none."""
        return calculable(self.points)

    def to_dict(self) -> JsonDict:
        """The saved keys (see TANGENT_KEYS): the tangents only when there are any, a flag only when it is false."""
        data: JsonDict = {}
        if self.points:
            data["grid_tangents"] = [tangent.to_dict() for tangent in self.points]
        if not self.visible:
            data["grid_tangents_visible"] = False
        if not self.labels_visible:
            data["grid_labels_visible"] = False
        return data

    @classmethod
    def from_dict(cls, data: JsonDict) -> TangentSet:
        """From the keys of a load line's saved form (the data must already have passed validate_document())."""
        return cls(
                points=[GridTangent.from_dict(tangent) for tangent in data.get("grid_tangents") or []],
                visible=bool(data.get("grid_tangents_visible", True)),
                labels_visible=bool(data.get("grid_labels_visible", True)))
