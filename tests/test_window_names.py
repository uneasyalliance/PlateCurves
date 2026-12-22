#
#  test_window_names.py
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

"""The texts of the Window menu's items (pcg/presentation/window_names.py)."""
import helpers  # noqa: F401  (the path)
from pcg.presentation.window_names import window_item_texts


####################################################################################################
##  APPLICATION SHELL  >  Windows and start-up
####################################################################################################
def test_window_menu_names():
    assert window_item_texts([]) == []
    assert window_item_texts(["a", "b"]) == ["a", "b"]
    assert window_item_texts(["a", "a", "b", "a"]) == ["a", "a (2)", "b", "a (3)"]
    # RI#34: a window really called "a (2)" keeps its name, and the second "a" takes the next free number
    assert window_item_texts(["a (2)", "a", "a", "a"]) == ["a (2)", "a", "a (3)", "a (4)"]
    assert window_item_texts(["a", "a", "a (2)"]) == ["a", "a (3)", "a (2)"]
    print("window names: ok")


test_window_menu_names()
print("ALL OK")
