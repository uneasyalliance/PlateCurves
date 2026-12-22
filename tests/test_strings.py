#
#  test_strings.py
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

"""Tests of the wording package (pcg/strings): the names are unique across its modules, every name is used somewhere in
pcg/, every template's fields are plain names and it formats with just those, and the functions that assemble
wording (plurals, capitals) give the right texts. No Qt."""
import inspect
import os
import re
import string
import sys

from helpers import Checks
from pcg import strings as STR
from pcg.strings import domain, general, help as help_text

check = Checks()


def is_constant_name(name):
    """A text constant's name: a group prefix in capitals, then capitals, except where an abbreviation or unit symbol
    keeps its own capitalization as it is written (READOUT_rp, READOUT_Ec, UNIT_mA_PER_V)."""
    return name.split("_")[0].isupper() and re.fullmatch(r"[A-Za-z0-9_]+", name) is not None and not name.islower()


def public(module):
    """The names a module defines for others: constants and functions, nothing imported or private."""
    return {name: value for name, value in vars(module).items()
            if not name.startswith("_") and (isinstance(value, str) or inspect.isfunction(value))}


AMBIGUOUS_UNITS = {domain.UNIT_AMP}  # (amps: "A" is also the gain's symbol and clear from the context)

# ---------------------------------------------------------------- every name is used outside the package
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pcg")


####################################################################################################
##  PROJECT CONVENTIONS  >  Wording
####################################################################################################
def test_unique_names():
    modules = {"general": general, "domain": domain, "help": help_text}

    # ---------------------------------------------------------------- unique names, one namespace
    seen = {}
    for module_name, module in modules.items():
        names = public(module)
        for name, value in names.items():
            check(name not in seen, f"{name} is defined in both {seen.get(name)} and {module_name}")
            seen[name] = module_name
            check(getattr(STR, name) is value, f"STR.{name} is not the one in {module_name}")
            if isinstance(value, str):
                check(is_constant_name(name), f"{name}: a text constant has a name in capitals (but for abbreviations)")
            else:
                check(name.islower() and value.__module__ == module.__name__, f"{name}: a function defined in its module")
        check(not [n for n, v in vars(module).items() if not n.startswith("_") and not (n in names or is_constant_name(n))],
              f"{module_name}: only wording is public (underscore the imports)")

    # ---------------------------------------------------------------- the same text is not written twice under two names
    by_text = {}
    for name in seen:
        value = getattr(STR, name)
        if isinstance(value, str) and not name.startswith("U_"):  # (the named characters are what other names are made of)
            by_text.setdefault(value, []).append(name)
    for value, names in by_text.items():
        check(len(names) == 1, f"the text {value!r} has several names: {names}")

    # ---------------------------------------------------------------- templates: fields are plain names
    formatter = string.Formatter()
    for name in seen:
        value = getattr(STR, name)
        if isinstance(value, str):
            fields = [field for _, field, _, _ in formatter.parse(value) if field is not None]
            check(all(re.fullmatch(r"[a-z_]+", field) for field in fields), f"{name}: fields must be plain names {fields}")

    # ---------------------------------------------------------------- units are written only in the Units group
    units = {value for name, value in vars(domain).items() if name.startswith("UNIT_")}
    for name in seen:
        value = getattr(STR, name)
        if isinstance(value, str) and not name.startswith(("UNIT_", "U_")):
            without_fields = re.sub(r"\{[^}]*\}", " ", value)
            bare = [
                unit for unit in units - AMBIGUOUS_UNITS
                if re.search(r"(?<!\w)" + re.escape(unit) + r"(?!\w)", without_fields)]
            check(not bare, f"{name}: the unit {bare} is written in the text; use a unit field or STR.volts()")

    # ---------------------------------------------------------------- every template formats with just the fields it names
    for name in seen:
        value = getattr(STR, name)
        if isinstance(value, str):
            values = {field: (1 if spec else "x") for _, field, spec, _ in formatter.parse(value) if field is not None}
            try:
                check("{" not in value.format(**values), f"{name}: a field was left unfilled")
            except (KeyError, IndexError, ValueError) as error:
                check(False, f"{name}: does not format with its own fields ({error!r})")
    sources = []
    for folder, _, files in os.walk(root):
        if os.path.basename(folder) == "strings" or "__pycache__" in folder:
            continue
        for file in files:
            if file.endswith(".py"):
                with open(os.path.join(folder, file), encoding="utf-8") as f:
                    sources.append(f.read())
    used = "\n".join(sources)
    package = ""
    for module in modules:
        with open(os.path.join(root, "strings", module + ".py"), encoding="utf-8") as f:
            package += f.read()
    for name in seen:
        inside = len(re.findall(r"\b" + name + r"\b", package)) > 1  # (a function of the package builds on it)
        check(re.search(r"\bSTR\." + name + r"\b", used) or inside, f"{name} is not used anywhere in pcg/")


def test_functions_that_assemble_wording():
    # ---------------------------------------------------------------- the functions that assemble wording
    check(STR.limit_description(name=STR.LIMIT_POWER_NAME, noun=STR.LIMIT_NOUN_CURVE)
          == "Max plate dissipation curve", "limit")
    check(STR.limit_description(name=STR.LIMIT_VOLTAGE_NAME, noun=STR.LIMIT_NOUN_LINE)
          == "Max plate voltage line", "limit")
    for value, capital, lower in (("opaque", "Opaque", "opaque"), ("translucent", "Translucent", "translucent"),
                                  ("transparent", "Transparent", "transparent")):
        check(STR.background_name(value=value, capital=True) == capital, f"{value} with a capital")
        check(STR.background_name(value=value, capital=False) == lower, f"{value} without a capital")

    check("PySide6" not in sys.modules, "pcg.strings imports no Qt")


test_unique_names()
test_functions_that_assemble_wording()
check.finish()
