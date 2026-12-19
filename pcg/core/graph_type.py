#
#  graph_type.py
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

"""The kind of graph an imported image shows. Chosen when the image is imported; saved in the files. No Qt."""
from enum import Enum

from .. import strings as STR


class GraphType(Enum):
    TRIODE = "triode_plate_curves"
    PENTODE = "pentode_plate_curves"

    @property
    def has_screen_grid(self) -> bool:
        """Whether the tube has a screen grid whose voltage is entered with the graph."""
        return self is GraphType.PENTODE

    @property
    def title(self) -> str:
        """The name shown to the user."""
        return STR.GRAPH_TYPE_TITLES[self.value]
