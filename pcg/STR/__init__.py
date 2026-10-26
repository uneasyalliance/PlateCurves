"""All user-facing wording, behind one name: `from pcg import STR`, then `STR.NAME` or `STR.function(...)`.

The wording is split by who could reuse it (see each module's docstring): `general` (nothing about the
application's subject), `domain` (anything specific to it), `help` (the Help tables). Names are unique across the
modules (`tests/test_strings.py` checks it), so they are prefixed by group. This package imports no Qt."""

from pcg.STR.general import *  # noqa: F401,F403
from pcg.STR.domain import *  # noqa: F401,F403
from pcg.STR.help import *  # noqa: F401,F403
