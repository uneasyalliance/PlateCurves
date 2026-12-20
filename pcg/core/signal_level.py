#
#  signal_level.py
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

"""The level of the test signal the distortion estimate is made for: a sine wave at the input or the output of the
stage, given as its peak or its RMS value. No Qt."""
from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from .aliases import JsonDict
from .constants import SINE_PEAK_TO_RMS


class LevelSide(Enum):
    """Where the level is given."""
    INPUT = "input"
    OUTPUT = "output"


class LevelKind(Enum):
    """What the number is."""
    PEAK = "peak"
    RMS = "rms"


@dataclass(frozen=True)
class SignalLevel:
    """A sine wave's level: `value` volts, peak or RMS, at the input or the output."""

    side: LevelSide
    kind: LevelKind
    value: float  # above zero

    def peak_V(self) -> float:
        return self.value if self.kind is LevelKind.PEAK else self.value * SINE_PEAK_TO_RMS

    def to_dict(self) -> JsonDict:
        return {"side": self.side.value,
                "kind": self.kind.value,
                "value": self.value}

    @classmethod
    def from_dict(cls, data: JsonDict) -> SignalLevel:
        """Raises ValueError if the data is not a level (a file that passed validation always is)."""
        value = data["value"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError(value)

        return cls(side=LevelSide(data["side"]), kind=LevelKind(data["kind"]), value=float(value))


def level_problem(data: object) -> bool:
    """True if `data` (from a file) is not a usable level."""
    if not isinstance(data, dict):
        return True

    try:
        SignalLevel.from_dict(data)
    except (KeyError, ValueError, TypeError):
        return True

    return False
