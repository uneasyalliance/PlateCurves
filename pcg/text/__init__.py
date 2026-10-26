"""All user-facing wording, behind one name: `from pcg import text`, then `text.NAME` or `text.function(...)`.

The wording is split by who could reuse it (see each module's docstring): `general` (nothing about the
application's subject), `domain` (anything specific to it), `help` (the Help tables). Names are unique across the
modules (`tests/test_strings.py` checks it), so they are prefixed by group. This package imports no Qt."""

from pcg.text.general import *  # noqa: F401,F403
from pcg.text.domain import *  # noqa: F401,F403
from pcg.text.help import *  # noqa: F401,F403
