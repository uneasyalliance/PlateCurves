#
#  terms.py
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

"""The words and symbols that people write differently (plate or anode, Eb or Va, rp or ra...), chosen once for the
whole program, independently of the language and the region.

A text in `domain.py` writes each of them as a token, which is replaced when the module is loaded (so `STR.NAME` is
ready-made text and its users need not know): `{anode}` is the word, `{Anode}` the same with a capital (a label, a
title, the start of a sentence), `{a_anode}` the word with its article ("a plate", "an anode"); `{device_name}`,
`{Device_name}` and `{a_device_name}` likewise for tube or valve; and `{sym_<role>}` the symbol of a role (see `Term`):
`{sym_anode_V}`, `{sym_anode_I}`, `{sym_internal_R}`, `{sym_external_R}`, `{sym_external_ac_R}`, `{sym_supply_V}`,
`{sym_grid_V}`, `{sym_gm}` and `{sym_mu}`. The symbols that nobody chooses (`FIXED`: `{sym_cathode_R}`, `{sym_load_R}`
and `{sym_output_Z}`) are tokens too, so that every symbol the wording shows is defined here, but the settings file
can't change them. In a text that is an f-string the braces are doubled, as for any field that is left for `.format()`.

What is used for each role is the first choice in `CHOICES` unless the settings file (`config/terms.conf` in the
program's folder, or the file named by the PCG_TERMS_FILE environment variable; "" for none) says otherwise: a text
file with a line `role = choice  # comment` for each role it sets (blank lines and lines of comment are allowed; a
choice is written as it is shown). A value that is not a choice, a name that is not a role, a line that is not of that
form, a role given twice, a fixed symbol, or a file that can't be read is reported on stderr (with the line number)
and the default is used. A change takes effect when the program is started again. The shipped file holds the
defaults, so it changes nothing; `tests/test_terms.py` checks that it does. The product and file kind names
(Plate Curve Grapher, Plate Curve Graph) do not follow the terms. Nothing here imports another package of the
program."""
import os
import sys
from typing import NamedTuple

# ---- Unicode characters (named here, not written in the wording; the others are in general.py and domain.py)
U_MU = "\u03bc"  # Greek small letter mu: the amplification factor

# ---- The roles


class Term(NamedTuple):
    """What is written for each role (the field names are the keys of the settings file)."""
    anode: str  # the electrode: plate or anode
    device_name: str  # the device: tube or valve
    anode_V: str  # the voltage at the anode
    anode_I: str  # the current at the anode
    internal_R: str  # the resistance of the device itself (the slope of its curve)
    external_R: str  # the resistor in the anode circuit (the load line's Ra)
    external_ac_R: str  # the resistance the signal sees: that resistor in parallel with the load RL
    supply_V: str  # the supply voltage
    grid_V: str  # the voltage at the grid
    gm: str  # the transconductance
    mu: str  # the amplification factor


# The choices for each role, the default first. A symbol is a choice of one role only (`tests/test_terms.py` checks it),
# so that two roles can never be written the same.
CHOICES = {
        "anode": ("plate", "anode"),
        "device_name": ("tube", "valve"),
        "anode_V": ("Eb", "Ep", "Ea", "Vp", "Va"),
        "anode_I": ("Ib", "Ip", "Ia"),
        "internal_R": ("rp", "ra", "Ri"),
        "external_R": ("Ra", "Rp"),
        "external_ac_R": ("Rac", "Ra(ac)", "Rp(ac)"),
        "supply_V": ("B+", "Ebb", "HT"),
        "grid_V": ("Ec", "Eg", "Vg"),
        "gm": ("gm", "Gm", "S"),
        "mu": (U_MU, "mu")}

# The roles that are words (the others are symbols), and the word each is written as in a token: {anode}, {device_name}
WORD_ROLES = {"anode": "anode", "device_name": "device_name"}

# The symbols the settings file can't change, by role (the wording writes them as `{sym_<role>}`)
FIXED = {
        "cathode_R": "Rk",
        "load_R": "RL",
        "output_Z": "Zout"}

DEFAULT_TERM = Term(**{role: choices[0] for role, choices in CHOICES.items()})


def _settings_path() -> str:
    """The settings file ("" for none): PCG_TERMS_FILE if that is set (the tests set it to ""), else
    `config/terms.conf` in the folder that holds plate_curve_grapher.py (the same folder as
    `core.data_paths.APP_DIR`)."""
    named = os.environ.get("PCG_TERMS_FILE")
    if named is not None:
        return named

    folder = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # (this is pcg/strings/)

    return os.path.join(folder, "config", "terms.conf")


def _parse_settings(text: str) -> tuple[dict[str, tuple[int, str]], list[str]]:
    """The lines `name = value  # comment` of a settings text: each name with its line number and value, and what was
    wrong (a line that is not of that form, an empty value, a name given again: the first is kept). Everything from a
    # on is a comment; blank lines are skipped."""
    found: dict[str, tuple[int, str]] = {}
    problems = []
    for number, line in enumerate(text.splitlines(), start=1):
        content = line.split("#", 1)[0].strip()
        if not content:
            continue

        name, equals, value = content.partition("=")
        name, value = name.strip(), value.strip()
        if not equals or not name or not value:
            problems.append(f"line {number}: expected 'name = value', not '{content}'")
        elif name in found:
            problems.append(f"line {number}: '{name}' is given again (line {found[name][0]}); the first is used")
        else:
            found[name] = (number, value)

    return found, problems


def _load_term(path: str) -> tuple[Term, list[str]]:
    """The term the file at `path` asks for, and what was wrong with the file (empty if nothing). No file, or "", is
    the default term; each line that can't be used leaves its role at the default."""
    if not path or not os.path.isfile(path):
        return DEFAULT_TERM, []

    try:
        with open(path, encoding="utf-8-sig") as source:
            text = source.read()
    except (OSError, ValueError) as error:
        return DEFAULT_TERM, [f"{path}: can't be read ({error}); the default terms are used"]

    found, problems = _parse_settings(text)
    chosen = DEFAULT_TERM._asdict()
    for role, (number, value) in found.items():
        if role in FIXED:
            problems.append(f"line {number}: '{role}' is not a setting (it is always {FIXED[role]})")
        elif role not in CHOICES:
            problems.append(f"line {number}: '{role}' is not a role (the roles are {', '.join(CHOICES)})")
        elif value not in CHOICES[role]:
            allowed = ", ".join(CHOICES[role])
            problems.append(f"line {number}: {role}: {value!r} is not one of {allowed}; the default is used")
        else:
            chosen[role] = value

    return Term(**chosen), [f"{path}: {problem}" for problem in problems]


TERM, PROBLEMS = _load_term(_settings_path())
for _problem in PROBLEMS:
    print(_problem, file=sys.stderr)


def _article(word: str) -> str:
    """The article of a word ("a" or "an"), by its first letter."""
    assert word  # RI#37: the words are from fixed choices (CHOICES), none empty
    if word[0].lower() in "aeiou":
        return "an"

    return "a"


def resolve(text: str, term: Term | None = None) -> str:
    """The text with its tokens replaced by what `term` (the one in use if None) writes."""
    term = term or TERM
    replacements = {}
    for role, token in WORD_ROLES.items():
        word = getattr(term, role)
        replacements["{a_" + token + "}"] = f"{_article(word)} {word}"
        replacements["{" + token + "}"] = word
        replacements["{" + token[0].upper() + token[1:] + "}"] = word[0].upper() + word[1:]
    for role in Term._fields:
        if role not in WORD_ROLES:
            replacements["{sym_" + role + "}"] = getattr(term, role)
    for role, symbol in FIXED.items():
        replacements["{sym_" + role + "}"] = symbol
    for token, replacement in replacements.items():
        text = text.replace(token, replacement)

    return text


def _resolve_value(value: object) -> object:
    """A text with its tokens replaced; a dict, list or tuple of texts with each of them replaced (keys are kept);
    anything else as it is."""
    if isinstance(value, str):
        return resolve(value)

    if isinstance(value, dict):
        return {key: _resolve_value(item) for key, item in value.items()}

    if type(value) is list:
        return [_resolve_value(item) for item in value]

    if type(value) is tuple:
        return tuple(_resolve_value(item) for item in value)

    return value


def resolve_module(namespace: dict[str, object]) -> None:
    """Replace the tokens in every text constant of a wording module (also in its dicts, lists and tuples of texts);
    call it with `globals()` at its end."""
    for name, value in list(namespace.items()):
        if not name.startswith("_"):
            namespace[name] = _resolve_value(value)
