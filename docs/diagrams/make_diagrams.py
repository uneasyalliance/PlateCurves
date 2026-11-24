"""Draws the module diagrams in docs/diagrams from the imports in pcg/ (run from the project folder:
`python3 docs/diagrams/make_diagrams.py`). It writes a .dot file per diagram and, if Graphviz (`dot`) is installed,
the .svg beside it. An import that is only there for type checking (under `if TYPE_CHECKING`) is a dashed line."""
import ast
import collections
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path("pcg")
OUT = pathlib.Path("docs/diagrams")
COLORS = {
        "strings": "#e8e8e8",
        "core": "#d6e9c6",
        "calc": "#d9edf7",
        "presentation": "#fcf8e3",
        "ui": "#f2dede",
        "ui.tools": "#ebccd1"}
TITLES = {
        "strings": "strings (user-facing text)",
        "core": "core (data, rules, files; no Qt)",
        "calc": "calc (geometry and tube math; no Qt)",
        "presentation": "presentation (what to show as text; no Qt)",
        "ui": "ui (Qt windows, dialogs, drawing)",
        "ui.tools": "ui.tools (modes and tools)"}


# Drawn by hand: who creates and owns whom while the program runs, and who calls whom (not an import graph).
RUNTIME = """digraph G {
rankdir=TB; nodesep=0.35; ranksep=0.7; fontname="Helvetica";
node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#777777"];
edge [color="#555555", arrowsize=0.7, fontname="Helvetica", fontsize=9];

app [label="app.py", fillcolor="#f2dede"];
win [label="MainWindow\\n(the host: owns the Document, the view,\\nthe menus and the mode)", fillcolor="#f2dede"];
doc [label="Document (core)\\nthe data of the open file", fillcolor="#d6e9c6"];
view [label="GraphView\\npointer, wheel, keys", fillcolor="#f2dede"];
overlay [label="OverlayRenderer\\ndraws the Document", fillcolor="#f2dede"];
side [label="SidePanel\\nreadout, prompt, hint", fillcolor="#f2dede"];
menus [label="AppMenus", fillcolor="#f2dede"];
files [label="files.py\\nopen, save, import", fillcolor="#f2dede"];
drags [label="LabelDrag, OperatingDrag\\npress-and-hold, then drag", fillcolor="#ebccd1"];
mode [label="mode: EmptyMode or GraphMode\\n(replaced by set_mode)", fillcolor="#ebccd1"];
tools [label="AxisTool, LoadLineTool,\\nGridTool, VisibilityTool", fillcolor="#ebccd1"];
popups [label="dialogs, level_dialog,\\ngrid_panel, visibility_popup", fillcolor="#f2dede"];
pres [label="presentation\\ngraph_data, distortion_data,\\nidle_hint, visibility_items", fillcolor="#fcf8e3"];
calc [label="calc\\ntube_calc, swing_limits,\\ndistortion, geometry", fillcolor="#d9edf7"];

app -> win [label="creates"];
win -> doc [label="owns"];
win -> view [label="owns"];
win -> overlay [label="owns"];
win -> side [label="owns"];
win -> menus [label="owns"];
win -> files [label="calls"];
win -> drags [label="owns"];
win -> mode [label="owns"];
view -> win [label="clicked, dragged,\\nhovered, keys", style=dashed];
win -> mode [label="forwards them", style=dashed];
menus -> win [label="menu actions", style=dashed];
mode -> menus [label="MenuState, MenuEntry", style=dashed];
mode -> tools [label="owns"];
tools -> win [label="host.commit, redraw_overlays,\\nupdate_menus, status, prompt", style=dashed];
tools -> popups [label="ask"];
tools -> calc [label="geometry, math"];
tools -> doc [label="change"];
drags -> win [label="host", style=dashed];
win -> pres [label="what the panel shows"];
pres -> calc;
pres -> doc [label="reads"];
calc -> doc [label="reads"];
overlay -> doc [label="reads"];
}
"""


def module_names() -> dict[str, pathlib.Path]:
    found = {}
    for path in sorted(ROOT.rglob("*.py")):
        parts = list(path.relative_to(ROOT).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        if parts:
            found[".".join(parts)] = path

    return found


def layer_of(name: str) -> str:
    parts = name.split(".")
    if parts[0] == "ui" and len(parts) > 2 and parts[1] == "tools":
        return "ui.tools"

    return parts[0]


def is_type_checking(node: ast.AST) -> bool:
    return isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test)


def find_imports(name: str, path: pathlib.Path, known: set[str]) -> dict[str, bool]:
    """The modules `name` imports: module -> True if every import of it is for type checking only."""
    package = name.split(".")[:-1] if path.name != "__init__.py" else name.split(".")
    found: dict[str, bool] = {}

    def visit(node: ast.AST, typing_only: bool) -> None:
        for child in ast.iter_child_nodes(node):
            inside = typing_only or is_type_checking(child)
            if isinstance(child, ast.ImportFrom) and child.level:
                base = package[:len(package) - (child.level - 1)]
                target = base + (child.module.split(".") if child.module else [])
                named = [".".join(target + [alias.name]) for alias in child.names]
                options = [option for option in named if option in known]  # (from . import some_module)
                if not options and ".".join(target) in known:
                    options = [".".join(target)]  # (from .some_module import something)
                for option in options:
                    if option != name:
                        found[option] = found.get(option, True) and inside
            visit(child, inside)

    visit(ast.parse(path.read_text()), False)

    return found


def short(name: str) -> str:
    return name.split(".")[-1]


def node_text(name: str, lines: dict[str, int]) -> str:
    return f'"{name}" [label="{short(name)}\\n{lines[name]}", fillcolor="{COLORS[layer_of(name)]}"];'


def cluster(layer: str, members: list[str], lines: dict[str, int]) -> list[str]:
    out = [f'subgraph "cluster_{layer}" {{', f'label="{TITLES[layer]}"; style="rounded,filled"; fillcolor="white";']
    out += [node_text(name, lines) for name in members]
    out.append("}")

    return out


def wrap(body: list[str], rankdir: str = "TB") -> str:
    head = [
            "digraph G {",
            f'rankdir={rankdir}; compound=true; nodesep=0.25; ranksep=0.6; fontname="Helvetica";',
            'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#777777"];',
            'edge [color="#555555", arrowsize=0.7];']

    return "\n".join(head + body + ["}"])


def edge_line(a: str, b: str, typing_only: bool) -> str:
    style = ' [style=dashed, color="#999999"]' if typing_only else ""

    return f'"{a}" -> "{b}"{style};'


def main() -> None:
    modules = module_names()
    known = set(modules)
    lines = {name: len(path.read_text().splitlines()) for name, path in modules.items()}
    imports = {name: find_imports(name, path, known) for name, path in modules.items()}
    members: dict[str, list[str]] = collections.defaultdict(list)
    for name, path in modules.items():
        if path.name != "__init__.py":
            members[layer_of(name)].append(name)

    def layer_target(target: str) -> str:
        return target  # a package __init__ stands for itself

    # 1. The layers: how many modules import across each border
    counts: collections.Counter[tuple[str, str]] = collections.Counter()
    for name, found in imports.items():
        for target in found:
            if layer_of(name) != layer_of(target):
                counts[(layer_of(name), layer_of(target))] += 1
    body = []
    for layer in COLORS:
        count = len(members[layer])
        body.append(f'"{layer}" [label="{TITLES[layer]}\\n{count} modules", fillcolor="{COLORS[layer]}", '
                    f'width=3.2, height=0.7];')
    for (a, b), count in sorted(counts.items()):
        if b == "strings":
            style = ' [color="#aaaaaa", style=dotted]'
        else:
            style = f' [label="{count}", fontsize=9]'
        body.append(f'"{a}" -> "{b}"{style};')
    body.append("{rank=same; ui; }")
    (OUT / "layers.dot").write_text(wrap(body))

    # 2. One diagram per layer, with its own imports
    for layer in ("core", "calc", "presentation"):
        names = sorted(members[layer])
        body = cluster(layer, names, lines)
        outside: set[str] = set()
        for name in names:
            for target, typing_only in sorted(imports[name].items()):
                if layer_of(target) == layer:
                    body.append(edge_line(name, target, typing_only))
                elif layer_of(target) != "strings":
                    outside.add(target)
                    body.append(edge_line(name, target, typing_only))
        for target in sorted(outside):
            body.append(node_text(target, lines) if target in lines else f'"{target}" [label="{target}"];')
        (OUT / f"{layer}.dot").write_text(wrap(body))

    # 3. The ui: its modules and the tools, with the imports between them (style, which nearly all import, is left out)
    ui_names = sorted(members["ui"])
    tool_names = sorted(members["ui.tools"])
    body = cluster("ui", ui_names, lines) + cluster("ui.tools", tool_names, lines)
    for name in ui_names + tool_names:
        for target, typing_only in sorted(imports[name].items()):
            if layer_of(target) in ("ui", "ui.tools") and target in lines and target != "ui.style":
                body.append(edge_line(name, target, typing_only))
    (OUT / "ui.dot").write_text(wrap(body, rankdir="LR"))

    # 4. What the ui takes from the lower layers (module to module, core left as one box per module used)
    uses = [
            (name, target, typing_only)
            for name in ui_names + tool_names
            for target, typing_only in sorted(imports[name].items())
            if layer_of(target) in ("calc", "presentation") and target in lines]
    body = cluster("ui", [n for n in ui_names if any(u[0] == n for u in uses)], lines)
    body += cluster("ui.tools", [n for n in tool_names if any(u[0] == n for u in uses)], lines)
    lower = {target for _, target, _ in uses}
    body += [edge_line(*use) for use in uses]
    for layer in ("calc", "presentation"):
        body += cluster(layer, [t for t in sorted(lower) if layer_of(t) == layer], lines)
    (OUT / "ui_uses.dot").write_text(wrap(body, rankdir="LR"))

    (OUT / "runtime.dot").write_text(RUNTIME)

    if shutil.which("dot"):
        for dot_file in sorted(OUT.glob("*.dot")):
            subprocess.run(["dot", "-Tsvg", str(dot_file), "-o", str(dot_file.with_suffix(".svg"))], check=True)


if __name__ == "__main__":
    main()
