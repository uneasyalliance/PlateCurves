"""Tests of the terms (pcg/strings/terms.py): the tokens are replaced by what each role is set to, the settings file is
read and checked, the program starts with the defaults, and with every role set to something else no default word or
symbol is left in the wording (so every text goes through the tokens). No Qt."""
import ast
import json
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
TOKEN = re.compile(r"\{(a_plate|plate|Plate|sym_\w+)\}")

# ---------------------------------------------------------------- the choices
defaults = terms.DEFAULT_TERM
check(defaults.word == "plate" and defaults.plate_V == "Eb" and defaults.internal_R == "rp", "the defaults")
check(terms.TERM == defaults and terms.PROBLEMS == [], "the program starts with the defaults (no terms file)")
check(set(terms.CHOICES) == set(terms.Term._fields), "a choice list for each role")
symbols = [symbol for role, choices in terms.CHOICES.items() if role != "word" for symbol in choices]
check(len(symbols) == len(set(symbols)), "a symbol is a choice of one role only")
RESERVED = ("RL", "Rk", "Zout", "A", "R", "I", "t")  # (symbols the wording writes itself: no role may be set to one)
check(not set(RESERVED) & set(symbols), f"a choice is a symbol the wording uses itself: {set(RESERVED) & set(symbols)}")
check(terms.settings_path() == "", "the tests run without a terms file")
project = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(terms.__file__))))
check(project == data_paths.APP_DIR, "the terms file is looked for in the folder of core.data_paths.APP_DIR")

# ---------------------------------------------------------------- the replacement
text = "{Plate} Volts, {plate} current, {a_plate} current, {sym_plate_V} {sym_external_R} {unit}"
check(terms.resolve(text, defaults) == "Plate Volts, plate current, a plate current, Eb Ra {unit}", "defaults")
anode = defaults._replace(word="anode", plate_V="Va", external_R="Rp")
check(terms.resolve(text, anode) == "Anode Volts, anode current, an anode current, Va Rp {unit}", "anode")
check(terms.article("plate") == "a" and terms.article("anode") == "an", "the article follows the first letter")
check(terms.resolve_value({"k": ["{plate}", ("{Plate}", 3)]}) == {"k": ["plate", ("Plate", 3)]}, "containers")

# ---------------------------------------------------------------- the terms file
with tempfile.TemporaryDirectory() as folder:
    def write(content):
        path = os.path.join(folder, "terms.json")
        with open(path, "w", encoding="utf-8") as out:
            out.write(content)
        return path

    check(terms.load_term("") == (defaults, []), "no file name")
    check(terms.load_term(os.path.join(folder, "none.json")) == (defaults, []), "no file")
    term, problems = terms.load_term(write(json.dumps({"word": "anode", "plate_V": "Va", "mu": "mu"})))
    check(term == defaults._replace(word="anode", plate_V="Va", mu="mu") and problems == [], f"some roles {term}")
    term, problems = terms.load_term(write(json.dumps({"word": "tube", "colour": "x", "gm": "S"})))
    check(term == defaults._replace(gm="S") and len(problems) == 2, f"a wrong value and a wrong role {problems}")
    term, problems = terms.load_term(write("{not json"))
    check(term == defaults and len(problems) == 1, f"not JSON {problems}")
    term, problems = terms.load_term(write("[1]"))
    check(term == defaults and len(problems) == 1, f"not an object {problems}")

# ---------------------------------------------------------------- no token is left in the wording that is shown
for name, value in vars(STR).items():
    if isinstance(value, (str, dict, list, tuple)):
        check(TOKEN.search(repr(value)) is None, f"{name} still has a token: {value!r}")

# ---------------------------------------------------------------- every text goes through the tokens
# every role set to a marker that is nothing like a default: what is left in a text is written outside the tokens
marked = terms.Term(**{role: f"@{number}@" for number, role in enumerate(terms.Term._fields)})
LEFT_OVER = [re.compile(r"\b(plate|Plate)\b")]
for role in terms.Term._fields[1:]:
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
for file_name, value in texts:
    shown = terms.resolve(value, marked)
    used.update(terms.Term._fields[int(number)] for number in re.findall(r"@(\d)@", shown))
    for product in PRODUCT_NAMES:
        shown = shown.replace(product, "")
    for pattern in LEFT_OVER:
        found = pattern.search(shown)
        check(found is None, f"{file_name}: {value!r} has {found and found.group()!r} that is not a token")
check(used == set(terms.Term._fields), f"every role is used in some text: {set(terms.Term._fields) - used}")
written = " ".join(terms.resolve(value, marked) for _, value in texts)
for symbol in RESERVED:  # (the list stays true: each is still written in some text)
    pattern = r"(?<![\w{])" + re.escape(symbol) + r"(?![\w}])"
    check(re.search(pattern, written), f"RESERVED has {symbol}: no text uses it")

check("PySide6" not in sys.modules, "the terms import no Qt")

check.finish()
