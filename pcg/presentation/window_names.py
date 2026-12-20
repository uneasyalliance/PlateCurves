#
#  window_names.py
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

"""The texts of the Window menu's items (Qt-free)."""
from .. import strings as STR


def window_item_texts(names: list[str]) -> list[str]:
    """One text per window: its name, and when several windows have the same name a number after the second and
    later ones, so that they can be told apart. RI#34: a numbered text is never one already used, by a window's own
    name (a file really called "a (2)") or by an earlier numbered one: the number goes up until it is free."""
    taken = set(names)
    seen: dict[str, int] = {}
    texts = []
    for name in names:
        seen[name] = seen.get(name, 0) + 1
        if seen[name] == 1:
            texts.append(name)
            continue

        number = seen[name]
        text = STR.WINDOW_DUPLICATE.format(name=name, number=number)
        while text in taken:
            number += 1
            text = STR.WINDOW_DUPLICATE.format(name=name, number=number)
        seen[name] = number
        taken.add(text)
        texts.append(text)
    return texts
