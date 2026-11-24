"""A label the user entered on the graph, not attached to anything. No Qt.

It has its text (several lines allowed), the place of its top-left corner on the image (image pixels), and the usual
`Placement` (the offset it has been dragged by, and its background). Being on the image and not on the axes, it stays
where it was put."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .aliases import JsonDict
from .display import Background, Placement


@dataclass(frozen=True)
class FreeLabel:
    text: str
    x_px: float
    y_px: float
    placement: Placement = Placement()

    def with_text(self, text: str) -> FreeLabel:
        return replace(self, text=text)

    def with_background(self, background: Background) -> FreeLabel:
        return replace(self, placement=self.placement.with_background(background))

    def to_dict(self) -> JsonDict:
        return {"text": self.text,
                "x_px": self.x_px,
                "y_px": self.y_px,
                **self.placement.to_dict()}

    @classmethod
    def from_dict(cls, data: JsonDict) -> FreeLabel:
        """From the saved form (the data must already have passed validate_document())."""
        return cls(
                text=data["text"],
                x_px=float(data["x_px"]),
                y_px=float(data["y_px"]),
                placement=Placement.from_dict(data))
