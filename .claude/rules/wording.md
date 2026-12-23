---
paths:
  - "pcg/**/*.py"
  - "help/using.md"
  - "config/terms.conf"
---
# Wording rules

- **No unicode characters in `pcg/`**, written as themselves or as an escape (`\u00d7`): each is a named constant `U_...`
  (`U_TIMES`, `U_MU`, `U_ARROW_LEFT`, ...) in the "Unicode characters" section at the start of `pcg/strings/general.py` (any
  character) or `pcg/strings/domain.py` (the electronics ones), used from `STR` like any wording (`tests/test_unicode.py`
  checks this).
- **Terms** (`.claude/docs/terms.md`): in `pcg/strings/domain.py` never write "plate", "tube" or a symbol such as Eb or
  rp as it is; use the tokens (`{anode}`, `{sym_anode_V}`, ...). Identifiers, comments and docstrings keep "plate".
- **No hard-coded user-facing text in `pcg/`**: it lives in `pcg/strings/` and is used as `STR.NAME`
  (rules for the modules and names below).
- Units are V and mA. Unit symbols (`UNIT_VOLT`, `UNIT_MILLIAMP`, `UNIT_WATT`, `UNIT_OHM`, `UNIT_KILOHM`) and the
  helpers that write a number with its unit (`STR.volts(200)`, `milliamps`, `watts`, `kilohms`) are in
  `pcg/strings/domain.py`; no other text or code writes a unit (`tests/test_strings.py` and the scan test check this).
- User-facing wording is "grid voltage tangent(s)"; code, file keys and `STR.GRID_*` names keep "grid tangent".
- Things are "removed", never "deleted", in the user's wording.
- In an f-string a token's braces are doubled (`{{sym_internal_R}}`), like any field left for `.format()`.

## Modules and names (`pcg/strings/`)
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
used). No alias constants for wording (use `STR.NAME` directly, in the code and in tests).
`tests/test_no_literal_text.py` finds wording left in the code (a literal passed straight to a message box, menu, label,
status line or popup); it also lists every other literal, so a new one fails unless it is added on purpose to its list
of exceptions (the file's own keys, shortcuts, file formats, style sheets, settings names; Enum member values are
skipped).

## Quantities
Units (`STR.scaled` and the unit helpers, `_LADDERS` in `strings/domain.py`): ONE rule for every electrical quantity shown
anywhere (readout, graph tags, status messages, tooltips, pointer readout, popup hints and warnings): 3 significant
figures, in the unit (with metric prefix) where the number is from 1 to 1000; a number that rounds to 1000 is 1 of the
next unit up; zero and gains stay as they are. No exceptions (entered values too; stored values stay exact, only the text
rounds). The unit "A" is allowed in the strings although it is also the gain's symbol (`AMBIGUOUS_UNITS` in
`tests/test_strings.py`). In the info texts a formula's operands stay in the units they are calculated in (`STR.given`),
and the result also names the better unit: "Rk = -(-3) / 8 = 0.375 kΩ (375 Ω)" (`STR.both_units`).
