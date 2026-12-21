#
#  tangent_line.py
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

"""The line the grid voltage tangents are marked on: the DC load line or the AC load line. No Qt.

The marking tool, the rules and the drawing work on a `TangentLine` and never ask which kind it is: each kind answers
the same questions (its tangents, where the line is, its current at a plate voltage) in its own way. A `TangentLine` is
a thin object made from the load line for the moment it is needed (`tangent_lines(line)`); the data stays in the
`LoadLine` (the DC tangents and flags) and in its `AcLoad` (the AC ones)."""
from __future__ import annotations

import math
from enum import Enum, auto
from typing import Protocol

from .aliases import DataPoint, Segment
from .axis_calibration import AxisCalibration
from .grid_tangent import GridTangent
from .load_line_model import LoadLine


class LineKind(Enum):
    DC = auto()
    AC = auto()


class TangentLine(Protocol):
    kind: LineKind

    def tangents(self) -> list[GridTangent]:
        """The tangents of this line (the list itself: it may be changed in place), by increasing plate voltage."""
        ...

    def set_tangents(self, tangents: list[GridTangent]) -> None: ...

    def tangents_visible(self) -> bool: ...

    def set_tangents_visible(self, visible: bool) -> None: ...

    def labels_visible(self) -> bool: ...

    def set_labels_visible(self, visible: bool) -> None: ...

    def line_visible(self) -> bool:
        """True if the line itself is shown (a hidden line is not there to point at)."""
        ...

    def current_at(self, plate_V: float) -> float: ...

    def spans(self, plate_V: float) -> bool:
        """True if the line has a place at this plate voltage."""
        ...

    def visible_part(self, axes: AxisCalibration) -> Segment[DataPoint] | None: ...

    def volts_at_fraction(self, axes: AxisCalibration, fraction: float) -> float | None:
        """The plate voltage `fraction` (0..1) of the way along the visible part, from its first end."""
        ...

    def operating_V(self) -> float | None:
        """The operating point's plate voltage (both lines go through it)."""
        ...

    def needs_operating_between(self) -> bool:
        """True if calculations rest on these tangents, so the operating point has to lie between two of them."""
        ...


def _fraction_volts(part: Segment[DataPoint] | None, fraction: float) -> float | None:
    if part is None:
        return None

    (v1, _), (v2, _) = part
    return v1 + fraction * (v2 - v1)


class DcTangentLine:
    """The DC load line's tangents."""
    kind = LineKind.DC

    def __init__(self, line: LoadLine) -> None:
        self._line = line

    def tangents(self) -> list[GridTangent]:
        return self._line.grid_tangents

    def set_tangents(self, tangents: list[GridTangent]) -> None:
        self._line.grid_tangents = tangents

    def tangents_visible(self) -> bool:
        return self._line.grid_tangents_visible

    def set_tangents_visible(self, visible: bool) -> None:
        self._line.grid_tangents_visible = visible

    def labels_visible(self) -> bool:
        return self._line.grid_labels_visible

    def set_labels_visible(self, visible: bool) -> None:
        self._line.grid_labels_visible = visible

    def line_visible(self) -> bool:
        return self._line.line_visible

    def current_at(self, plate_V: float) -> float:
        return self._line.current_at(plate_V)

    def spans(self, plate_V: float) -> bool:
        return self._line.spans(plate_V)

    def visible_part(self, axes: AxisCalibration) -> Segment[DataPoint] | None:
        return self._line.visible_part(axes)

    def volts_at_fraction(self, axes: AxisCalibration, fraction: float) -> float | None:
        return self._line.volts_at_fraction(axes=axes, fraction=fraction)

    def operating_V(self) -> float | None:
        return self._line.operating_V()

    def needs_operating_between(self) -> bool:
        return True


class AcTangentLine:
    """The AC load line's tangents (the line must have an AC load: `tangent_lines` makes one only then)."""
    kind = LineKind.AC

    def __init__(self, line: LoadLine) -> None:
        assert line.ac_load is not None
        self._line = line

    def tangents(self) -> list[GridTangent]:
        assert self._line.ac_load is not None
        return self._line.ac_load.grid_tangents

    def set_tangents(self, tangents: list[GridTangent]) -> None:
        assert self._line.ac_load is not None
        self._line.ac_load.grid_tangents = tangents

    def tangents_visible(self) -> bool:
        assert self._line.ac_load is not None
        return self._line.ac_load.grid_tangents_visible

    def set_tangents_visible(self, visible: bool) -> None:
        assert self._line.ac_load is not None
        self._line.ac_load.grid_tangents_visible = visible

    def labels_visible(self) -> bool:
        assert self._line.ac_load is not None
        return self._line.ac_load.grid_labels_visible

    def set_labels_visible(self, visible: bool) -> None:
        assert self._line.ac_load is not None
        self._line.ac_load.grid_labels_visible = visible

    def line_visible(self) -> bool:
        assert self._line.ac_load is not None
        return self._line.ac_load.display.visibility.element_shown()

    def current_at(self, plate_V: float) -> float:
        current = self._line.ac_current_at(plate_V)
        assert current is not None
        return current

    def spans(self, plate_V: float) -> bool:
        """The AC line runs across the whole plot: any plate voltage from 0 V up where its current is not negative."""
        if not math.isfinite(plate_V) or plate_V < 0:
            return False

        current = self._line.ac_current_at(plate_V)
        return current is not None and current >= 0

    def visible_part(self, axes: AxisCalibration) -> Segment[DataPoint] | None:
        return self._line.ac_visible_part(axes)

    def volts_at_fraction(self, axes: AxisCalibration, fraction: float) -> float | None:
        return _fraction_volts(part=self._line.ac_visible_part(axes), fraction=fraction)

    def operating_V(self) -> float | None:
        return self._line.operating_V()

    def needs_operating_between(self) -> bool:
        return True  # (the swing limits, the distortion estimate and the small-signal values all need it)


def tangent_lines(line: LoadLine | None) -> list[TangentLine]:
    """The lines of this load line that can have tangents: the DC line, and the AC line if it has an AC load."""
    if line is None:
        return []

    lines: list[TangentLine] = [DcTangentLine(line)]
    if line.ac_load is not None and line.operating_V() is not None:
        lines.append(AcTangentLine(line))
    return lines


def tangent_line_of(line: LoadLine | None, kind: LineKind) -> TangentLine | None:
    """The DC or the AC line of this load line (None if it has no such line that can have tangents now)."""
    return next((each for each in tangent_lines(line) if each.kind is kind), None)
