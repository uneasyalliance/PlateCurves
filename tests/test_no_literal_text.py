#
#  test_no_literal_text.py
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

"""Looks for wording left in the code: a string literal (or f-string) passed straight to something the user sees
(a message box, a menu, a label, the status line, a popup title). It all belongs in pcg/strings. No Qt."""
import ast
import os

from helpers import Checks

check = Checks()
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pcg")

# Calls whose arguments the user reads, by the name of the function or method
SINKS = {
    "warning", "question", "about", "information", "critical", "QMessageBox", "QLabel", "QAction", "QPushButton",
    "addMenu", "setWindowTitle", "showMessage", "show_message", "commit", "cancel", "setText", "setToolTip",
    "setStatusTip", "ask_numbers", "ask_numbers_or_extra", "ask_one_of", "MenuEntry", "show_help_table",
    "getSaveFileName", "cancel_pick", "show_tip",
    # RI#40: the newer popups and the widgets and painters that show text
    "ask_choice", "ask_optional_numbers", "ask_anyway", "ask_signal_level", "ask_text", "ask_save_path", "show_notice",
    "show_about", "show_text", "show_markdown", "show_prompt", "new_popup", "_note_label", "NumberField", "OneOfField",
    "QCheckBox", "QRadioButton", "QGroupBox", "drawText", "setPlaceholderText", "setTitle", "addItem"}
# Literals that are allowed (file name, text): not wording
ALLOWED = {("recent.py", "PlateCurveGrapher"), ("info_icon.py", "i")}  # (the letter drawn as the info icon, RI#40)


def has_letters(value: str) -> bool:
    return any(c.isalpha() for c in value)


def call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    if isinstance(node.func, ast.Name):
        return node.func.id
    return None


def literals(node: ast.AST) -> list[ast.AST]:
    """The string literals and f-strings written directly in the arguments of a call (also inside lists and tuples
    of arguments, and in a conditional)."""
    found = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.Constant) and isinstance(child.value, str) and has_letters(child.value):
            found.append(child)
        elif isinstance(child, ast.JoinedStr):
            if any(isinstance(v, ast.Constant) and has_letters(str(v.value)) for v in child.values):
                found.append(child)
        elif isinstance(child, (ast.List, ast.Tuple, ast.IfExp, ast.BinOp)):
            found += literals(child)
    return found


def python_files():
    """The file names (as the exceptions name them) and paths of all the code under pcg, but for the wording (STR)."""
    found = []
    for folder, folders, names in os.walk(root):
        folders[:] = [d for d in folders if d not in ("strings", "__pycache__")]
        found += [(n, os.path.join(folder, n)) for n in names if n.endswith(".py")]
    return sorted(found)


# ---------------------------------------------------------------- every other literal is a known exception
# Not wording, by kind: symbols, file keys and paths named in messages, shortcuts, file formats, style sheets,
# settings names. (The values of Enum members, such as the mode ids, are skipped.) Anything new that is not an
# identifier-like name has to be added here on purpose.
WHOLE_FILES = {"style.py", "shortcuts.py"}  # colors and key codes
EXCEPTIONS = {
    "aliases.py": {"FramePoint", "FrameVector"},  # (the name of a type variable)
    "dialogs.py": {"color: #b00020;"},
    "file_validation.py": {
        "axes x_title", "axes y_title", "load_line label", " label", ": visible", ": border",
        "load_line grid_tangents["},  # the file's own keys, named in a problem
    "filekinds.py": {"Ctrl+I", "Ctrl+T", "Ctrl+O", ".pcg_tmpl", "plate-graph-template", ".pcg", "plate-curve-graph"},
    "files.py": {"utf-8", ".saving"},  # (the temporary file of a save, RI#4)
    "data_paths.py": {"LICENSE", "using.md"},  # (file names)
    "geometry.py": {"[+-]?\\d*\\.?\\d*", "\\D"},  # (patterns for the digits of an entered number)
    "help_text.py": {"utf-8", "[^\\w\\- ]"},  # (the pattern of what a heading's link name leaves out)
    "main_window.py": {"utf-8"},
    "overlay.py": {".10g"},
    "recent.py": {"PlateCurveGrapher", "recentFiles"},
    "grid_panel.py": {"gridPanel", "#b35c00", "#c00000", "color: ", "; font-weight: bold;"},
    "side_panel.py": {"#fbf6e9", "#1f3a6e", "Section", "Body"}}
EXCEPTION_PREFIXES = {  # style sheet pieces
    "graph_view.py": ("QLabel {",),
    "grid_panel.py": ("QLabel#",),
    "side_panel.py": ("QScrollArea {", "; }QScrollArea#", "; }QLabel#", "; font-size: 13px; }QLabel#", "QLabel#cell {")}


def docstring_ids(tree: ast.AST) -> set[int]:
    """The ids of the docstrings, and of the values of Enum members (ids such as a mode's name, not wording)."""
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and any("Enum" in ast.unparse(base) for base in node.bases):
            for member in node.body:
                if isinstance(member, ast.Assign) and isinstance(member.value, ast.Constant):
                    ids.add(id(member.value))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                ids.add(id(first.value))
    return ids


####################################################################################################
##  PROJECT CONVENTIONS  >  Wording
####################################################################################################
def test_no_literal_text():
    for file, path in python_files():
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and call_name(node) in SINKS):
                continue
            holders = [*node.args, *[k.value for k in node.keywords]]
            for holder in holders:
                for lit in literals(ast.Tuple(elts=[holder], ctx=ast.Load())):
                    value = lit.value if isinstance(lit, ast.Constant) else "<f-string>"
                    if (file, value) not in ALLOWED:
                        check(False, f"{path}:{lit.lineno}: wording in the code: {value!r}")

    for file, path in python_files():
        if file in WHOLE_FILES:
            continue
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        skip = docstring_ids(tree)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip):
                continue
            value = node.value
            if not has_letters(value) or (value.isidentifier() and (value.islower() or "_" in value)):
                continue  # a name (a key, an attribute), or no letters at all (symbols, separators)

            if value in EXCEPTIONS.get(file, ()) or value.startswith(EXCEPTION_PREFIXES.get(file, ("\0",))):
                continue

            check(False, f"{path}:{node.lineno}: a literal that is not in pcg/strings or the exceptions: {value!r}")


test_no_literal_text()
check.finish()
