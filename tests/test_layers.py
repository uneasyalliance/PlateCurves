#
#  test_layers.py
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

"""The direction of the imports between the packages of pcg: core (the data and its rules) imports nothing but itself,
calc (the calculations and the geometry) imports core and itself, presentation (what the screen shows: the readout's
rows, the visibility model, the help rows, hints, menu texts) imports core, calc and itself, ui (everything that uses
Qt, and ui/tools, its tools and modes) may import all of them. Neither core, calc nor presentation touches Qt, directly
or through another module. No Qt."""
import ast
import os
import subprocess
import sys

from helpers import Checks

check = Checks()
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pcg")
# (RI#39: strings, the wording, imports only itself, and no Qt, like the three below it; every package may use it)
ALLOWED = {"core": {"core"}, "calc": {"core", "calc"}, "presentation": {"core", "calc", "presentation"},
           "strings": {"strings"}}
QT_PACKAGES = {"PySide6", "shiboken6", "PyQt5", "PyQt6"}  # RI#39: any of the Qt bindings counts as Qt


def package_of(path):
    """('core',), ('ui', 'tools'), ... for a file under pcg; () for a file directly in pcg."""
    folder = os.path.relpath(os.path.dirname(path), root)
    return () if folder == "." else tuple(folder.split(os.sep))


def imported_packages(path):
    """The pcg packages (core, calc, ui) that a file imports from, and whether it imports PySide6."""
    parts = package_of(path)
    with open(path, encoding="utf-8") as f:  # RI#39
        tree = ast.parse(f.read())
    found, qt = set(), False
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level == 0:
                name = node.module or ""
                qt = qt or name.split(".")[0] in QT_PACKAGES
                if name.startswith("pcg."):
                    found.add(name.split(".")[1])
                elif name == "pcg":  # RI#39: from pcg import ui
                    found.update(a.name for a in node.names)
            else:
                depth = len(parts) - (node.level - 1)  # how many names of the file's own package path are kept
                base = list(parts[:depth]) + (node.module.split(".") if node.module else [])
                if base:
                    found.add(base[0])
                elif node.module is None:
                    found.update(a.name for a in node.names)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                qt = qt or alias.name.split(".")[0] in QT_PACKAGES
                if alias.name.startswith("pcg."):
                    found.add(alias.name.split(".")[1])
    return found, qt


####################################################################################################
##  PROJECT CONVENTIONS  >  Package layers and nested definitions
####################################################################################################
def test_every_file_has_its_place():
    # ---- every file has its place: only __init__ sits directly in pcg
    loose = [f for f in os.listdir(root) if f.endswith(".py") and f != "__init__.py"]
    check(not loose, f"files directly in pcg (put them in core, calc, presentation or ui): {loose}")


def test_imports_go_the_allowed_way():
    # ---- the imports go the allowed way
    for package, allowed in ALLOWED.items():
        folder = os.path.join(root, package)
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".py"):
                continue

            found, qt = imported_packages(os.path.join(folder, name))
            others = found - allowed - {"strings"}
            check(not others, f"pcg/{package}/{name} imports from {sorted(others)}, but may only use {sorted(allowed)}")
            check(not qt, f"pcg/{package}/{name} imports PySide6")


def test_loading_brings_in_no_qt():
    # ---- and really: loading all of core, calc and presentation brings no Qt in
    modules = []
    for package in ALLOWED:
        for name in sorted(os.listdir(os.path.join(root, package))):
            if name.endswith(".py") and name != "__init__.py":
                modules.append(f"pcg.{package}.{name[:-3]}")

    script = "import sys, importlib\nfor m in %r: importlib.import_module(m)\nprint(any(q in sys.modules for q in %r))" % (modules, sorted(QT_PACKAGES))
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=os.path.dirname(root), capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": os.path.dirname(root)})
    loaded_qt = result.stdout.strip() != "False"
    check(result.returncode == 0 and not loaded_qt, f"core, calc or presentation load Qt: {result.stdout} {result.stderr}")


test_every_file_has_its_place()
test_imports_go_the_allowed_way()
test_loading_brings_in_no_qt()
check.finish()
