#
#  test_using_guide.py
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

"""The user guide (help/using.md): it is read and its tokens are replaced by the user's wording, it uses a token wherever
a word or symbol the user can choose would otherwise be written as it is, and no token is left unreplaced. No Qt."""
import os
import re
import tempfile

from helpers import Checks
from pcg.core import data_paths
from pcg.presentation.help_text import heading_slug, using_guide
from pcg.strings import terms

check = Checks()
TOKEN = re.compile(r"\{\w+\}")
PRODUCT_NAMES = ("Plate Curve Grapher", "Plate Curve Graph", "Plate Graph Template")  # (they keep their words)


####################################################################################################
##  PROJECT CONVENTIONS  >  Terms and user guide
####################################################################################################
def test_guide_is_read():
    guide_path = data_paths.HELP_PATH
    check(os.path.isfile(guide_path), f"the guide exists: {guide_path}")
    source = open(guide_path, encoding="utf-8").read()

    # ---- it is read, and the tokens are replaced by what the program is set to
    shown = using_guide(guide_path)
    check(shown == terms.resolve(source), "the guide is the file with its tokens replaced")
    check(not TOKEN.findall(shown), f"a token is left in the text, or one is misspelled: {TOKEN.findall(shown)}")

    # ---- every link to a heading of the guide (`#name`) finds one
    slugs = {heading_slug(match.group(1)) for match in re.finditer(r"^#+ +(.+)$", shown, re.MULTILINE)}
    links = re.findall(r"\]\(#([^)]*)\)", shown)
    check(bool(links), "the guide has a link to one of its headings")
    for link in links:
        check(link in slugs, f"the link #{link} has no heading")
    check(heading_slug("Grid Tangents") == "grid-tangents" and heading_slug("AC Load Line (and more!)") == "ac-load-line-and-more",
          "heading_slug: GitHub's way")

    # ---- with every choice set to a marker, none of the default wording is left
    marker = terms.Term(**{role: f"<{role}>" for role in terms.Term._fields})
    marked = terms.resolve(source, marker)
    check(not TOKEN.findall(marked), "no token is left with every role replaced")
    unmarked = TOKEN.sub("", source)
    for name in PRODUCT_NAMES:
        unmarked = unmarked.replace(name, "")
    words = [r"plates?", r"anodes?", r"tubes?", r"valves?"]
    symbols = sorted({symbol for role, choices in terms.CHOICES.items() if role not in terms.WORD_ROLES for symbol in choices})
    for word in words:
        check(not re.search(rf"\b{word}\b", unmarked, re.IGNORECASE), f"the word '{word}' is written as it is, not as a token")
    for symbol in symbols:
        check(not re.search(rf"(?<![\w]){re.escape(symbol)}(?![\w])", unmarked), f"the symbol {symbol!r} is written as it is")


def test_unreadable_guide_raises():
    # ---- a file that cannot be read raises OSError (the window shows a notice)
    missing = os.path.join(tempfile.mkdtemp(), "none.md")
    try:
        using_guide(missing)
        check(False, "a missing file raises OSError")
    except OSError:
        check(True, "a missing file raises OSError")


test_guide_is_read()
test_unreadable_guide_raises()
check.finish()
