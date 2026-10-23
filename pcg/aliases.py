"""Type aliases shared by the modules."""
from typing import Any, Literal

Point = tuple[float, float]  # (x, y)
Rect = tuple[float, float, float, float]  # (left, top, right, bottom)
JsonDict = dict[str, Any]  # the contents of a JSON file
Anchor = float | Literal["low", "high"]  # a scene coordinate, or the low / high end of the range
