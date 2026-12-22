#
#  test_display.py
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

"""Tests of the display data (pcg/core/display.py): the three visibility states, label adjustments and their saved form.
No Qt."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcg.core.aliases import ImageVector  # noqa: E402
from pcg.core.display import (  # noqa: E402
    Background, LabelAdjustment, LabeledElementVisibility, labeled_element_to_dict)

# the three states of an element with a label (a label can't be shown without its element)
assert [(v.element_shown(), v.label_shown()) for v in LabeledElementVisibility] == [(True, True), (True, False), (False, False)]
assert [v.value for v in LabeledElementVisibility] == ["shown", "label_hidden", "hidden"]
assert [b.value for b in Background] == ["opaque", "translucent", "transparent"]

# defaults: not moved, nothing behind the text, shown
assert LabelAdjustment() == LabelAdjustment(offset=ImageVector(0.0, 0.0), background=Background.TRANSPARENT)
assert LabelAdjustment() == LabelAdjustment()  # compared by contents

# saved forms round-trip through JSON
moved = LabelAdjustment(offset=ImageVector(12.5, -4.0), background=Background.TRANSLUCENT)
assert LabelAdjustment.from_dict(json.loads(json.dumps(moved.to_dict()))) == moved
saved = labeled_element_to_dict(visibility=LabeledElementVisibility.LABEL_HIDDEN, label_adjustment=moved)
assert saved == {"visibility": "label_hidden", "label": moved.to_dict()}
assert LabeledElementVisibility.from_dict(json.loads(json.dumps(saved))) is LabeledElementVisibility.LABEL_HIDDEN
assert LabeledElementVisibility.from_dict({}) is LabeledElementVisibility.SHOWN  # left out: shown

# the border: off by default, written only when on
assert LabelAdjustment().border is False and "border" not in LabelAdjustment().to_dict()
bordered = LabelAdjustment(offset=ImageVector(1.0, 0.0), border=True)
assert bordered.to_dict()["border"] is True
assert LabelAdjustment.from_dict(json.loads(json.dumps(bordered.to_dict()))) == bordered

# anything that is left out is the default
assert LabelAdjustment.from_dict(None) == LabelAdjustment() and LabelAdjustment.from_dict({}) == LabelAdjustment()
assert LabelAdjustment.from_dict({"dy_px": 3}) == LabelAdjustment(offset=ImageVector(0.0, 3.0))

assert "PySide6" not in sys.modules, "a logic module imported Qt"
print("ALL OK")
