# Terms (`pcg/strings/terms.py`)

People write the same things differently: **plate** or **anode**, **tube** or **valve**, and the symbols Eb / Ep / Ea /
Vp / Va, rp / ra / Ri, and so on. The program does not tie them to a language or a region: each one is a **role** with a
list of choices, and the user picks each independently in a settings file. The wording does not write them as they are:
it has tokens, and each text is resolved once, when `pcg/strings/domain.py` is loaded (`resolve_module(globals())` at its
end). `STR.NAME` is ready-made text, so no code that uses it changes, and a `.format(...)` field in the same text is not
touched.

The roles are named for the second of their choices where one is a word ("anode", not "plate"): the keys and tokens say
anode, the default word is plate.

## The roles the user can set

| Role (key of the settings file) | Choices (the first is the default) | Token | Used for |
|---|---|---|---|
| `anode` | plate, anode | `{anode}`, `{Anode}` (capital), `{a_anode}` (with its article: a plate, an anode) | the electrode in a sentence or label |
| `device_name` | tube, valve | `{device_name}`, `{Device_name}`, `{a_device_name}` | the device itself (the About text, the explanation of mu) |
| `anode_V` | Eb, Ep, Ea, Vp, Va | `{sym_anode_V}` | the voltage at the anode |
| `anode_I` | Ib, Ip, Ia | `{sym_anode_I}` | the current at the anode |
| `internal_R` | rp, ra, Ri | `{sym_internal_R}` | the resistance of the device itself |
| `external_R` | Ra, Rp | `{sym_external_R}` | the resistor in the anode circuit (the load line's) |
| `external_ac_R` | Rac, Ra(ac), Rp(ac) | `{sym_external_ac_R}` | what the signal sees: that resistor in parallel with the load RL |
| `supply_V` | B+, Ebb, HT | `{sym_supply_V}` | the supply voltage |
| `grid_V` | Ec, Eg, Vg | `{sym_grid_V}` | the voltage at the grid |
| `gm` | gm, Gm, S | `{sym_gm}` | the transconductance |
| `mu` | the Greek letter mu, mu | `{sym_mu}` | the amplification factor |

## The fixed symbols

Symbols nobody chooses are defined in the same module (`FIXED`) and used through tokens as well, so that every symbol the
wording shows is in one place; the settings file can't change them.

| Role | Symbol | Token | Used for |
|---|---|---|---|
| `cathode_R` | Rk | `{sym_cathode_R}` | the cathode resistor |
| `load_R` | RL | `{sym_load_R}` | the load after the coupling capacitor |
| `output_Z` | Zout | `{sym_output_Z}` | the output impedance |

A line of the settings file that names one of them is reported as "is not a setting" and ignored. The letters the formulas
use for their own quantities (A, R, I, t, H2, THD) are plain text.

## The settings file

`config/terms.conf` in the folder that holds `plate_curve_grapher.py` (the environment variable PCG_TERMS_FILE names
another file; empty means none). One line for each role, `name = choice  # comment`: a choice is written exactly as it is
shown (the mu default is the Greek letter itself; the comment of its line shows it, so that a user who changed it can copy
it back). Blank lines and lines of comment are allowed, the file is UTF-8. A role that is left out keeps its default. The
file that comes with the program holds every default with a comment that says what the role is and lists the choices, so
it changes nothing (`tests/test_terms.py` checks that it does). For the UK style, for instance:

```
anode = anode
device_name = valve
anode_V = Va
anode_I = Ia
internal_R = ra
supply_V = HT
```

- A name that is not a role, a fixed symbol, a value that is not one of the role's choices, a line that is not of the form
  `name = value`, a role given twice (the first is used) or a file that can't be read is reported on stderr when the
  program starts, with the file name and the line number, and the default is used for it. The program starts anyway.
  `_parse_settings` reads the lines and `_load_term` checks them.
- A change takes effect when the program is started again. (There is no dialog for it yet.)
- A symbol is a choice of one role only, and is not a fixed symbol, so two roles can never be written the same, and no
  choice is a symbol the wording writes itself (A, R, I, t: `RESERVED` in `tests/test_terms.py`, which also checks that
  each is still used in some text). Differences of case only (ra / Ra, rp / Rp) are allowed.

## In the code

- In an f-string the braces are doubled (`{{sym_internal_R}}`), like any field left for `.format()`.
- To add a choice: add it to the role's tuple in `CHOICES` (it must not be a choice of another role) and to its line in
  `config/terms.conf`. To add a role: a field in `Term`, a choice list in `CHOICES`, the token in the texts and a line in
  the file (a role that is a word goes in `WORD_ROLES` too, with the name its tokens use). To add a fixed symbol: an entry
  in `FIXED` and its token.
- The product and file kind names (Plate Curve Grapher, Plate Curve Graph, Plate Graph Template) keep their words.
  Identifiers (`plate_V`), comments, docstrings and `.claude/docs/` keep "plate" (they are not shown to the user).
- **The user guide** (`help/using.md`, Help > Using Plate Curve Grapher) is not a wording module, but is written with the
  same tokens: `help_text.using_guide` reads it and calls `terms.resolve`, so the user's terms show in it.
  `tests/test_using_guide.py` fails on a default word or symbol written as it is, and on a token left over.
- **Saved files** hold no term: their keys are the code names (`plate_V`, `grid_V`, `rk_kohm`...) and the
  `format` and `graph_type` values are fixed identifiers, so a file opens the same with any terms.
- Not covered: the spelling of other words (bypass / decouple).
- `tests/test_terms.py` sets every role to a marker nothing like a default and fails on a left-over `plate`, `Plate`,
  `tube`, `Tube` or default symbol in any text of the wording modules (the product names excepted), and on a fixed symbol
  written as itself instead of its token; it checks that every role and every fixed symbol is used, that no token is left
  in the texts shown, and the reading of the settings file. The tests run with PCG_TERMS_FILE="" (`tests/helpers.py`,
  `tests/run_all.py`).
