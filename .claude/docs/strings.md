# Wording (`pcg/strings/`)

User-facing text lives in `pcg/strings/` and is used as `from pcg import strings as STR`, then `STR.NAME` (or
`STR.function(...)`). `STR` is the one capitalized module name, on purpose: it can't be shadowed by a local or parameter
called `text`, and it stands out as the lookup of constants. `general.py` = wording with no term of the application's
subject ("template" and "graph" count as general: they mean the kind of document); `domain.py` = any phrase with a
domain term in it; `help.py` = the Help tables. Groups inside a module are labeled with comments (a topic of its own
gets its own group: the AC load line, the visibility popup, the data readout, ...). The generic nouns and dialog titles
of the file types are `NOUN_` / `DIALOG_` / `FILTER_` names in `general.py`; `KIND_` names (the application's file
types, with their extensions) are in `domain.py`. Phrases are whole strings with {named} fields filled by
`.format(name=...)`, never glued fragments; functions that build wording (plurals, the limit commands) live in the same
module as their strings. A name is unique across the modules, so it carries a group prefix in capitals, and an
abbreviation or unit symbol in a name keeps the capitalization it is written with (`READOUT_rp`, `READOUT_Ec`,
`UNIT_mA_PER_V`); the same text is never defined twice (`tests/test_strings.py` checks both, and that every name is
used). No alias constants for wording (use `STR.NAME` directly, in the code and in tests). Tests compare against
`STR.NAME` for a plain message and `STR.TEMPLATE.format(...)` with the expected values for a template; a literal string
stays only where the assembly logic itself is tested (plurals, capitals, `background_name`).
`tests/test_no_literal_text.py` finds wording left in the code (a literal passed straight to a message box, menu, label,
status line or popup); it also lists every other literal, so a new one fails unless it is added on purpose to its list
of exceptions (the file's own keys, shortcuts, file formats, style sheets, settings names; Enum member values are
skipped).
