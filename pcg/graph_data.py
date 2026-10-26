"""The text of the data readout (in the side panel): the values of the graph's elements, in groups in the order a user
defines them (or the program derives them): the limits that are defined, the load line, and the operating point. A
group that has nothing to show is left out. No Qt."""
from __future__ import annotations

from . import STR
from .document import Document
from .electrical_limits import ELECTRICAL_LIMITS


def _limit_lines(doc: Document) -> list[str]:
    lines = []
    for limit in ELECTRICAL_LIMITS:
        value = limit.value(doc)
        if value is not None:  # (defined, whether or not it is shown on the graph)
            lines.append(STR.READOUT_LIMIT.format(name=limit.name.capitalize(), value=STR.quantity(value, limit.unit)))
    return lines


def _load_line_lines(doc: Document) -> list[str]:
    line = doc.load_line
    if line is None:
        return []

    if line.is_constant_current():
        return [STR.READOUT_CONSTANT_CURRENT.format(current=STR.milliamps(line.current_ma))]

    return [STR.READOUT_RESISTOR_RA.format(ra=STR.kilohms(line.ra_kohm)),
            STR.READOUT_RESISTOR_B_PLUS.format(b_plus=STR.volts(line.b_plus_v))]


def _operating_lines(doc: Document, operating_preview: float | None) -> list[str]:
    axes, line = doc.axes, doc.load_line
    if axes is None or line is None:
        return []

    plate_V = operating_preview if operating_preview is not None else line.operating_point_plate_V
    if plate_V is None:
        return []

    return [line.readout_text(axes=axes, plate_V=plate_V)]


def graph_data_text(doc: Document, operating_preview: float | None = None) -> str | None:
    """The lines of the readout (groups are separated by an empty line), or None if there is nothing to show.
    `operating_preview` is the plate voltage where the operating point would go if the pointer clicked now (shown
    instead of the real operating point while one is being chosen)."""
    groups = [
            _limit_lines(doc),
            _load_line_lines(doc),
            _operating_lines(doc, operating_preview)]
    return "\n\n".join("\n".join(group) for group in groups if group) or None
