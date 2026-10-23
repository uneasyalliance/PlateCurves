"""The text of the graph data label: the values of the graph's elements that are worth showing next to the
graph. Today that is the bias point; data from other elements will be added here. No Qt."""
from __future__ import annotations

from .document import Document
from .load_line_model import BiasPoint


def graph_data_text(doc: Document, bias_preview: BiasPoint | None = None) -> str | None:
    """The lines of the label, or None if there is nothing to show. `bias_preview` is where the bias point
    would go if the pointer clicked now (shown instead of the real bias point while one is being chosen)."""
    axes = doc.axes
    if axes is None:
        return None

    lines = []
    point = bias_preview or (doc.load_line.bias_point if doc.load_line is not None else None)
    if point is not None:
        lines.append(point.corner_text(axes))
    return "\n".join(lines) if lines else None
