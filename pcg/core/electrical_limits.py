#
#  electrical_limits.py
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

"""The electrical limits that can be marked on the graph: max power (a curve), max voltage and max
current (lines). One table describes them all, so the commands, menus, files and drawing treat them
alike. No Qt in here."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from .. import strings as STR
from .aliases import JsonDict
from .axis_calibration import AxisCalibration
from .display import LabelAdjustment, LabeledElementVisibility, labeled_element_to_dict

if TYPE_CHECKING:
    from .document import Document

AxisValue = Callable[[AxisCalibration], float]  # picks one number out of the axes
# (axes, value) -> what is wrong (to follow the limit's description) if the limit would be off the graph, else None
OffGraphCheck = Callable[[AxisCalibration, float], str | None]


def _outside_range(low: AxisValue, high: AxisValue, unit: str) -> OffGraphCheck:
    """A function that checks a value against the graph's range in data units (picks `low` and `high`
    out of the axes)."""

    def check(axes: AxisCalibration, value: float) -> str | None:
        lo, hi = low(axes), high(axes)
        if lo <= value <= hi:
            return None

        return STR.LIMIT_OFF_GRAPH.format(
                low=STR.scaled(lo, unit),
                high=STR.scaled(hi, unit))

    return check


def _power_off_graph(axes: AxisCalibration, watts: float) -> str | None:
    """The curve I(mA) = 1000 * P / V falls as V rises, so it is on the graph exactly when its value at
    the right edge is not above the top and its value at the left edge (infinite at 0 V) is not below
    the bottom."""
    assert watts > 0  # RI#31: a limit is above zero (the define popup asks for it, file validation checks it, RI#2)
    plot = axes.data_rect()
    message = STR.LIMIT_POWER_OFF_GRAPH
    if plot.right <= 0:
        return message

    if 1000.0 * watts / plot.right > plot.bottom:
        return message

    if plot.left > 0 and 1000.0 * watts / plot.left < plot.top:
        return message

    return None


@dataclass(frozen=True)
class DefinedLimit:
    """A limit that has been defined: its value (in the limit's unit) and how it is shown. (A limit that
    is not defined is simply absent from `Document.limits`, so there is no "hidden but not defined".)"""

    value: float
    visibility: LabeledElementVisibility = LabeledElementVisibility.SHOWN
    label_adjustment: LabelAdjustment = field(default_factory=LabelAdjustment)


@dataclass(frozen=True)
class ElectricalLimit:
    key: str  # "power", "voltage" or "current"
    name: str  # as shown in menus and messages: "max plate dissipation"
    noun: str  # "curve" or "line"
    unit: str  # STR.UNIT_WATT, UNIT_VOLT or UNIT_MILLIAMP
    field_label: str  # label of the number box in the define popup
    file_key: str  # the key of the saved files holding the limit (null if it is not defined)
    value_key: str  # the key in that object holding the value
    off_graph: OffGraphCheck

    @property
    def remove_text(self) -> str:
        return STR.LIMIT_REMOVE.format(name=self.name)

    @property
    def description(self) -> str:
        """For status messages: "Max power curve"."""
        return STR.limit_description(name=self.name, noun=self.noun)

    def defined(self, doc: Document) -> DefinedLimit | None:
        return doc.limits.get(self.key)

    def value(self, doc: Document) -> float | None:
        defined = self.defined(doc)
        if defined is None:
            return None

        return defined.value

    # TODO why is an undefined limit SHOWN?
    def visibility(self, doc: Document) -> LabeledElementVisibility:
        """How the limit is shown (SHOWN for one that is not defined)."""
        defined = self.defined(doc)
        if defined is None:
            return LabeledElementVisibility.SHOWN

        return defined.visibility

    def visible(self, doc: Document) -> bool:
        """True unless the limit is hidden (also true for one that is not defined)."""
        return self.visibility(doc).element_shown()

    def define(self, doc: Document, value: float) -> None:
        """Set the value (replacing any earlier one) and show the limit. A label that was moved stays
        where it was put (relative to its new default position)."""
        defined = self.defined(doc)
        adjustment = LabelAdjustment() if defined is None else defined.label_adjustment
        doc.limits[self.key] = DefinedLimit(value=value, label_adjustment=adjustment)

    def remove(self, doc: Document) -> None:
        doc.limits.pop(self.key, None)

    def toggle_visible(self, doc: Document) -> None:
        """Hide a limit that is shown (with its label), or show one that is hidden (with its label)."""
        defined = self.defined(doc)
        if defined is None:
            return

        if defined.visibility.element_shown():
            shown = LabeledElementVisibility.HIDDEN
        else:
            shown = LabeledElementVisibility.SHOWN

        doc.limits[self.key] = replace(defined, visibility=shown)

    def to_dict(self, defined: DefinedLimit) -> JsonDict:
        return {
                self.value_key: defined.value,
                **labeled_element_to_dict(visibility=defined.visibility, label_adjustment=defined.label_adjustment)}

    def from_dict(self, data: JsonDict) -> DefinedLimit:
        """From the saved form (the data must already have passed validate_document())."""
        return DefinedLimit(
                value=float(data[self.value_key]),
                visibility=LabeledElementVisibility.from_dict(data),
                label_adjustment=LabelAdjustment.from_dict(data.get("label")))

    def problem(self, axes: AxisCalibration, value: float) -> str | None:
        """What is wrong (to follow `description`: "would be completely off the graph ...") if this value would put the
        limit completely off the graph, else None."""
        return self.off_graph(axes, value)


POWER = ElectricalLimit(
        key="power",
        name=STR.LIMIT_POWER_NAME,
        noun=STR.LIMIT_NOUN_CURVE,
        unit=STR.UNIT_WATT,
        field_label=STR.LIMIT_POWER_FIELD,
        file_key="max_power",
        value_key="value_W",
        off_graph=_power_off_graph)

VOLTAGE = ElectricalLimit(
        key="voltage",
        name=STR.LIMIT_VOLTAGE_NAME,
        noun=STR.LIMIT_NOUN_LINE,
        unit=STR.UNIT_VOLT,
        field_label=STR.LIMIT_VOLTAGE_FIELD.format(unit=STR.UNIT_VOLT),
        file_key="max_voltage",
        value_key="value_V",
        off_graph=_outside_range(
                low=lambda a: a.data_rect().left,
                high=lambda a: a.data_rect().right,
                unit=STR.UNIT_VOLT))

CURRENT = ElectricalLimit(
        key="current",
        name=STR.LIMIT_CURRENT_NAME,
        noun=STR.LIMIT_NOUN_LINE,
        unit=STR.UNIT_MILLIAMP,
        field_label=STR.LIMIT_CURRENT_FIELD.format(unit=STR.UNIT_MILLIAMP),
        file_key="max_current",
        value_key="value_mA",
        off_graph=_outside_range(
                low=lambda a: a.data_rect().top,
                high=lambda a: a.data_rect().bottom,
                unit=STR.UNIT_MILLIAMP))

ELECTRICAL_LIMITS = (POWER, VOLTAGE, CURRENT)  # the order of the menus
