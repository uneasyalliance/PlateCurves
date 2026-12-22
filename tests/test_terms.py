#
#  test_terms.py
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

"""Tests of the terms (pcg/strings/terms.py): the tokens are replaced by what each role is set to, the settings file is
read and checked, the program starts with the defaults, and with every role set to something else no default word or
symbol is left in the wording (so every text goes through the tokens). No Qt."""
import ast
import os
import re
import sys
import tempfile

from helpers import Checks
from pcg import strings as STR
from pcg.core import data_paths
from pcg.strings import terms

check = Checks()
STRINGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pcg", "strings")
PRODUCT_NAMES = ("Plate Curve Grapher", "Plate Curve Graph", "Plate Graph Template")  # (they keep their words)
TOKEN = re.compile(r"\{(a_anode|anode|Anode|a_device_name|device_name|Device_name|sym_\w+)\}")
RESERVED = ("A", "R", "I", "t")  # (symbols the wording writes itself: no role may be set to one)
SHIPPED = os.path.join(data_paths.APP_DIR, "config", "terms.conf")
FIXED_LEFT_OVER = [re.compile(r"(?<![\w{])" + re.escape(symbol) + r"(?![A-Za-z_}])") for symbol in terms.FIXED.values()]


####################################################################################################
##  PROJECT CONVENTIONS  >  Terms and user guide
####################################################################################################
def test_terms():
    # ---------------------------------------------------------------- the choices
    defaults = terms.DEFAULT_TERM
    check(defaults.anode == "plate" and defaults.device_name == "tube" and defaults.anode_V == "Eb"
          and defaults.internal_R == "rp", "the defaults")
    check(terms.TERM == defaults and terms.PROBLEMS == [], "the program starts with the defaults (no terms file)")
    check(set(terms.CHOICES) == set(terms.Term._fields), "a choice list for each role")
    symbols = [symbol for role, choices in terms.CHOICES.items() if role not in terms.WORD_ROLES for symbol in choices]
    symbols += terms.FIXED.values()
    check(len(symbols) == len(set(symbols)), "a symbol is a choice of one role only, and is not a fixed symbol")
    check(not set(terms.FIXED) & set(terms.CHOICES), "a role is either fixed or a choice")
    check(not set(RESERVED) & set(symbols), f"a choice is a symbol the wording uses itself: {set(RESERVED) & set(symbols)}")
    check(terms._settings_path() == "", "the tests run without a terms file")
    project = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(terms.__file__))))
    check(project == data_paths.APP_DIR, "the terms file is looked for in the folder of core.data_paths.APP_DIR")
    os.environ.pop("PCG_TERMS_FILE")
    check(terms._settings_path() == SHIPPED, "without PCG_TERMS_FILE it is config/terms.conf in the program's folder")
    os.environ["PCG_TERMS_FILE"] = ""

    # ---------------------------------------------------------------- the replacement
    text = "{Anode} Volts, {anode} current, {a_anode} current, {sym_anode_V} {sym_external_R} {unit}"
    check(terms.resolve(text, defaults) == "Plate Volts, plate current, a plate current, Eb Ra {unit}", "defaults")
    anode = defaults._replace(anode="anode", anode_V="Va", external_R="Rp")
    check(terms.resolve(text, anode) == "Anode Volts, anode current, an anode current, Va Rp {unit}", "anode")
    device = "{device_name} {Device_name} {a_device_name}"
    check(terms.resolve(device, defaults) == "tube Tube a tube", "the device name")
    check(terms.resolve(device, defaults._replace(device_name="valve")) == "valve Valve a valve", "valve")
    fixed = "{sym_cathode_R} {sym_load_R} {sym_output_Z}"
    check(terms.resolve(fixed, defaults) == "Rk RL Zout" and terms.resolve(fixed, anode) == "Rk RL Zout", "fixed symbols")
    check(terms._article("plate") == "a" and terms._article("anode") == "an", "the article follows the first letter")
    check(terms._resolve_value({"k": ["{anode}", ("{Anode}", 3)]}) == {"k": ["plate", ("Plate", 3)]}, "containers")

    # ---------------------------------------------------------------- the terms file
    parsed, problems = terms._parse_settings("""# a comment
anode = anode  # trailing comment

  anode_V   =   Va
bad line
gm =
anode = plate
= x
""")
    check(parsed == {"anode": (2, "anode"), "anode_V": (4, "Va")} and len(problems) == 4, f"the lines {parsed} {problems}")
    check(any("line 5" in problem for problem in problems) and any("given again (line 2)" in p for p in problems), "which")

    with tempfile.TemporaryDirectory() as folder:
        def write(content):
            path = os.path.join(folder, "terms.conf")
            with open(path, "w", encoding="utf-8") as out:
                out.write(content)
            return path

        check(terms._load_term("") == (defaults, []), "no file name")
        check(terms._load_term(os.path.join(folder, "none.conf")) == (defaults, []), "no file")
        term, problems = terms._load_term(write("anode = anode\nanode_V = Va  # the Va\nmu = mu\ndevice_name = valve\n"))
        chosen = defaults._replace(anode="anode", anode_V="Va", mu="mu", device_name="valve")
        check(term == chosen and problems == [], f"some roles {term}")
        term, problems = terms._load_term(write("anode = tube\ncolour = x\ngm = S\nnonsense\nRk = 1\ncathode_R = Rk\n"))
        check(term == defaults._replace(gm="S") and len(problems) == 5, f"a wrong value, role and line {problems}")
        check(sum("is not a setting" in problem for problem in problems) == 1, "a fixed symbol is not a setting")
        named = os.path.join(folder, "terms.conf") + ": line "
        check(all(problem.startswith(named) for problem in problems), "each problem names the file and the line")
        term, problems = terms._load_term(write(""))
        check(term == defaults and problems == [], "an empty file")
        term, problems = terms._load_term(write("\ufeffanode = anode\n"))
        check(term.anode == "anode" and problems == [], "a byte order mark at the start is ignored")

    # the file that comes with the program holds the defaults, and says what each name is and what the choices are
    term, problems = terms._load_term(SHIPPED)
    check(term == defaults and problems == [], f"the shipped file is the defaults {problems}")
    with open(SHIPPED, encoding="utf-8") as shipped:
        shipped_lines = shipped.read().splitlines()
    for role, choices in terms.CHOICES.items():
        line = next((each for each in shipped_lines if each.startswith(role + " = ")), None)
        comment = "" if line is None else line.partition("#")[2]
        check(line is not None and f"{choices[0]} (default" in comment and all(choice in comment for choice in choices),
              f"the shipped file has a line for {role} that names the default and every choice")

    # ---------------------------------------------------------------- no token is left in the wording that is shown
    for name, value in vars(STR).items():
        if isinstance(value, (str, dict, list, tuple)):
            check(TOKEN.search(repr(value)) is None, f"{name} still has a token: {value!r}")

    # ---------------------------------------------------------------- every text goes through the tokens
    # every role set to a marker that is nothing like a default: what is left in a text is written outside the tokens
    marked = terms.Term(**{role: f"@{number}@" for number, role in enumerate(terms.Term._fields)})
    LEFT_OVER = [re.compile(r"\b(plate|Plate|tube|Tube)\b")]
    for role in terms.Term._fields:
        if role not in terms.WORD_ROLES:
            LEFT_OVER.append(re.compile(r"(?<![\w{])" + re.escape(defaults._asdict()[role]) + r"(?![A-Za-z_}])"))
    texts = []
    for file_name in ("general.py", "domain.py", "help.py"):
        with open(os.path.join(STRINGS_DIR, file_name), encoding="utf-8") as source:
            tree = ast.parse(source.read())
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node, clean=False):
                docstrings.add(id(node.body[0].value))
        texts += [(file_name, node.value) for node in ast.walk(tree)
                  if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings]
    check(len(texts) > 500, f"the wording was read ({len(texts)} texts)")
    used = set()
    fixed_used = set()
    for file_name, value in texts:
        shown = terms.resolve(value, marked)
        used.update(terms.Term._fields[int(number)] for number in re.findall(r"@(\d+)@", shown))
        fixed_used.update(re.findall(r"\{sym_(" + "|".join(terms.FIXED) + r")\}", value))
        for pattern in FIXED_LEFT_OVER:  # (the text as it is written: a fixed symbol is a token too)
            found = pattern.search(value)
            check(found is None, f"{file_name}: {value!r} has {found and found.group()!r} that is not a token")
        for product in PRODUCT_NAMES:
            shown = shown.replace(product, "")
        for pattern in LEFT_OVER:
            found = pattern.search(shown)
            check(found is None, f"{file_name}: {value!r} has {found and found.group()!r} that is not a token")
    check(used == set(terms.Term._fields), f"every role is used in some text: {set(terms.Term._fields) - used}")
    check(fixed_used == set(terms.FIXED), f"every fixed symbol is used in some text: {set(terms.FIXED) - fixed_used}")
    written = " ".join(terms.resolve(value, marked) for _, value in texts)
    for symbol in RESERVED:  # (the list stays true: each is still written in some text)
        pattern = r"(?<![\w{])" + re.escape(symbol) + r"(?![\w}])"
        check(re.search(pattern, written), f"RESERVED has {symbol}: no text uses it")

    check("PySide6" not in sys.modules, "the terms import no Qt")


test_terms()
check.finish()
