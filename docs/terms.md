# Terms (`pcg/strings/terms.py`)

People write the same things differently: **plate** or **anode**, and the symbols Eb / Ep / Ea / Vp / Va, rp / ra / Ri,
and so on. The program does not tie them to a language or a region: each one is a **role** with a list of choices, and
the user picks each independently in a settings file. The wording does not write them as they are: it has tokens, and
each text is resolved once, when `pcg/strings/domain.py` is loaded (`resolve_module(globals())` at its end).
`STR.NAME` is ready-made text, so no code that uses it changes, and a `.format(...)` field in the same text is not touched.

| Role (key of the settings file) | Choices (the first is the default) | Token | Used for |
|---|---|---|---|
| `word` | plate, anode | `{plate}`, `{Plate}` (capital), `{a_plate}` (with its article: a plate, an anode) | the electrode in a sentence or label |
| `plate_V` | Eb, Ep, Ea, Vp, Va | `{sym_plate_V}` | the voltage at the plate |
| `plate_I` | Ib, Ip, Ia | `{sym_plate_I}` | the current at the plate |
| `internal_R` | rp, ra, Ri | `{sym_internal_R}` | the resistance of the tube itself |
| `external_R` | Ra, Rp | `{sym_external_R}` | the resistor in the plate circuit (the load line's) |
| `external_ac_R` | Rac, Ra(ac), Rp(ac) | `{sym_external_ac_R}` | what the signal sees: that resistor in parallel with the load RL |
| `supply_V` | B+, Ebb, HT | `{sym_supply_V}` | the supply voltage |
| `grid_V` | Ec, Eg, Vg | `{sym_grid_V}` | the voltage at the grid |
| `gm` | gm, Gm, S | `{sym_gm}` | the transconductance |
| `mu` | the Greek letter mu, mu | `{sym_mu}` | the amplification factor |

## The settings file

`data/terms.json` in the folder that holds `plate_curve_grapher.py` (the environment variable PCG_TERMS_FILE names
another file; empty means none). A JSON object with a role as the key and one of its choices as the value; a role that is
left out keeps its default. For the UK style, for instance:

```json
{
  "word": "anode",
  "plate_V": "Va",
  "plate_I": "Ia",
  "internal_R": "ra",
  "supply_V": "HT"
}
```

- A key that is not a role, a value that is not one of the role's choices, or a file that can't be read is reported on
  stderr when the program starts and the default is used for it. The program starts anyway.
- A change takes effect when the program is started again. (There is no dialog for it yet.)
- A symbol is a choice of one role only, so two roles can never be written the same, and no choice is a symbol the
  wording writes itself (RL, Rk, Zout, A, R, I, t: `RESERVED` in `tests/test_terms.py`, which also checks that each is
  still used in some text). Differences of case only (ra / Ra, rp / Rp) are allowed.

## In the code

- In an f-string the braces are doubled (`{{sym_internal_R}}`), like any field left for `.format()`.
- To add a choice: add it to the role's tuple in `CHOICES` (it must not be a choice of another role). To add a role: a
  field in `Term`, a choice list in `CHOICES`, and the token in the texts. `{A_plate}` for a sentence that starts with
  the article: add it to `resolve` when a text needs it.
- The product and file kind names (Plate Curve Grapher, Plate Curve Graph, Plate Graph Template) keep their words.
  Identifiers (`plate_V`), comments, docstrings and `docs/` keep "plate" (they are not shown to the user).
- **Saved files** hold no term: their keys are the code names (`plate_V`, `grid_V`, `rk_kohm`...) and the
  `format` and `graph_type` values are fixed identifiers, so a file opens the same with any terms.
- Not covered: RL (the load after the coupling capacitor), Rk, Zout, and the spelling of other words (tube / valve,
  bypass / decouple).
- `tests/test_terms.py` sets every role to a marker nothing like a default and fails on a left-over `plate`, `Plate` or
  default symbol in any text of the wording modules (the product names excepted), checks that every role is used,
  that no token is left in the texts shown, and the reading of the settings file. The tests run with PCG_TERMS_FILE=""
  (`tests/helpers.py`, `tests/run_all.py`).
