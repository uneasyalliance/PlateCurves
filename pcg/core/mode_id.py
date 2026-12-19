#
#  mode_id.py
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
