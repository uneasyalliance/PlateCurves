"""The grid voltage tangent: one place on a load line (DC or AC) where a grid voltage curve was fitted. No Qt."""
from __future__ import annotations

from dataclasses import dataclass

from .aliases import JsonDict


@dataclass(frozen=True)
class GridTangent:
    """Where a load line (the DC or the AC one) crosses the plate curve of one grid voltage, and the curve's tangent
    there: the grid voltage `grid_V`, the plate voltage `plate_V` of the crossing (its place on the load
    line; the current follows from the line), and the tangent's slope `slope_mA_per_V` in data units (milliamps per
    volt)."""

    grid_V: float
    plate_V: float
    slope_mA_per_V: float

    def to_dict(self) -> JsonDict:
        return {"grid_V": self.grid_V,
                "plate_V": self.plate_V,
                "slope_mA_per_V": self.slope_mA_per_V}

    @classmethod
    def from_dict(cls, data: JsonDict) -> GridTangent:
        return cls(
                grid_V=float(data["grid_V"]),
                plate_V=float(data["plate_V"]),
                slope_mA_per_V=float(data["slope_mA_per_V"]))
