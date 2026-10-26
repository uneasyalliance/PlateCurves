"""The electrical limits that can be marked on the graph: max power (a curve), max voltage and max
current (lines). One table describes them all, so the commands, menus, files and drawing treat them
alike. No Qt in here."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from . import text
from .aliases import JsonDict
from .axis_calibration import AxisCalibration
from .display import ElementDisplay, Visibility

if TYPE_CHECKING:
    from .document import Document

AxisValue = Callable[[AxisCalibration], float]  # picks one number out of the axes
# (axes, value, noun) -> a warning if the limit would be off the graph, else None
OffGraphCheck = Callable[[AxisCalibration, float, str], str | None]


def _outside_range(low: AxisValue, high: AxisValue, unit: str) -> OffGraphCheck:
    """A function that checks a value against the graph's range in data units (picks `low` and `high`
    out of the axes)."""
    def check(axes: AxisCalibration, value: float, noun: str) -> str | None:
        lo, hi = low(axes), high(axes)
        if lo <= value <= hi:
            return None

        return text.LIMIT_OFF_GRAPH.format(
                noun=noun,
                low=lo,
                high=hi,
                unit=unit)

    return check


def _power_off_graph(axes: AxisCalibration, watts: float, noun: str) -> str | None:
    """The curve I(mA) = 1000 * P / V falls as V rises, so it is on the graph exactly when its value at
    the right edge is not above the top and its value at the left edge (infinite at 0 V) is not below
    the bottom."""
    x_lo, y_lo, x_hi, y_hi = axes.data_range()
    message = text.LIMIT_POWER_OFF_GRAPH.format(noun=noun)
    if x_hi <= 0:
        return message

    if 1000.0 * watts / x_hi > y_hi:
        return message

    if x_lo > 0 and 1000.0 * watts / x_lo < y_lo:
        return message

    return None


@dataclass(frozen=True)
class DefinedLimit:
    """A limit that has been defined: its value (in the limit's unit) and how it is shown. (A limit that
    is not defined is simply absent from `Document.limits`, so there is no "hidden but not defined".)"""

    value: float
    display: ElementDisplay = ElementDisplay()


@dataclass(frozen=True)
class ElectricalLimit:
    key: str  # "power", "voltage" or "current"
    name: str  # as shown in menus and messages: "max power"
    noun: str  # "curve" or "line"
    unit: str  # text.UNIT_WATT, UNIT_VOLT or UNIT_MILLIAMP
    field_label: str  # label of the number box in the define popup
    file_key: str  # the key of the saved files holding the limit (null if it is not defined)
    value_key: str  # the key in that object holding the value
    off_graph: OffGraphCheck

    @property
    def define_text(self) -> str:
        return text.LIMIT_DEFINE.format(name=self.name)

    @property
    def remove_text(self) -> str:
        return text.LIMIT_REMOVE.format(name=self.name)

    @property
    def show_text(self) -> str:
        return text.LIMIT_SHOW.format(name=self.name, noun=self.noun)

    @property
    def hide_text(self) -> str:
        return text.LIMIT_HIDE.format(name=self.name, noun=self.noun)

    @property
    def description(self) -> str:
        """For status messages: "Max power curve"."""
        return text.limit_description(name=self.name, noun=self.noun)

    def defined(self, doc: Document) -> DefinedLimit | None:
        return doc.limits.get(self.key)

    def value(self, doc: Document) -> float | None:
        defined = self.defined(doc)
        return None if defined is None else defined.value

    def visibility(self, doc: Document) -> Visibility:
        """How the limit is shown (SHOWN for one that is not defined)."""
        defined = self.defined(doc)
        return Visibility.SHOWN if defined is None else defined.display.visibility

    def visible(self, doc: Document) -> bool:
        """True unless the limit is hidden (also true for one that is not defined)."""
        return self.visibility(doc).element_shown()

    def define(self, doc: Document, value: float) -> None:
        """Set the value (replacing any earlier one) and show the limit. A label that was moved stays
        where it was put (relative to its new default position)."""
        defined = self.defined(doc)
        label = ElementDisplay().label if defined is None else defined.display.label
        doc.limits[self.key] = DefinedLimit(value=value, display=ElementDisplay(label=label))

    def remove(self, doc: Document) -> None:
        doc.limits.pop(self.key, None)

    def toggle_visible(self, doc: Document) -> None:
        """Hide a limit that is shown (with its label), or show one that is hidden (with its label)."""
        defined = self.defined(doc)
        if defined is None:
            return

        shown = Visibility.HIDDEN if defined.display.visibility.element_shown() else Visibility.SHOWN
        doc.limits[self.key] = replace(defined, display=replace(defined.display, visibility=shown))

    def to_dict(self, defined: DefinedLimit) -> JsonDict:
        return {self.value_key: defined.value, **defined.display.to_dict()}

    def from_dict(self, data: JsonDict) -> DefinedLimit:
        """From the saved form (the data must already have passed validate_document())."""
        return DefinedLimit(value=float(data[self.value_key]), display=ElementDisplay.from_dict(data))

    def problem(self, axes: AxisCalibration, value: float) -> str | None:
        """A warning (text) if this value would put the limit completely off the graph, else None."""
        return self.off_graph(axes, value, self.noun)


POWER = ElectricalLimit(
        key="power",
        name=text.LIMIT_POWER_NAME,
        noun=text.LIMIT_NOUN_CURVE,
        unit=text.UNIT_WATT,
        field_label=text.LIMIT_POWER_FIELD,
        file_key="max_power",
        value_key="watts",
        off_graph=_power_off_graph)
VOLTAGE = ElectricalLimit(
        key="voltage",
        name=text.LIMIT_VOLTAGE_NAME,
        noun=text.LIMIT_NOUN_LINE,
        unit=text.UNIT_VOLT,
        field_label=text.LIMIT_VOLTAGE_FIELD.format(unit=text.UNIT_VOLT),
        file_key="max_voltage",
        value_key="plate_V",
        off_graph=_outside_range(
                low=lambda a: a.data_range()[0],
                high=lambda a: a.data_range()[2],
                unit=text.UNIT_VOLT))
CURRENT = ElectricalLimit(
        key="current",
        name=text.LIMIT_CURRENT_NAME,
        noun=text.LIMIT_NOUN_LINE,
        unit=text.UNIT_MILLIAMP,
        field_label=text.LIMIT_CURRENT_FIELD.format(unit=text.UNIT_MILLIAMP),
        file_key="max_current",
        value_key="plate_mA",
        off_graph=_outside_range(
                low=lambda a: a.data_range()[1],
                high=lambda a: a.data_range()[3],
                unit=text.UNIT_MILLIAMP))

ELECTRICAL_LIMITS = (POWER, VOLTAGE, CURRENT)  # the order of the menus
