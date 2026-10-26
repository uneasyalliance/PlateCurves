"""Tests of the wording package (pcg/text): the names are unique across its modules, every name is used somewhere in
pcg/, every template's fields are plain names and it formats with just those, and the functions that assemble
wording (plurals, capitals) give the right texts. No Qt."""
import inspect
import os
import re
import string
import sys

from helpers import Checks
from pcg import text
from pcg.text import domain, general, help as help_text

check = Checks()
modules = {"general": general, "domain": domain, "help": help_text}


def public(module):
    """The names a module defines for others: constants and functions, nothing imported or private."""
    return {name: value for name, value in vars(module).items()
            if not name.startswith("_") and (isinstance(value, str) or inspect.isfunction(value))}


# ---------------------------------------------------------------- unique names, one namespace
seen = {}
for module_name, module in modules.items():
    names = public(module)
    for name, value in names.items():
        check(name not in seen, f"{name} is defined in both {seen.get(name)} and {module_name}")
        seen[name] = module_name
        check(getattr(text, name) is value, f"text.{name} is not the one in {module_name}")
        if isinstance(value, str):
            check(name.isupper(), f"{name}: a text constant has an upper case name")
        else:
            check(name.islower() and value.__module__ == module.__name__, f"{name}: a function defined in its module")
    check(not [n for n, v in vars(module).items() if not n.startswith("_") and not (n in names or n.isupper())],
          f"{module_name}: only wording is public (underscore the imports)")

# ---------------------------------------------------------------- the same text is not written twice under two names
by_text = {}
for name in seen:
    value = getattr(text, name)
    if isinstance(value, str):
        by_text.setdefault(value, []).append(name)
for value, names in by_text.items():
    check(len(names) == 1, f"the text {value!r} has several names: {names}")

# ---------------------------------------------------------------- templates: fields are plain names
formatter = string.Formatter()
for name in seen:
    value = getattr(text, name)
    if isinstance(value, str):
        fields = [field for _, field, _, _ in formatter.parse(value) if field is not None]
        check(all(re.fullmatch(r"[a-z_]+", field) for field in fields), f"{name}: fields must be plain names {fields}")

# ---------------------------------------------------------------- units are written only in the Units group
units = {value for name, value in vars(domain).items() if name.startswith("UNIT_")}
for name in seen:
    value = getattr(text, name)
    if isinstance(value, str) and not name.startswith("UNIT_"):
        without_fields = re.sub(r"\{[^}]*\}", " ", value)
        bare = [unit for unit in units if re.search(r"(?<!\w)" + re.escape(unit) + r"(?!\w)", without_fields)]
        check(not bare, f"{name}: the unit {bare} is written in the text; use a unit field or text.volts()")

# ---------------------------------------------------------------- every template formats with just the fields it names
for name in seen:
    value = getattr(text, name)
    if isinstance(value, str):
        values = {field: (1 if spec else "x") for _, field, spec, _ in formatter.parse(value) if field is not None}
        try:
            check("{" not in value.format(**values), f"{name}: a field was left unfilled")
        except (KeyError, IndexError, ValueError) as error:
            check(False, f"{name}: does not format with its own fields ({error!r})")

# ---------------------------------------------------------------- every name is used outside the package
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pcg")
sources = []
for folder, _, files in os.walk(root):
    if os.path.basename(folder) == "text" or "__pycache__" in folder:
        continue
    for file in files:
        if file.endswith(".py"):
            with open(os.path.join(folder, file), encoding="utf-8") as f:
                sources.append(f.read())
used = "\n".join(sources)
package = ""
for module in modules:
    with open(os.path.join(root, "text", module + ".py"), encoding="utf-8") as f:
        package += f.read()
for name in seen:
    inside = len(re.findall(r"\b" + name + r"\b", package)) > 1  # (a function of the package builds on it)
    check(re.search(r"\btext\." + name + r"\b", used) or inside, f"{name} is not used anywhere in pcg/")

# ---------------------------------------------------------------- the functions that assemble wording
check(text.limit_description(name=text.LIMIT_POWER_NAME, noun=text.LIMIT_NOUN_CURVE) == "Max power curve", "limit")
check(text.limit_description(name=text.LIMIT_VOLTAGE_NAME, noun=text.LIMIT_NOUN_LINE) == "Max voltage line", "limit")
check(text.grid_marked(count=1) == "Grid tangents marked: 1 point.", "one point is singular")
check(text.grid_marked(count=2) == "Grid tangents marked: 2 points.", "two points are plural")
check(text.grid_marked(count=0) == "Grid tangents marked: 0 points.", "zero points are plural")
for value, capital, lower in (("opaque", "Opaque", "opaque"), ("translucent", "Translucent", "translucent"),
                              ("transparent", "Transparent", "transparent")):
    check(text.background_name(value=value, capital=True) == capital, f"{value} with a capital")
    check(text.background_name(value=value, capital=False) == lower, f"{value} without a capital")

check("PySide6" not in sys.modules, "pcg.text imports no Qt")

check.finish()
