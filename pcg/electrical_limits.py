"""The electrical limits that can be marked on the graph: max power (a curve), max voltage and max
current (lines). One table describes them all, so the commands, menus, files and drawing treat them
alike. No Qt in here."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .axis_calibration import AxisCalibration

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

        return f"That {noun} would be completely off the graph (which covers {lo:g} to {hi:g} {unit})."
    return check


def _power_off_graph(axes: AxisCalibration, watts: float, noun: str) -> str | None:
    """The curve I(mA) = 1000 * P / V falls as V rises, so it is on the graph exactly when its value at
    the right edge is not above the top and its value at the left edge (infinite at 0 V) is not below
    the bottom."""
    x_lo, y_lo, x_hi, y_hi = axes.data_range()
    message = f"That power {noun} would be completely off the graph."
    if x_hi <= 0:
        return message

    if 1000.0 * watts / x_hi > y_hi:
        return message

    if x_lo > 0 and 1000.0 * watts / x_lo < y_lo:
        return message

    return None


@dataclass(frozen=True)
class ElectricalLimit:
    key: str  # "power", "voltage" or "current"
    name: str  # as shown in menus and messages: "max power"
    noun: str  # "curve" or "line"
    unit: str  # "W", "V" or "mA"
    field_label: str  # label of the number box in the define popup
    value_attr: str  # the Document attribute holding the value (None = not set)
    visible_attr: str  # the Document attribute that is False when the limit is hidden
    file_value_key: str  # the keys of the saved files
    file_visible_key: str
    off_graph: OffGraphCheck

    @property
    def define_text(self) -> str:
        return f"Define {self.name}"

    @property
    def remove_text(self) -> str:
        return f"Remove {self.name}"

    @property
    def show_text(self) -> str:
        return f"Show {self.name} {self.noun}"

    @property
    def hide_text(self) -> str:
        return f"Hide {self.name} {self.noun}"

    @property
    def description(self) -> str:
        """For status messages: "Max power curve"."""
        return f"{self.name} {self.noun}".capitalize()

    def value(self, doc: Document) -> float | None:
        return getattr(doc, self.value_attr)

    def visible(self, doc: Document) -> bool:
        return getattr(doc, self.visible_attr)

    def define(self, doc: Document, value: float) -> None:
        """Set the value (replacing any earlier one) and show the limit."""
        setattr(doc, self.value_attr, value)
        setattr(doc, self.visible_attr, True)

    def remove(self, doc: Document) -> None:
        setattr(doc, self.value_attr, None)
        setattr(doc, self.visible_attr, True)

    def toggle_visible(self, doc: Document) -> None:
        setattr(doc, self.visible_attr, not self.visible(doc))

    def problem(self, axes: AxisCalibration, value: float) -> str | None:
        """A warning (text) if this value would put the limit completely off the graph, else None."""
        return self.off_graph(axes, value, self.noun)


POWER = ElectricalLimit(
        key="power",
        name="max power",
        noun="curve",
        unit="W",
        field_label="Max plate dissipation (watts):",
        value_attr="power_watts",
        visible_attr="power_visible",
        file_value_key="max_power_watts",
        file_visible_key="power_visible",
        off_graph=_power_off_graph)
VOLTAGE = ElectricalLimit(
        key="voltage",
        name="max voltage",
        noun="line",
        unit="V",
        field_label="Max plate voltage (V):",
        value_attr="max_voltage",
        visible_attr="voltage_visible",
        file_value_key="max_voltage_v",
        file_visible_key="voltage_visible",
        off_graph=_outside_range(low=lambda a: a.data_range()[0], high=lambda a: a.data_range()[2], unit="V"))
CURRENT = ElectricalLimit(
        key="current",
        name="max current",
        noun="line",
        unit="mA",
        field_label="Max plate current (mA):",
        value_attr="max_current",
        visible_attr="current_visible",
        file_value_key="max_current_ma",
        file_visible_key="current_visible",
        off_graph=_outside_range(low=lambda a: a.data_range()[1], high=lambda a: a.data_range()[3], unit="mA"))

ELECTRICAL_LIMITS = (POWER, VOLTAGE, CURRENT)  # the order of the menus
