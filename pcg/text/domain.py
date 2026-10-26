"""Wording specific to the application's subject: plate curves, axes, electrical limits, load lines, operating points,
grid tangents. Any phrase with a domain term in it belongs here, even if most of it is generic; its generic frame may
be a template in `general.py`. Groups are labeled with comments; what fits no group goes under "Other" at the end.
Phrases are whole strings with {named} fields, never fragments to be glued together."""

# ---- The application
APP_NAME = "Plate Curve Grapher"
APP_TITLE = "{app}{name}{suffix}"  # window title: program name, " — file name", " (modified)"
MENU_ABOUT = "About Plate Curve Grapher"
ABOUT_TEXT = (
        "Plate Curve Grapher {version}\n\n"
        "Calibrate the axes of an image of an electronic device's plate characteristic "
        "graph, overlay a maximum power dissipation curve, draw DC load lines, and save "
        "the result as a re-usable template or a load line graph.\n\n"
        "Written by Claude, an AI assistant made by Anthropic, using Python and PySide6.")

# ---- Saving a template before drawing a load line
SAVE_TEMPLATE_TITLE = "Save template?"
SAVE_TEMPLATE_ASK = "{name} has been modified.\nSave as template before drawing load line?"

# ---- File kinds: templates and load line graphs
KIND_TEMPLATE_FILTER = "Plate Graph Template (*.pcg_tmpl)"
KIND_GRAPH_DESCRIPTION = "a load line graph"
KIND_GRAPH_FILTER = "Plate Curve Graph (*.pcg)"
KIND_GRAPH_OPEN = "Open load line graph"
KIND_GRAPH_SAVE = "Save Load Line Graph"

# ---- Status line
MSG_EMPTY = "File > Import graph image to begin, or File > Load graph template."
MSG_IMAGE_IMPORTED = "Image imported. Next: Graph > Define axes."

# ---- Load Line menu and right-click menu: the load line
MENU_LOAD_LINE = "&Load Line"
MENU_DRAW_LOAD_LINE = "Draw DC Load Line"
MENU_DRAW_RESISTOR = "Resistor Loaded"
MENU_DRAW_CONSTANT_CURRENT = "Constant Current"
MENU_DELETE_LOAD_LINE = "Delete DC load line"
MENU_LOAD_LINE_LABEL = "Show load line label"

# ---- Load Line menu and right-click menu: the operating point
MENU_OPERATING_SELECT = "Select operating point"
MENU_OPERATING_SET = "Set operating point"
MENU_OPERATING_BY_CURRENT = "Set operating point by current..."
MENU_OPERATING_REMOVE = "Remove operating point"

# ---- Load Line menu and right-click menu: grid tangents
MENU_GRID_MARK = "Mark grid tangents..."
MENU_GRID_DONE = "Done marking grid tangents"
MENU_GRID_CANCEL = "Cancel marking grid tangents"
MENU_GRID_LABELS = "Show grid tangent labels"
MENU_GRID_REMOVE_ALL = "Remove grid tangents"
MENU_GRID_ADD = "Add grid tangent here"
MENU_GRID_MOVE = "Move this grid tangent"
MENU_GRID_REMOVE = "Remove this grid tangent"
