"""The kind of graph an imported image shows. Chosen when the image is imported; saved in the files. No Qt."""
from enum import Enum

from . import STR


class GraphType(Enum):
    TRIODE = "triode_plate_curves"
    PENTODE = "pentode_plate_curves"

    @property
    def title(self) -> str:
        """The name shown to the user."""
        return STR.GRAPH_TYPE_TITLES[self.value]
