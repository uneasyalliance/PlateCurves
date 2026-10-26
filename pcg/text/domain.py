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

# ---- Menu bar
MENU_LOAD_LINE = "&Load Line"
