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
  (`.claude/docs/strings.md` has the rules for the modules and names, and for tests of wording).
- Units are V and mA. Unit symbols (`UNIT_VOLT`, `UNIT_MILLIAMP`, `UNIT_WATT`, `UNIT_OHM`, `UNIT_KILOHM`) and the
  helpers that write a number with its unit (`STR.volts(200)`, `milliamps`, `watts`, `kilohms`) are in
  `pcg/strings/domain.py`; no other text or code writes a unit (`tests/test_strings.py` and the scan test check this).
- User-facing wording is "grid voltage tangent(s)"; code, file keys and `STR.GRID_*` names keep "grid tangent".
