"""All user-facing wording, behind one name: `from pcg import strings as STR`, then `STR.NAME` or `STR.function(...)`.

The wording is split by who could reuse it (see each module's docstring): `general` (nothing about the
application's subject), `domain` (anything specific to it), `help` (the Help tables). Names are unique across the
modules (`tests/test_strings.py` checks it), so they are prefixed by group. This package imports no Qt."""

from pcg.strings.general import *  # noqa: F401,F403
from pcg.strings.domain import *  # noqa: F401,F403
from pcg.strings.help import *  # noqa: F401,F403
