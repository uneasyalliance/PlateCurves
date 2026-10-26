"""The data of the readout (in the side panel): the values of the graph's elements, in groups in the order a user
defines them (or the program derives them): the limits that are defined, the load line, the operating point, and the
small-signal values at the operating point (when it is between two grid voltage tangents). Each group has a heading
and rows of (name, value). A group that has nothing to show is left out. No Qt."""
from __future__ import annotations

from collections.abc import Callable

from . import STR
from .document import Document
from .electrical_limits import ELECTRICAL_LIMITS
from .tube_calc import SmallSignal, small_signal

Rows = list[tuple[str, str]]
Groups = list[tuple[str, Rows]]


def _limit_rows(doc: Document) -> Rows:
    rows = []
    for limit in ELECTRICAL_LIMITS:
        value = limit.value(doc)
        if value is not None:  # (defined, whether or not it is shown on the graph)
            rows.append((limit.name.capitalize(), STR.quantity(value, limit.unit)))
    return rows


def _load_line_rows(doc: Document) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    if line.is_constant_current():
        return [(STR.READOUT_CONSTANT_CURRENT, STR.milliamps(line.current_ma))]

    return [(STR.READOUT_RA, STR.kilohms(line.ra_kohm)),
            (STR.READOUT_B_PLUS, STR.volts(line.b_plus_v))]


def _operating_rows(doc: Document, operating_preview: float | None) -> Rows:
    axes, line = doc.axes, doc.load_line
    if axes is None or line is None:
        return []

    plate_V = operating_preview if operating_preview is not None else line.operating_point_plate_V
    if plate_V is None:
        return []

    return line.readout_rows(axes=axes, plate_V=plate_V)


def _optional(value: float | None, text: Callable[[float], str]) -> str:
    return STR.READOUT_UNAVAILABLE if value is None else text(value)


def small_signal_rows(values: SmallSignal) -> Rows:
    """The rows of the small-signal values (the gains as the factor and in decibels on one line)."""
    return [
            (STR.READOUT_CURVES, STR.curves_between(values.grid_V_first, values.grid_V_second)),
            (STR.READOUT_EC, STR.volts(STR.significant(values.grid_bias_V))),
            (STR.READOUT_RP, _optional(values.plate_resistance_kohm, lambda v: STR.kilohms(STR.significant(v)))),
            (STR.READOUT_GM, _optional(
                    values.transconductance_mA_per_V,
                    lambda v: STR.quantity(STR.significant(v), STR.UNIT_MA_PER_V))),
            (STR.READOUT_MU, _optional(values.amplification_factor, STR.significant)),
            (STR.READOUT_ZOUT, _optional(values.output_impedance_kohm, lambda v: STR.kilohms(STR.significant(v)))),
            (STR.READOUT_UNLOADED_GAIN, _optional(values.unloaded_gain, STR.gain)),
            (STR.READOUT_CURVE_GAIN, _optional(values.gain_from_curves, STR.gain))]


def _small_signal_rows(doc: Document, operating_preview: float | None) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    plate_V = operating_preview if operating_preview is not None else line.operating_point_plate_V
    values = None if plate_V is None else small_signal(line=line, plate_V=plate_V)
    return [] if values is None else small_signal_rows(values)


def graph_data_groups(doc: Document, operating_preview: float | None = None) -> Groups:
    """The groups of the readout as (heading, rows), in display order; empty if there is nothing to show.
    `operating_preview` is the plate voltage where the operating point would go if the pointer clicked now (shown
    instead of the real operating point while one is being chosen)."""
    groups = [
            (STR.READOUT_HEADING_LIMITS, _limit_rows(doc)),
            (STR.READOUT_HEADING_LOAD_LINE, _load_line_rows(doc)),
            (STR.READOUT_HEADING_OPERATING, _operating_rows(doc, operating_preview)),
            (STR.READOUT_HEADING_SMALL_SIGNAL, _small_signal_rows(doc, operating_preview))]
    return [(heading, rows) for heading, rows in groups if rows]
