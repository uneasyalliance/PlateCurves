#
#  __init__.py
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

"""All user-facing wording, behind one name: `from pcg import strings as STR`, then `STR.NAME` or `STR.function(...)`.

The wording is split by who could reuse it (see each module's docstring): `general` (nothing about the
application's subject), `domain` (anything specific to it), `help` (the Help tables). Names are unique across the
modules (`tests/test_strings.py` checks it), so they are prefixed by group. This package imports no Qt."""

from pcg.strings.general import *  # noqa: F401,F403
from pcg.strings.domain import *  # noqa: F401,F403
from pcg.strings.help import *  # noqa: F401,F403
