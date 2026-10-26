"""The data of the readout (in the side panel): the values of the graph's elements, in groups in the order a user
defines them (or the program derives them): the limits that are defined, the load line, and the operating point. Each
group has a heading and rows of (name, value). A group that has nothing to show is left out. No Qt."""
from __future__ import annotations

from . import STR
from .document import Document
from .electrical_limits import ELECTRICAL_LIMITS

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


def graph_data_groups(doc: Document, operating_preview: float | None = None) -> Groups:
    """The groups of the readout as (heading, rows), in display order; empty if there is nothing to show.
    `operating_preview` is the plate voltage where the operating point would go if the pointer clicked now (shown
    instead of the real operating point while one is being chosen)."""
    groups = [
            (STR.READOUT_HEADING_LIMITS, _limit_rows(doc)),
            (STR.READOUT_HEADING_LOAD_LINE, _load_line_rows(doc)),
            (STR.READOUT_HEADING_OPERATING, _operating_rows(doc, operating_preview))]
    return [(heading, rows) for heading, rows in groups if rows]
