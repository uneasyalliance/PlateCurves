#
#  test_nested_first.py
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

"""Layout rules (.claude/rules/layout.md): functions and classes defined inside a function (classes inside a class)
come first in it, right after the docstring, before any other statement, and each has a blank line before it. Checked on
the production code by reading the source (no Qt needed)."""
import ast
import glob
import os

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def nested_definitions(node: ast.AST, kinds: tuple[type, ...]) -> list[ast.AST]:
    """The definitions of the given kinds inside `node` that belong to it (not those inside those definitions), at
    any depth."""
    found = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, DEFINITIONS):
            if isinstance(child, kinds):
                found.append(child)
        else:
            found.extend(nested_definitions(child, kinds))
    return found


def blank_before(lines: list[str], node: ast.AST) -> bool:
    """True if the line above the definition `node` (above its decorators and the comment lines stuck to it) is
    blank."""
    first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    above = first - 2  # (index of the line above, counting from 0)
    while above >= 0 and lines[above].lstrip().startswith("#"):
        above -= 1

    return above >= 0 and not lines[above].strip()


def problems(path: str) -> list[str]:
    with open(path, encoding="utf-8") as f:  # RI#41
        text = f.read()
    lines = text.splitlines()
    tree = ast.parse(text)
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, DEFINITIONS):
            continue

        # (a class's methods are not nested definitions: only classes inside a class count)
        kinds = (ast.ClassDef,) if isinstance(node, ast.ClassDef) else DEFINITIONS
        body = list(node.body)
        leading = body[0].value if body and isinstance(body[0], ast.Expr) else None
        if isinstance(leading, ast.Constant) and isinstance(leading.value, str):  # RI#41: only a string is a docstring
            body = body[1:]  # (the docstring)
        first = 0
        while first < len(body) and isinstance(body[first], DEFINITIONS):
            if isinstance(node, ast.ClassDef) and not isinstance(body[first], ast.ClassDef):
                break  # (a method: the nested classes must come before the first one)

            first += 1
        allowed = {id(statement) for statement in body[:first]}
        for statement in body[:first]:
            if isinstance(statement, kinds) and not blank_before(lines, statement):
                found.append(f"{os.path.relpath(path, root)}:{statement.lineno} {node.name}: "
                             f"{getattr(statement, 'name', '?')} has no blank line before it")
        for statement in body:
            if isinstance(statement, DEFINITIONS):
                inside = [statement] if isinstance(statement, kinds) else []
            else:
                inside = nested_definitions(statement, kinds)
            for inner in inside:
                if id(inner) not in allowed:
                    found.append(f"{os.path.relpath(path, root)}:{inner.lineno} {node.name}: "
                                 f"{getattr(inner, 'name', '?')} is not at the top")
    return found


####################################################################################################
##  PROJECT CONVENTIONS  >  Package layers and nested definitions
####################################################################################################
def test_nested_definitions_come_first():
    files = sorted(glob.glob(os.path.join(root, "pcg", "**", "*.py"), recursive=True))
    files.append(os.path.join(root, "plate_curve_grapher.py"))
    errors = [line for path in files for line in problems(path)]
    assert not errors, "\n".join(errors)


test_nested_definitions_come_first()
print("ALL OK")
