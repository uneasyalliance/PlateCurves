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
