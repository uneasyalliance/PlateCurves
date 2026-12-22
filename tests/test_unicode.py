#
#  test_unicode.py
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

"""No unicode characters in the code: neither written as themselves nor as an escape (\\u00d7). They are named
constants (U_...) in the "Unicode characters" sections at the start of pcg/strings/general.py, domain.py and terms.py
(the amplification factor's mu), and everything else uses those names. No Qt."""
import os
import re

from helpers import Checks

check = Checks()
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pcg")
SECTION = "# ---- Unicode characters"
ESCAPE = re.compile(r"\\u[0-9a-fA-F]{4}|\\U[0-9a-fA-F]{8}|\\N\{")


####################################################################################################
##  PROJECT CONVENTIONS  >  Wording
####################################################################################################
def test_unicode_only_in_named_constants():
    sections_found = []

    for folder, folders, names in os.walk(root):
        folders[:] = [d for d in folders if d != "__pycache__"]
        for name in sorted(names):
            if not name.endswith(".py"):
                continue

            path = os.path.join(folder, name)
            lines = open(path, encoding="utf-8").read().split("\n")
            inside = False
            defined = []
            for number, line in enumerate(lines, start=1):
                if line.startswith(SECTION):
                    inside = True
                    sections_found.append(name)
                    continue

                if inside and line.startswith("# ----"):
                    inside = False
                if inside:
                    match = re.match(r"([A-Za-z_]\w*) = ", line)
                    if match:
                        defined.append(match.group(1))
                        check(match.group(1).startswith("U_"), f"{path}:{number}: a character's name starts with U_")
                        value = eval(line.split(" = ", 1)[1].split("  #")[0])
                        check(len(value) == 1 and ord(value) > 127, f"{path}:{number}: {match.group(1)} is one character")
                    continue

                check(not ESCAPE.search(line), f"{path}:{number}: a unicode escape (use the U_ name)")
                check(line.isascii(), f"{path}:{number}: a unicode character (use the U_ name)")

            # the names are not defined anywhere else
            for number, line in enumerate(lines, start=1):
                if re.match(r"U_\w* = ", line) and line.split(" ")[0] not in defined:
                    check(False, f"{path}:{number}: a U_ name outside the Unicode characters section")

    check(sorted(sections_found) == ["domain.py", "general.py", "terms.py"], f"the three sections: {sections_found}")


test_unicode_only_in_named_constants()
check.finish()
