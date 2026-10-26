"""The text of the data readout (in the side panel): the values of the graph's elements that are worth showing next to
the graph. Today that is the operating point; data from other elements will be added here. No Qt."""
from __future__ import annotations

from .document import Document


def graph_data_text(doc: Document, operating_preview: float | None = None) -> str | None:
    """The lines of the readout, or None if there is nothing to show. `operating_preview` is the plate voltage where
    the operating point would go if the pointer clicked now (shown instead of the real operating point while one is
    being chosen)."""
    axes, line = doc.axes, doc.load_line
    if axes is None or line is None:
        return None

    plate_V = operating_preview if operating_preview is not None else line.operating_point_plate_V
    if plate_V is None:
        return None

    return line.readout_text(axes=axes, plate_V=plate_V)
