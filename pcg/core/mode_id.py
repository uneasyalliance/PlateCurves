"""The names of the two modes of the application (see modes.py)."""
from enum import Enum


class ModeId(Enum):
    """Which mode the application is in.

    EMPTY   No file loaded or displayed. An image, a template or a graph file may be opened.
    GRAPH   A graph is open (from an image, a template or a .pcg file). Whatever it holds (axes, limits, a load line,
            grid tangents, an operating point) is edited with the same commands; what is allowed follows from what the
            document has (see `GraphMode`).
    """

    EMPTY = "Empty"
    GRAPH = "Graph"
