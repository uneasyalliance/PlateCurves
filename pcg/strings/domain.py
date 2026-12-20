#
#  domain.py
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

"""Wording specific to the application's subject: plate curves, axes, electrical limits, load lines, operating points,
grid voltage tangents. Any phrase with a domain term in it belongs here, even if most of it is generic; its generic
frame may be a template in `general.py`. Groups are labeled with comments.
Phrases are whole strings with {named} fields, never fragments to be glued together. The words and symbols that differ
by region are tokens ({anode}, {sym_anode_V}...: see `terms.py`) that are replaced at the end of this module."""

from decimal import Decimal as _Decimal
from math import floor as _floor
from math import isfinite as _isfinite
from math import log10 as _log10

from pcg.strings.general import U_EM_DASH as _U_EM_DASH
from pcg.strings.general import U_PLUS_MINUS as _U_PLUS_MINUS
from pcg.strings.general import U_TIMES as _U_TIMES
from pcg.strings.terms import resolve_module as _resolve_module

# ---- Unicode characters (named here, not written in the wording; the general ones are in general.py, imported above)
U_MICRO = "\u00b5"  # micro sign: the prefix of the units
U_OHM = "\u03a9"  # Greek capital letter omega: the unit of resistance

# ---- The application
APP_NAME = "Plate Curve Grapher"
APP_TITLE = "{app}{name}{suffix}"  # window title: program name, " - file name" with the em dash, " (modified)"
MENU_ABOUT = "About Plate Curve Grapher"
MENU_USING = "Using Plate Curve Grapher"  # Help menu, first item: the user guide
USING_UNREADABLE = "The help file could not be read:\n{path}\n\n{error}"
ABOUT_TEXT = (
        "Plate Curve Grapher {version}\n\n"
        "Allows drawing load-lines on a scan of printed {Anode} curves. "
        "Axes and grid voltage tangents may be marked by the user, allowing calculations to be performed.\n\n"
        "Copyright (C) John Fetkovich 2026\n\n"
        "Licensed under GPL version 3 or later.\n\n"
        "Uses Python and Qt using PySide6\n"
        "Claude code used for much of the code creation")
ABOUT_LINK_HTML = '<a href="#">{text}</a>'  # a link in the About box (the text is the visible words)
LICENSE_TITLE = "License"  # the title of the license window, and the link in the About box that opens it
LICENSE_UNREADABLE = "The license file could not be read:\n{path}\n\n{error}"

# ---- File kinds: the application's file types (their names, titles and nouns are in general.py)
KIND_TEMPLATE_FILTER = "Plate Graph Template (*.pcg_tmpl)"
KIND_GRAPH_FILTER = "Plate Curve Graph (*.pcg)"

# ---- Graph type (triode, pentode)
GRAPH_TYPE_DIALOG_TITLE = "Type of Graph"
GRAPH_TYPE_DIALOG_NOTE = "What kind of graph does this image show?"
GRAPH_TYPE_TITLES = {
        "triode_plate_curves": "Triode {Anode} Curves",
        "pentode_plate_curves": "Pentode {Anode} Curves"}
SCREEN_GRID_PROMPT = "Screen Grid Voltage"

# ---- Status line
MSG_EMPTY = "File > Import graph image to begin, or File > Load graph template."
MSG_IMAGE_IMPORTED = "Image imported. Next: Graph > Define axes."

# ---- Instructions section when no tool is running: what can be done next, by what the graph already has
HINT_NO_FILE = "Open a graph, a graph template, or {anode} curve graph image"
HINT_NO_AXES = "Define graph axes"
HINT_AXES = "Draw a load line or define electrical limits"
HINT_AXES_LIMITED = "Draw a load line"  # (some limit is already defined)
HINT_LOAD_LINE = "Mark grid voltage tangents, or choose the operating point"
HINT_LOAD_LINE_RK_BAND = (
        "The operating point is somewhere on the highlighted part of the load line, and will be calculated when grid "
        "voltage tangents are marked on both sides of it.")
HINT_LOAD_LINE_RK_SMALL = "{sym_cathode_R} is too small for a negative grid voltage."
HINT_AC_TANGENTS = "Mark grid voltage tangents on the AC load line"
HINT_DISTORTION_LEVEL = "Set the distortion test level (Load Line > Distortion test level...) to estimate distortion"
HINT_LOAD_LINE_RK_DONE = ""  # (nothing to do next: the operating point is shown)

# ---- The two load lines: the kind is the parameter of the texts that exist for each
LINE_KIND_DC = "DC"
LINE_KIND_AC = "AC"
LINE_DC = f"{LINE_KIND_DC} load line"
LINE_AC = f"{LINE_KIND_AC} load line"
LINE_MSG_REMOVED = "{line} removed."

# ---- Load Line menu and right-click menu: the load line
MENU_LOAD_LINE = "&Load Line"
MENU_DRAW_LOAD_LINE = "Draw DC Load Line"
MENU_DRAW_RESISTOR = "Resistor Loaded"
MENU_DRAW_RESISTOR_RK = "Resistor Loaded (specify cathode resistor)"
MENU_DRAW_CONSTANT_CURRENT = "Constant Current"
MENU_REMOVE_LINE = "Remove {line}"  # (the DC or the AC load line)

# ---- Load Line menu and right-click menu: the operating point
MENU_OPERATING_SELECT = "Select operating point"
MENU_OPERATING_EDIT = "Edit operating point..."
MENU_OPERATING_SET = "Set operating point"
MENU_OPERATING_BY_PARAMETERS = "Set operating point by parameters..."
MENU_OPERATING_MAX_SWING = "Set operating point for maximum swing"
MENU_OPERATING_REMOVE = "Remove operating point"
MENU_DISTORTION_LEVEL = "Distortion test level..."

# ---- Load Line menu and right-click menu: grid voltage tangents
MENU_GRID_MARK = "Mark {kind} grid voltage tangents..."
MENU_GRID_DONE = "Done marking grid voltage tangents"
MENU_GRID_CANCEL = "Cancel marking grid voltage tangents"
MENU_GRID_REMOVE_ALL = "Remove {kind} grid voltage tangents"
MENU_GRID_ADD = "Add {kind} grid voltage tangent here"
MENU_GRID_ADJUST = "Adjust this grid voltage tangent"
MENU_GRID_EDIT_VOLTAGE = "Edit grid voltage..."
MENU_GRID_REMOVE = "Remove this grid voltage tangent"

# ---- Units: the symbols, and a number written with one
UNIT_VOLT = "V"
UNIT_MILLIAMP = "mA"
UNIT_WATT = "W"
UNIT_OHM = U_OHM
UNIT_KILOHM = "k" + UNIT_OHM
UNIT_mA_PER_V = "mA/V"
UNIT_DECIBEL = "dB"
UNIT_PERCENT = "%"
# the units a value can be shown in instead (a number from 1 to 1000 in the best one), see `scaled`
UNIT_MICROVOLT = f"{U_MICRO}V"
UNIT_MILLIVOLT = "mV"
UNIT_KILOVOLT = "kV"
UNIT_NANOAMP = "nA"
UNIT_MICROAMP = f"{U_MICRO}A"
UNIT_AMP = "A"
UNIT_MICROWATT = f"{U_MICRO}W"
UNIT_MILLIWATT = "mW"
UNIT_KILOWATT = "kW"
UNIT_MEGOHM = "M" + UNIT_OHM
UNIT_MILLIOHM = "m" + UNIT_OHM
UNIT_NANOAMP_PER_V = "nA/V"
UNIT_MICROAMP_PER_V = f"{U_MICRO}A/V"
UNIT_AMP_PER_V = "A/V"
# For each unit a value may be given in: (steps of 1000 from that unit, the unit there), smallest first
_LADDERS = {
        UNIT_VOLT: (
                (-2, UNIT_MICROVOLT),
                (-1, UNIT_MILLIVOLT),
                (0, UNIT_VOLT),
                (1, UNIT_KILOVOLT)),
        UNIT_MILLIAMP: (
                (-2, UNIT_NANOAMP),
                (-1, UNIT_MICROAMP),
                (0, UNIT_MILLIAMP),
                (1, UNIT_AMP)),
        UNIT_WATT: (
                (-2, UNIT_MICROWATT),
                (-1, UNIT_MILLIWATT),
                (0, UNIT_WATT),
                (1, UNIT_KILOWATT)),
        UNIT_KILOHM: (
                (-2, UNIT_MILLIOHM),
                (-1, UNIT_OHM),
                (0, UNIT_KILOHM),
                (1, UNIT_MEGOHM)),
        UNIT_mA_PER_V: (
                (-2, UNIT_NANOAMP_PER_V),
                (-1, UNIT_MICROAMP_PER_V),
                (0, UNIT_mA_PER_V),
                (1, UNIT_AMP_PER_V))}
READOUT_BOTH_UNITS = "{given} ({scaled})"


def quantity(number: float | str, unit: str) -> str:
    """A number with its unit: "200 V". A number is written the short way (`:g`); text is used as it is."""
    return f"{number if isinstance(number, str) else format(number, 'g')} {unit}"


def volts(number: float) -> str:
    return scaled(number=number, unit=UNIT_VOLT)


def milliamps(number: float) -> str:
    return scaled(number=number, unit=UNIT_MILLIAMP)


def watts(number: float) -> str:
    return scaled(number=number, unit=UNIT_WATT)


def kilohms(number: float) -> str:
    return scaled(number=number, unit=UNIT_KILOHM)


def significant(number: float) -> str:
    """A calculated number with three significant figures, without an exponent: 62500, 0.0123, -32.5."""
    rounded = _Decimal(format(number, ".3g"))
    return "0" if rounded == 0 else format(rounded, "f")


def _ladder_step(rounded: float, unit: str) -> tuple[int, str]:
    """(steps of 1000 from `unit`, the unit there) that write the (rounded) number as 1 to 1000 of it, as far as the
    units go. A unit that has no ladder, and zero, stay as they are."""
    assert _isfinite(rounded)  # RI#36: the calculations give None, never infinity or NaN, where there is no value
    ladder = _LADDERS.get(unit)
    if ladder is None or rounded == 0:
        return 0, unit

    steps = max(ladder[0][0], min(ladder[-1][0], _floor(_log10(abs(rounded)) / 3)))
    return steps, dict(ladder)[steps]


def scaled(number: float, unit: str) -> str:
    """The way every electrical quantity is written: 3 significant figures, in the unit where the number is from 1 to
    1000: 0.375 kilohms is "375 ohm", 1500 kilohms "1.5 Mohm", 46.25 mA "46.3 mA". A unit without others (or
    zero) is as given."""
    rounded = float(format(number, ".3g"))
    steps, shown = _ladder_step(rounded=rounded, unit=unit)
    return quantity(number=significant(rounded / 1000 ** steps), unit=shown)


def given(number: float, unit: str) -> str:
    """A calculated number in the unit it was calculated in (3 significant figures): the operands of a formula."""
    return quantity(number=significant(number), unit=unit)


def both_units(number: float, unit: str) -> str:
    """A calculated number as in a formula's result: in the unit it was calculated in and, if another unit shows it
    better, that too: "0.375 kohm (375 ohm)"."""
    same = given(number=number, unit=unit)
    better = scaled(number=number, unit=unit)
    if better == same:
        return same

    return READOUT_BOTH_UNITS.format(given=same, scaled=better)


def gain(ratio: float) -> str:
    """A voltage gain as the amplification factor and in decibels on one line: "-32.5 (30.2 dB)" (the decibels are
    of the size of the gain; the minus sign says the stage inverts). A gain of 0 has no decibels."""
    if ratio == 0:
        return significant(ratio)

    return f"{significant(ratio)} ({significant(20 * _log10(abs(ratio)))} {UNIT_DECIBEL})"


def percent(fraction: float) -> str:
    """A part (0.0052 is 0.52 %) as a percentage with two significant figures, without an exponent: 0.52 %, 12 %."""
    rounded = _Decimal(format(100 * fraction, ".2g"))
    return quantity(number="0" if rounded == 0 else format(rounded, "f"), unit=UNIT_PERCENT)


def exact(number: float) -> str:
    """A number written to be entered back into a box without losing digits: 12.5, 250, 0.0123456789."""
    return format(number, ".15g")


def operand(number: float) -> str:
    """A calculated number that follows an operator in a formula with the numbers put in, in brackets if it is
    negative: "(-3)", "2.5". (One that starts the formula or a bracketed part is written as it is, `significant`.)"""
    text = significant(number)
    return f"({text})" if text.startswith("-") else text


def curves_between(first_grid_V: float, second_grid_V: float) -> str:
    """The grid voltages of the two curves an operating point is between: "-4 V, -6 V"."""
    return READOUT_CURVES_VALUE.format(first=volts(first_grid_V), second=volts(second_grid_V))


# ---- Axes: names
AXIS_POINT_ORIGIN = "origin"
AXIS_POINT_X = "X axis reference point"
AXIS_POINT_Y = "Y axis reference point"
AXIS_ORIGIN_TITLE = "Origin"

# ---- Axes: units shown as the axis titles and as popup labels
AXIS_X_UNITS = "{Anode} Volts"
AXIS_Y_UNITS = "{Anode} milliamps"

# ---- Axes: menus and popup titles
AXES_DEFINE = "Define axes"
AXES_EDIT = "Edit axes"
AXES_MENU = "Axes"
AXES_LINES = "Axis lines"
AXES_NUMBERS = "Axis numbers"
AXES_LABELS = "Axis labels"
AXIS_EDIT = "Edit {name}"
AXIS_SELECT_NEW = "Select new {name}"
AXIS_SELECT_NEW_TITLE = "Select new point"

# ---- Axes: prompts, messages and problems
AXES_LOCKED_TITLE = "Axes Locked"
AXES_LOCKED_BY_TANGENTS = (
        "The axes can't be changed while grid voltage tangents are defined.\n"
        "Remove the grid voltage tangents first (Load Line menu).")
AXES_PROMPT_ORIGIN = "Define axes (1/3): click the ORIGIN of the graph, where the X and Y axes cross.  Esc cancels."
AXES_PROMPT_X = (
        "Define axes (2/3): click a point ON THE X AXIS whose {Anode} Volts value you know "
        "(farther from the origin is more accurate).  Esc cancels.")
AXES_PROMPT_Y = (
        "Define axes (3/3): click a point ON THE Y AXIS whose {Anode} milliamps value you know "
        "(farther from the origin is more accurate). The point snaps to the guide line.  Esc cancels.")
AXIS_SELECT_NEW_PROMPT = "Select new {name}: click its new position.  Esc cancels.  {warning}"
AXIS_WARNING_ORIGIN = (
        "Adjusting the origin reference point will change the X and Y axis reference point, "
        "check for best fit to underlying graph and adjust those points as necessary.")
AXIS_WARNING_X = (
        "Adjusting the X axis reference point may change the Y axis reference point, "
        "check for best fit to underlying graph")
AXIS_WARNING_Y = (
        "Adjusting the Y axis reference point may change the X axis reference point, "
        "check for best fit to underlying graph")
AXIS_TOO_SHORT = "Axis too short, use the farthest available reference point for greatest accuracy"
AXIS_OFF_IMAGE = "That position would put an axis point off the image or make an axis too short."
AXIS_SAME_VALUE = "This point must have a different value from the origin."
AXIS_REFERENCE_SAME_VALUE = "A reference point must have a different value from the origin."
AXES_NOT_FINITE = "Axis calibration values must be finite numbers."
AXES_NOT_DISTINCT = "Axis calibration points must be distinct."
AXES_DEFINE_FAILED = "Could not define axes: {detail}"
AXES_MSG_DEFINED = "Axes defined and labels added."
AXES_MSG_CANCELLED = "Axis definition cancelled."
AXES_MSG_SELECT_CANCELLED = "Selecting cancelled."
AXIS_MSG_MOVED = "{name} moved.  {warning}"
AXIS_MSG_MOVED_VALUES = "{name} moved and its values changed.  {warning}"
AXIS_MSG_NOT_MOVED = "{name} not moved."
AXIS_MSG_VALUES_CHANGED = "{name} values changed."

# ---- Visibility popup
VISIBILITY_MENU = "Visibility..."
VISIBILITY_TITLE = "Visibility"
VIS_ALL = "All"
VIS_LIMITS = "Electrical limits"
VIS_LOAD_LINES = "Load lines"
VIS_LINE = "Line"
VIS_OPERATING = "Operating point"
VIS_GRID = "Grid voltage tangents"
VIS_TANGENTS = "Tangents"
VIS_INTERPOLATED = "Operating point tangent (interpolated)"
VIS_GRID_LABELS = "Grid voltage labels"

# ---- Electrical limits: names (the noun says what it looks like)
LIMIT_POWER_NAME = "max {anode} dissipation"
LIMIT_VOLTAGE_NAME = "max {anode} voltage"
LIMIT_CURRENT_NAME = "max {anode} current"
LIMIT_NOUN_CURVE = "curve"
LIMIT_NOUN_LINE = "line"
LIMIT_POWER_FIELD = "Max {anode} dissipation (watts):"
LIMIT_VOLTAGE_FIELD = "Max {anode} voltage ({unit}):"
LIMIT_CURRENT_FIELD = "Max {anode} current ({unit}):"
GRID_CURRENT_FIELD = "Grid current starts at ({unit}):"

# ---- Electrical limits: commands (menus and right-click menus)
LIMITS_EDIT = "Electrical limits..."
LIMIT_REMOVE = "Remove {name}"

# ---- Electrical limits: messages and problems
LIMIT_MSG_SET = "{description} set to {value}."
LIMIT_MSG_REMOVED = "{description} removed."
LIMITS_TITLE = "Set Electrical Limits"
LIMITS_NOTE = "Leave a box empty for no limit. The grid current box empty means {default}."
GRID_CURRENT_MSG_SET = "Grid current starts at {value}."
GRID_CURRENT_MSG_DEFAULT = "Grid current onset back to the default, {value}."
LIMIT_OFF_GRAPH = "would be completely off the graph (it covers {low} to {high})."
LIMIT_POWER_OFF_GRAPH = "would be completely off the graph."
LIMIT_OFF_GRAPH_ITEM = "{description} {problem}"
LIMIT_OFF_GRAPH_TITLE = "Off the Graph"
LIMIT_OFF_GRAPH_MESSAGE = (
        "{items}\n\n"
        "Nothing is drawn for a limit that is off the graph, but it is kept and shown in the readout.")
LIMIT_OFF_GRAPH_ANYWAY = "Set anyway"
LIMIT_OFF_GRAPH_BACK = "Back"


def limit_description(name: str, noun: str) -> str:
    """A limit as the status messages call it: "Max power curve"."""
    return f"{name} {noun}".capitalize()


# ---- Labels: names, commands, messages
LABEL_NAME_LINE = "{line} label"
LIMIT_LABEL = "{description} label"
LABEL_NAME_X_TITLE = "X axis title"
LABEL_NAME_Y_TITLE = "Y axis title"
LABEL_NAME_FREE = "Label"
LABEL_ADD = "Add label here..."
LABEL_EDIT_TEXT = "Edit label text..."
LABEL_REMOVE = "Remove label"
LABEL_TEXT_PROMPT = "Text of the label:"
LABEL_BACKGROUND = "Label background"
LABEL_BORDER = "Border"
LABELS_ALL_BACKGROUNDS = "Change all labels background"
BACKGROUND_OPAQUE = "Opaque"
BACKGROUND_TRANSLUCENT = "Translucent"
BACKGROUND_TRANSPARENT = "Transparent"


def background_name(value: str, capital: bool) -> str:
    """The name of a label background (`value` is Background.value: "opaque", "translucent" or "transparent"), as the
    menus write it ("Opaque") or the messages ("opaque")."""
    names = {
            "opaque": BACKGROUND_OPAQUE,
            "translucent": BACKGROUND_TRANSLUCENT,
            "transparent": BACKGROUND_TRANSPARENT}
    return names[value] if capital else names[value].lower()


# ---- Load line: drawing and removing
LOAD_LINE_RESISTOR_TITLE = "Resistor Loaded DC Load Line"
LOAD_LINE_RESISTOR_RA = "{sym_external_R} ({unit}):"
LOAD_LINE_RESISTOR_B_PLUS = "{sym_supply_V} voltage ({unit}):"
LOAD_LINE_RESISTOR_RK = "Cathode resistor {sym_cathode_R} ({unit}):"
LOAD_LINE_RK_TITLE = "DC Load Line with Cathode Resistor"
LOAD_LINE_RK_NOTE = "{sym_cathode_R} sets the grid bias. The operating point is found from the grid voltage tangents."
LOAD_LINE_RESISTOR_DRAWN = "DC load line drawn: {sym_external_R} = {ra}, {sym_supply_V} = {b_plus}."
LOAD_LINE_RESISTOR_RK_DRAWN = (
        "DC load line drawn: {sym_external_R} = {ra}, {sym_cathode_R} = {rk}, {sym_supply_V} = {b_plus}.")
LOAD_LINE_CONSTANT_TITLE = "Constant Current DC Load Line"
LOAD_LINE_CONSTANT_CURRENT = "Current ({unit}):"
LOAD_LINE_CONSTANT_DRAWN = "Constant current load line drawn at {current}."
LOAD_LINE_OFF_GRAPH = "No part of this load line is inside the graph."
LOAD_LINE_OFF_GRAPH_CURRENT = "The current must be inside the graph: greater than {low} and less than {high}."

# ---- Operating point
OPERATING_PICK_PROMPT = "Click to place the operating point on the load line. Esc cancels."
OPERATING_TOOLTIP = "Operating point:\n{reading}"
OPERATING_TOOLTIP_GRID = "\nGrid: {grid}"
OPERATING_MSG_SET = "Operating point set: {reading}."
OPERATING_MSG_MAX_SWING = "Operating point set for maximum swing: {reading}."
OPERATING_MSG_REMOVED = "Operating point removed."
OPERATING_MSG_NOT_CHANGED = "Operating point not changed."
OPERATING_PARAMS_TITLE = "Set Operating Point"
OPERATING_PARAMS_NOTE = "Change one of the boxes; the others follow (the grid voltage must be less than zero)."
OPERATING_PARAM_Rk = "Cathode resistor ({unit}):"
OPERATING_PARAM_Ib = "{Anode} current ({unit}):"
OPERATING_PARAM_RANGE = "{low} to {high}"
OPERATING_GRID_NEGATIVE = "The grid voltage of the operating point must be less than zero volts."
OPERATING_PARAM_OUTSIDE = "Outside the grid tangents. This line allows {range}."

# ---- The AC load line: menus, dialog, messages
MENU_AC_LOAD = "AC load line..."
MENU_OPERATING_LOCKED = "Operating point (locked by the AC load line)"
AC_LOAD_TITLE = "Set AC Load Line"
AC_LOAD_RL = "Load {sym_load_R} ({unit}):"
AC_LOAD_NOTE = (
        "The load in parallel with {sym_external_R} through the coupling capacitor, such as the next stage's grid "
        "leak.")
AC_LOAD_NOTE_NO_LOAD = "Select No load if nothing follows the stage."
AC_LOAD_NOTE_RK = "OK: {sym_cathode_R} is bypassed by a capacitor."
AC_LOAD_NO_LOAD = "No load"
AC_LOAD_UNBYPASSED = "{sym_cathode_R} not bypassed"
AC_LOAD_MSG_SET = "AC load line set: {sym_external_ac_R} = {rac}."

# ---- Grid voltage tangents: popup and prompts
GRID_POPUP_TITLE = "Grid Tangent"
GRID_VOLTAGE_FIELD = "Grid voltage ({unit}):"
GRID_REQUIREMENT = (
        "At least 2 grid voltage tangents with an operating point between them are required for load line "
        "calculations")
GRID_OPERATING_BETWEEN = "Operating point should be between 2 grid voltage tangents."
GRID_CONTINUE_ADDING = "Continue adding"
GRID_DONE_SELECTING = "Done selecting grid voltage tangents"

# ---- Grid voltage tangents: why the gauge can't be accepted
GRID_RIGHT_OF_LAST = "Pick to the right of the last grid voltage tangent."
GRID_TOO_CLOSE = "Too close to the next grid voltage tangent."
GRID_BETWEEN_NEIGHBOURS = "A grid voltage tangent can only be adjusted between its neighbours."
GRID_SAME_PLACE = "There is already a grid voltage tangent there."
# The warning before a gauge that was not adjusted is accepted
GRID_WARN_NOT_MOVED = "The line has not been moved to its place on the curve. Accept it anyway?"
GRID_WARN_NOT_TURNED = "The line has not been turned to be tangent to the curve. Accept it anyway?"
GRID_WARN_NEITHER = "The line has been neither moved nor turned to be tangent to the curve. Accept it anyway?"
GRID_ACCEPT_ANYWAY = "Accept anyway"
GRID_KEEP_ADJUSTING = "Keep adjusting"

# ---- Grid voltage tangents: the allowed grid voltages
GRID_RANGE_BETWEEN = "Must be between {above} and {below}."
GRID_RANGE_BELOW = "Must be less than {above}."
GRID_RANGE_ABOVE = "Must be greater than {below}."

# ---- Grid voltage tangents: out of order grid voltages (editing, saving, the hint)
GRID_ORDER_PLATE = "the {anode} voltages must increase"
GRID_ORDER_GRID = "the grid voltages must decrease as the {anode} voltages increase"
GRID_SAVE_TITLE = "Save With Tangents Out of Order"
GRID_UNORDERED = (
        "Grid voltages on the {lines} are not in order: they must decrease as the {anode} voltages increase. "
        "Calculations from the grid voltage tangents of the {lines} can't be done until this is put right.")
GRID_LINES_BOTH = "DC and AC load lines"  # ({lines} of GRID_UNORDERED when both lines are out of order)
GRID_SAVE_ANYWAY = "Save anyway"
GRID_SAVE_CANCEL = "Don't save"
GRID_EDIT_KEEP = "Keep it"
GRID_EDIT_AGAIN = "Edit again"

# ---- Grid voltage tangents: messages
GRID_MSG_REMOVED = "Grid voltage tangents removed."
GRID_MSG_CANCELLED = "Grid voltage tangent marking cancelled."
GRID_MSG_GAUGE_RESET = "The line is back at its first place."
GRID_MSG_TAKEN_BACK = "The last grid voltage tangent was taken back. Adjust it, or press Esc to reset the line."
GRID_CANCEL_DISCARD_MESSAGE = "Discard the grid voltage tangents marked in this session?"
GRID_CANCEL_DISCARD = "Discard"
GRID_KEEP_MARKING = "Keep marking"
GRID_HINT_DONE_PLACES = "Done will place this tangent."
GRID_HINT_DONE_SKIPS = "Done will skip this tangent."
GRID_HINT_DONE_NEEDS = "Done needs a tangent adjusted to a curve"
GRID_MSG_NEED_MORE = "Mark a grid voltage tangent, or cancel marking."
GRID_MSG_MARKED = "Grid voltage tangents marked: {count} points."
GRID_MSG_ADJUSTED = "Grid voltage tangent adjusted."
GRID_MSG_VOLTAGE_EDITED = "Grid voltage changed."
GRID_MSG_ADDED = "Grid voltage tangent added."
GRID_MSG_REMOVED_ONE = "Grid voltage tangent removed."

# ---- Grid voltage tangents: the control panel
GRID_PANEL_HELP_MARK = (
        "Make the line tangent to each grid curve, left to right. Done keeps the points once 1 or more are accepted. "
        "Cancel reverts. Esc steps back.")
GRID_PANEL_HELP_ADD = (
        "Move and turn the line to be tangent to the grid voltage curve, then accept and enter grid voltage.")
GRID_PANEL_HELP_ADJUST = (
        "Slide and turn the line to be tangent to the grid voltage curve, then accept. The grid voltage is kept.")
GRID_PANEL_NOTE_MARK = "Shift: 10 times as much.\nAccept: Enter or Accept. Done: {key} + Enter."
GRID_PANEL_REQUIREMENT = "Calculations need the operating point between 2 tangents."
GRID_PANEL_HINT = "{hint}\n{requirement}"
GRID_PANEL_NOTE = "Shift: 10 times as much.\nAccept: Enter or Accept."
GRID_PANEL_SLIDE = "Slide"
GRID_PANEL_TURN = "Turn"
GRID_PANEL_SLIDE_MOUSE = "click or drag"
GRID_PANEL_TURN_MOUSE = "hold Space, scroll"
GRID_PANEL_ROW_KEYS = "Keys"
GRID_PANEL_POINTS = "Points marked: {count}"

# ---- Data readout of the side panel: shared words
POINT_READING = "{volts},  {ma}"  # a point on the graph, and the operating point
READOUT_UNAVAILABLE = _U_EM_DASH
READOUT_YES = "Yes"
READOUT_NO = "No"

# ---- Data readout of the side panel: Graph type (a title, then its explanation; the next groups likewise).
# A calculated row's explanation is followed by its "numbers" version (the formula with the graph's values filled
# in, shown when they can all be calculated) and by the variants for other kinds of tube or load line
READOUT_Ec2 = "{sym_grid_V}2"
READOUT_INFO_Ec2 = "The screen grid voltage, as entered when the graph image was imported."

# ---- Data readout of the side panel: Electrical Limits
READOUT_HEADING_LIMITS = "Electrical Limits"

# (the title of a limit is its name)
READOUT_INFO_LIMIT = "The {name} you entered. It is marked on the graph as a {noun}."

# ---- Data readout of the side panel: DC Load Line
READOUT_HEADING_DC_LOAD_LINE = "DC Load Line"

READOUT_Ra = "{sym_external_R}"
READOUT_INFO_Ra = "The load resistor, as entered when the load line was drawn. It sets the slope of the load line."

READOUT_B_PLUS = "{sym_supply_V}"
READOUT_INFO_B_PLUS = (
        "The supply voltage, as entered when the load line was drawn: the {anode} voltage where the load line reaches "
        "zero {anode} current.")

READOUT_CONSTANT_CURRENT = "Constant current"
READOUT_INFO_CONSTANT_CURRENT = (
        "The {anode} current of the constant current load line, as entered when it was drawn. It is level: the same at "
        "every {anode} voltage.")

# (the line's own Rk: the title READOUT_Rk is under Small-Signal Values)
READOUT_INFO_Rk_LINE = (
        "The cathode resistor, as entered when the load line was drawn. It adds to {sym_external_R} in the slope of "
        "the load line, and sets the operating point: where the grid voltage is -{sym_anode_I} * {sym_cathode_R}, "
        "between the grid voltage tangents."
)

# ---- Data readout of the side panel: Operating Point
READOUT_HEADING_OPERATING = "Operating Point"

READOUT_Eb = "{sym_anode_V}"
READOUT_INFO_Eb = "The {anode} voltage of the operating point: where it was placed on the load line."

READOUT_Ib = "{sym_anode_I}"
READOUT_INFO_Ib = (
        "The {anode} current at the operating point: the load line's current at the {anode} voltage {sym_anode_V}.\n"
        "{sym_anode_I} = ({sym_supply_V} - {sym_anode_V}) / {sym_external_R}")
READOUT_INFO_Ib_NUMBERS = "{sym_anode_I} = ({b_plus} - {eb}) / {ra} = {ib}"
READOUT_INFO_Ib_RK = (
        "The {anode} current at the operating point: the load line's current at the {anode} voltage {sym_anode_V}.\n"
        "{sym_anode_I} = ({sym_supply_V} - {sym_anode_V}) / ({sym_external_R} + {sym_cathode_R})")
READOUT_INFO_Ib_RK_NUMBERS = "{sym_anode_I} = ({b_plus} - {eb}) / ({ra} + {rk}) = {ib}"
READOUT_INFO_Ib_CONSTANT = "The {anode} current of the constant current load line: the same at every {anode} voltage."

# ---- Data readout of the side panel: Small-Signal Values
READOUT_HEADING_SMALL_SIGNAL = "Small-Signal Values"

READOUT_INTERPOLATED = "Interpolated between:"
READOUT_INFO_INTERPOLATED = (
        "The two grid voltage tangents of the {line} on either side of the operating point. Only these two are used: "
        "the values below are interpolated between them and never extrapolated beyond them.")
READOUT_INFO_INTERPOLATED_AC = (
        " The DC load line has no grid voltage tangents with the operating point between them, so the AC load line's "
        "are used: the operating point is on both lines.")
READOUT_CURVES_VALUE = "{first}, {second}"

READOUT_Ec = "{sym_grid_V}"
READOUT_INFO_Ec = (
        "The grid bias at the operating point, found by interpolating along the load line between the two curves "
        "(1 and 2 are the curves, the one with the lower {anode} voltage first).\n"
        f"{{sym_grid_V}} = {{sym_grid_V}}1 + t {_U_TIMES} ({{sym_grid_V}}2 - {{sym_grid_V}}1)\n"
        "where:\n"
        "    t = ({sym_anode_V} - {sym_anode_V}1) / ({sym_anode_V}2 - {sym_anode_V}1)")
READOUT_INFO_Ec_NUMBERS = (
        f"{{sym_grid_V}} = {{ec_first}} + {{t}} {_U_TIMES} ({{ec_second}} - {{ec_first_after}}) = {{ec}}\n"
        "where:\n"
        "    t = ({eb} - {eb_first}) / ({eb_second} - {eb_first}) = {t}")

READOUT_Rk = "{sym_cathode_R}"
READOUT_INFO_Rk = (
        "The cathode resistor that gives this operating point with self-bias: the grid bias divided by the {anode} "
        "current. Not available without a negative grid bias and {a_anode} current.\n"
        "{sym_cathode_R} = -{sym_grid_V} / {sym_anode_I}")
READOUT_INFO_Rk_NUMBERS = "{sym_cathode_R} = -{ec_after} / {ib} = {rk}"

READOUT_rp = "{sym_internal_R}"
READOUT_INFO_rp = (
        "The {anode} resistance: the inverse of the slope of the {anode} curve at the operating point (the two "
        "tangents' slopes, interpolated).\n{sym_internal_R} = 1 / slope")
READOUT_INFO_rp_NUMBERS = "{sym_internal_R} = 1 / {slope} = {rp}"

READOUT_gm = "{sym_gm}"
READOUT_INFO_gm = (
        "The transconductance: the change in {anode} current for one volt of grid voltage, at the {anode} voltage of "
        "the operating point. Each tangent is extended to that {anode} voltage to give the current I of its curve "
        "there.\n"
        "{sym_gm} = (I1 - I2) / ({sym_grid_V}1 - {sym_grid_V}2)")
READOUT_INFO_gm_NUMBERS = "{sym_gm} = ({i_first} - {i_second_after}) / ({ec_first} - {ec_second_after}) = {gm}"

READOUT_mu = "{sym_mu}"
READOUT_INFO_mu = (
        "The amplification factor: the voltage gain the {device_name} alone could give, with no load resistance.\n"
        f"{{sym_mu}} = {{sym_gm}} {_U_TIMES} {{sym_internal_R}}")
READOUT_INFO_mu_NUMBERS = f"{{sym_mu}} = {{gm}} {_U_TIMES} {{rp}} = {{mu}}"

READOUT_Zout = "{sym_output_Z}"
READOUT_INFO_Zout = (
        "The output impedance of the stage: the {anode} resistance in parallel with the load resistor.\n"
        f"{{sym_output_Z}} = {{sym_internal_R}} {_U_TIMES} {{sym_external_R}} / "
        "({sym_internal_R} + {sym_external_R})")
READOUT_INFO_Zout_NUMBERS = f"{{sym_output_Z}} = {{rp}} {_U_TIMES} {{ra}} / ({{rp}} + {{ra}}) = {{zout}}"
READOUT_INFO_Zout_CONSTANT = (
        "The output impedance of the stage: with a constant current load it is the {anode} resistance alone.\n"
        "{sym_output_Z} = {sym_internal_R}")

READOUT_SMALL_SIGNAL_GAIN = "Small-signal gain"
READOUT_INFO_SMALL_SIGNAL_GAIN = (
        "The voltage gain for small signals around the operating point, unloaded: nothing is connected to the "
        "output but the load line's own resistor. It is per volt of {sym_grid_V}, the grid voltage measured from the "
        "cathode. A cathode resistor that is not bypassed makes the stage's input larger than {sym_grid_V} (see "
        "Maximum input, and the large-signal gain of the distortion estimate), so the gain from the input is smaller "
        "than this. The minus sign means the stage inverts.\n"
        f"A = -{{sym_gm}} {_U_TIMES} {{sym_output_Z}} (= -{{sym_mu}} {_U_TIMES} {{sym_external_R}} / "
        "({sym_internal_R} + {sym_external_R}))")
READOUT_INFO_SMALL_SIGNAL_GAIN_NUMBERS = f"A = -{{gm_after}} {_U_TIMES} {{zout}} = {{gain}}"
READOUT_INFO_SMALL_SIGNAL_GAIN_PENTODE = (
        "The voltage gain for small signals around the operating point, unloaded: nothing is connected to the "
        "output but the load line's own resistor. For a pentode the usual approximation, which takes the {anode} "
        "resistance as very large. It is per volt of {sym_grid_V}, the grid voltage measured from the cathode; a "
        "cathode resistor that is not bypassed makes the stage's input larger than that, so the gain from the input "
        "is smaller than this. The minus sign means the stage inverts.\n"
        f"A = -{{sym_gm}} {_U_TIMES} {{sym_external_R}}")
READOUT_INFO_SMALL_SIGNAL_GAIN_PENTODE_NUMBERS = f"A = -{{gm_after}} {_U_TIMES} {{ra}} = {{gain}}"

READOUT_SWING_GAIN = "Swing gain"
READOUT_INFO_SWING_GAIN = (
        "The voltage gain over the swing between the two curves, read from where the DC load line crosses each of "
        "them (the tangents' slopes are not used). It should be close to the small-signal gain; a large difference "
        "means a badly placed tangent or strongly curved characteristics.\n"
        "A = ({sym_anode_V}2 - {sym_anode_V}1) / ({sym_grid_V}2 - {sym_grid_V}1)")
READOUT_INFO_SWING_GAIN_AC = (
        "The voltage gain over the swing between the two curves, read from where the AC load line crosses each of "
        "them (the tangents' slopes are not used). These tangents are on that line, so it should be close to the "
        "loaded gain rather than the small-signal gain; a large difference means a badly placed tangent or strongly "
        "curved characteristics.\n"
        "A = ({sym_anode_V}2 - {sym_anode_V}1) / ({sym_grid_V}2 - {sym_grid_V}1)")
READOUT_INFO_SWING_GAIN_NUMBERS = "A = ({eb_second} - {eb_first}) / ({ec_second} - {ec_first_after}) = {gain}"
READOUT_INFO_SWING_GAIN_RK = (
        "The voltage gain over the swing between the two curves, read from where the {line} crosses each "
        "of them (the tangents' slopes are not used): the change of the output voltage over the change of the input "
        "voltage. The output is the {anode} voltage from ground, which is what the next stage receives: the {anode} "
        "voltage plus the voltage across the {sym_cathode_R} that is not bypassed. The input is the grid voltage "
        "plus that same voltage. A large difference from the gain it should be close to means a badly placed "
        "tangent or strongly curved characteristics.\n"
        "A = (output2 - output1) / (input2 - input1)\n"
        f"output = {{sym_anode_V}} + {{sym_cathode_R}} {_U_TIMES} {{sym_anode_I}}, "
        f"input = {{sym_grid_V}} + {{sym_cathode_R}} {_U_TIMES} {{sym_anode_I}}")
READOUT_INFO_SWING_GAIN_RK_NUMBERS = "A = ({out_second} - {out_first}) / ({in_second} - {in_first}) = {gain}"

# ---- Data readout of the side panel: AC Load Line
READOUT_HEADING_AC_LOAD = "AC Load Line"

READOUT_AC_RL = "{sym_load_R}"
READOUT_AC_NO_LOAD = "none"
READOUT_INFO_AC_RL = (
        "The load in parallel with {sym_external_R} through the coupling capacitor, as entered when the AC load "
        "line was set.")

READOUT_AC_RK = "{sym_cathode_R} bypassed"
READOUT_INFO_AC_NO_LOAD = (
        "No load was entered: nothing follows the stage, so the {anode} load for signals is {sym_external_R} alone "
        "(plus {sym_cathode_R} if it is "
        "not bypassed).")
READOUT_INFO_AC_RK = (
        "Whether the cathode resistor is bypassed by a capacitor, as entered. If it is not, it adds to "
        "{sym_external_ac_R} (and, in "
        "the gain, to the feedback).")

READOUT_AC_RAC = "AC load"
READOUT_INFO_AC_RAC = (
        "The AC resistance of the {anode} circuit ({sym_external_ac_R} in the formulas): the load the signal "
        "current sees. The AC load line goes through the operating point with the slope -1 / {sym_external_ac_R}.\n"
        "{sym_external_ac_R} = {formula}")
READOUT_INFO_AC_RAC_NUMBERS = "{sym_external_ac_R} = {numbers} = {rac}"
AC_FORMULA_PARALLEL = f"{{sym_external_R}} {_U_TIMES} {{sym_load_R}} / ({{sym_external_R}} + {{sym_load_R}})"
AC_FORMULA_PLUS_RK = " + {sym_cathode_R}"
AC_NUMBERS_PARALLEL = f"{{ra}} {_U_TIMES} {{rl}} / ({{ra}} + {{rl}})"
AC_NUMBERS_NO_LOAD = "{ra}"
AC_NUMBERS_LOAD = "{rl}"
AC_NUMBERS_PLUS_RK = " + {rk}"

READOUT_AC_ZERO_V = "{sym_anode_I} at {sym_anode_V} = 0"
READOUT_INFO_AC_ZERO_V = (
        "The {anode} current where the AC load line reaches zero {anode} voltage: the bottom of the swing.\n"
        "{sym_anode_I}({sym_anode_V} = 0) = {sym_anode_I} + {sym_anode_V} / {sym_external_ac_R}")
READOUT_INFO_AC_ZERO_V_NUMBERS = "{sym_anode_I}({sym_anode_V} = 0) = {ib} + {eb} / {rac} = {current}"

READOUT_AC_PEAK = "Peak swing"
READOUT_AC_PEAK_VALUE = f"{_U_PLUS_MINUS}{{volts}} ({_U_PLUS_MINUS}{{ma}})"
READOUT_INFO_AC_PEAK = (
        "The largest symmetric swing of the output voltage (the {anode} voltage from ground) before the current is "
        "cut off or the {anode} voltage reaches zero, and the {anode} current swing that goes with it. An upper "
        "bound: the knee of the curves and grid current limit the swing sooner. With a cathode resistor that is "
        "not bypassed the resistor takes its part of the swing.\n"
        f"peak = min({{sym_anode_V}}, {{sym_anode_I}} {_U_TIMES} {{sym_external_ac_R}}), and peak / "
        "{sym_external_ac_R} in current")
READOUT_INFO_AC_PEAK_NUMBERS = (
        f"peak = min({{eb}}, {{ib}} {_U_TIMES} {{rac}}) = {{peak}}, {{peak}} / {{rac}} = {{peak_ma}}")
READOUT_INFO_AC_PEAK_RK_NUMBERS = (
        f"{{peak_eb}} from the cathode = min({{eb}}, {{ib}} {_U_TIMES} {{rac}}), "
        f"{{peak_eb}} / {{rac}} = {{peak_ma}}; output = {{peak_ma}} {_U_TIMES} ({{rac}} - {{rk}}) = {{peak}}")

READOUT_AC_GAIN = "Loaded gain"
READOUT_INFO_AC_GAIN = (
        "The small-signal gain with the AC load: the {anode} sees R = {sym_external_R} in parallel with {sym_load_R}, "
        "in place of {sym_external_R} alone. Only available when the unloaded gain is.\n"
        f"A = -{{sym_gm}} {_U_TIMES} ({{sym_internal_R}} in parallel with R)")
READOUT_INFO_AC_GAIN_NUMBERS = f"A = -{{gm}} {_U_TIMES} ({{rp}} in parallel with {{r}}) = {{gain}}"
READOUT_INFO_AC_GAIN_CURRENT = (
        "The small-signal gain with the AC load: a constant current load line has no {sym_external_R}, so the "
        "{anode} sees R = {sym_load_R} alone. Only available when the unloaded gain is.\n"
        f"A = -{{sym_gm}} {_U_TIMES} ({{sym_internal_R}} in parallel with R)")
READOUT_INFO_AC_GAIN_UNBYPASSED = (
        "The small-signal gain with the AC load and an {sym_cathode_R} that is not bypassed: the {anode} sees R = "
        "{sym_external_R} in parallel "
        "with {sym_load_R}, and {sym_cathode_R} feeds back. Only available when the unloaded gain is.\n"
        f"A = -{{sym_mu}} {_U_TIMES} R / ({{sym_internal_R}} + R + ({{sym_mu}} + 1) {_U_TIMES} {{sym_cathode_R}})")
READOUT_INFO_AC_GAIN_UNBYPASSED_NUMBERS = (
        f"A = -{{mu}} {_U_TIMES} {{r}} / ({{rp}} + {{r}} + ({{mu}} + 1) {_U_TIMES} {{rk}}) = {{gain}}")
READOUT_INFO_AC_GAIN_PENTODE = (
        "The small-signal gain with the AC load, for a pentode the usual approximation (the {anode} resistance taken "
        "as "
        "very large): the {anode} sees R = {sym_external_R} in parallel with {sym_load_R}.\n"
        f"A = -{{sym_gm}} {_U_TIMES} R")
READOUT_INFO_AC_GAIN_PENTODE_NUMBERS = f"A = -{{gm}} {_U_TIMES} {{r}} = {{gain}}"
READOUT_INFO_AC_GAIN_PENTODE_CURRENT = (
        "The small-signal gain with the AC load, for a pentode the usual approximation (the {anode} resistance taken "
        "as very large): a constant current load line has no {sym_external_R}, so the {anode} sees "
        "R = {sym_load_R} alone.\n"
        f"A = -{{sym_gm}} {_U_TIMES} R")
READOUT_INFO_AC_GAIN_PENTODE_UNBYPASSED = (
        "The small-signal gain with the AC load, for a pentode the usual approximation (the {anode} resistance taken "
        "as "
        "very large), and an {sym_cathode_R} that is not bypassed: the {anode} sees R = {sym_external_R} in "
        "parallel with {sym_load_R}, and {sym_cathode_R} feeds back.\n"
        f"A = -{{sym_gm}} {_U_TIMES} R / (1 + {{sym_gm}} {_U_TIMES} {{sym_cathode_R}})")
READOUT_INFO_AC_GAIN_PENTODE_UNBYPASSED_NUMBERS = (
        f"A = -{{gm}} {_U_TIMES} {{r}} / (1 + {{gm}} {_U_TIMES} {{rk}}) = {{gain}}")

# ---- Data readout of the side panel: Swing Limits (how far the plate and input voltages can swing)
READOUT_HEADING_SWING = "Swing Limits"
READOUT_SWING_UP = "Swing up"
READOUT_SWING_DOWN = "Swing down"
READOUT_SWING_MAX = "Maximum swing"
READOUT_SWING_INPUT = "Maximum input"
READOUT_SWING_LIMITED_BY = "Limited by"
READOUT_SWING_VALUE = "{peak} pk ({rms} rms)"
READOUT_LIMIT_CUTOFF = "cutoff"
READOUT_LIMIT_GRID_CURRENT = "grid current"
READOUT_LIMIT_TANGENTS = "grid tangents"
READOUT_INFO_SWING_UP = (
        "How far the output voltage can rise from the operating point, along the load line, before the {anode} "
        "current is cut off. The output voltage is the {anode} voltage from ground, which is what the next stage "
        "receives: with a cathode resistor that is not bypassed the swing is a little less than that of the {anode} "
        "voltage, measured from the cathode. If the marked grid voltage tangents end before that, they set the limit "
        "(see Limited by).\n"
        "Swing up = {sym_anode_V}(limit) - {sym_anode_V}, in the output voltage")
READOUT_INFO_SWING_UP_NUMBERS = "Swing up = {limit} - {eb} = {up}"
READOUT_INFO_SWING_DOWN = (
        "How far the output voltage (the {anode} voltage from ground) can fall from the operating point before the "
        "grid voltage rises to where grid current starts. If the marked grid voltage tangents end before that, they "
        "set the limit (see Limited by).\n"
        "Swing down = {sym_anode_V} - {sym_anode_V}(limit), in the output voltage")
READOUT_INFO_SWING_DOWN_NUMBERS = "Swing down = {eb} - {limit} = {down}"
READOUT_INFO_SWING_MAX = (
        "The largest symmetric swing of the output voltage, the {anode} voltage from ground (what the next stage "
        "receives): the smaller of the swing up and the swing down. "
        "Shown as the peak, and in brackets the RMS value of a sine wave with that peak.\n"
        "peak = min(swing up, swing down), rms = peak / 1.414")
READOUT_INFO_SWING_MAX_NUMBERS = "peak = min({up}, {down}) = {peak}, rms = {peak} / 1.414 = {rms}"
READOUT_INFO_SWING_INPUT = (
        "The largest symmetric swing of the input voltage: the smaller of how far it can fall (while the {anode} "
        "voltage rises to its limit) and how far it can rise (while the {anode} voltage falls to its limit). "
        "The input voltage is the grid voltage plus, for a cathode resistor that is not bypassed, the voltage across "
        "it.\n"
        "peak = min(fall, rise), rms = peak / 1.414")
READOUT_INFO_SWING_INPUT_NUMBERS = "peak = min({fall}, {rise}) = {peak}, rms = {peak} / 1.414 = {rms}"
READOUT_INFO_LIMITED_CUTOFF = (
        "The swing up is the smaller: the {anode} current is cut off (it reaches zero) before the grid voltage reaches "
        "{onset}, where grid current starts.")
READOUT_INFO_LIMITED_GRID_CURRENT = (
        "The swing down is the smaller: the grid voltage reaches {onset}, where grid current starts, before the "
        "{anode} current is cut off.")
READOUT_INFO_LIMITED_TANGENTS_UP = (
        "The swing up is the smaller, and it ends where the marked grid voltage tangents end, before cutoff, so more "
        "swing may be possible. Mark a tangent where the load line is near zero current to find out.")
READOUT_INFO_LIMITED_TANGENTS_DOWN = (
        "The swing down is the smaller, and it ends where the marked grid voltage tangents end, before the grid "
        "voltage reaches {onset} where grid current starts, so more swing may be possible. Mark a tangent for a grid "
        "voltage nearer that to find out.")
READOUT_GRID_CURRENT = "Grid current starts"
READOUT_INFO_GRID_CURRENT = (
        "The grid voltage where grid current starts, as entered with the electrical limits (the datasheet value). "
        "The swing down stops there.")

# ---- Distortion test level (the popup, the status messages)
DIST_TITLE = "Distortion test level"
DIST_NOTE = "Enter the test level in any one box. The others are calculated from it."
DIST_SIDE_INPUT = "Input"
DIST_SIDE_OUTPUT = "Output"
DIST_KIND_PEAK = "Peak"
DIST_KIND_RMS = "RMS"
DIST_ROW_LABEL = "{kind} ({unit}):"
DIST_REMOVE_BUTTON = "Remove level"
DIST_TOO_LARGE_WARNING = (
        "Beyond the swing limits (the largest level is {input} at the input and {output} at the output). It can be "
        "set; the distortion is not estimated for it.")
DIST_MSG_SET = "Distortion test level set: {level}."
DIST_MSG_REMOVED = "Distortion test level removed."
DIST_LEVEL_TEXT = "{side} {value}"

# ---- Data readout of the side panel: Distortion (an estimate for a sine wave at the test level)
READOUT_HEADING_DISTORTION = "Distortion"
READOUT_DIST_LEVEL = "Test level"
READOUT_DIST_TOO_LARGE = "beyond the swing limits"
READOUT_DIST_INPUT = "Input level"
READOUT_DIST_OUTPUT = "Output level"
READOUT_DIST_GAIN = "Large-signal gain"
READOUT_DIST_H2 = "2nd harmonic"
READOUT_DIST_H3 = "3rd harmonic"
READOUT_DIST_H4 = "4th harmonic"
READOUT_DIST_THD = "THD"
READOUT_INFO_DIST_SOURCE_SET = "This is the level that was set: {level} (Load Line > Distortion test level...)."
READOUT_INFO_DIST_INPUT = (
        "The peak of the sine wave at the input that the distortion is estimated for, and in brackets its RMS value. "
        "The input voltage is the grid voltage plus, for a cathode resistor that is not bypassed, the voltage across "
        "it.\n{source}")
READOUT_INFO_DIST_OUTPUT = (
        "The peak of the fundamental (the wanted sine wave) at the output, the {anode} voltage, and in brackets its "
        "RMS value. It comes from the curve fitted through the grid voltage tangents.\n{source}")
READOUT_INFO_DIST_GAIN = (
        "The gain at this level: the peak of the fundamental at the output over the peak at the input (a minus sign: "
        "the stage inverts). It changes as the signal uses more of the curve. The input is the stage's input, which "
        "includes the voltage across a cathode resistor that is not bypassed: with such a resistor this gain stays "
        "below the small-signal gain however small the level; without one a small level brings the two together.\n"
        "A = output / input")
READOUT_INFO_DIST_GAIN_NUMBERS = "A = {output} / {input} = {gain}"
READOUT_INFO_DIST_HARMONIC = (
        "The {name} at the output as a part of the fundamental, estimated from a polynomial of degree "
        "{degree} fitted through the {points} grid voltage tangents (two significant figures: it is an estimate).")
READOUT_INFO_DIST_MORE = " More tangents (up to {most}) show more harmonics."
READOUT_DIST_RMS_VALUE = "{rms} rms ({peak} pk)"
READOUT_INFO_DIST_HARMONIC_NUMBERS = "H{number} = {amplitude} / {fundamental} = {part}"
READOUT_INFO_DIST_THD = (
        "The total harmonic distortion: all the harmonics shown together as a part of the fundamental (the square root "
        "of the sum of their squares). Harmonics that need more tangents to estimate are not included.\n"
        "THD = sqrt(H2^2 + H3^2 + ...)")
READOUT_INFO_DIST_TOO_LARGE = (
        "The test level ({level}) is more than the swing limits allow: the largest is {input} at the input and "
        "{output} at the output. The signal would be clipped, so there is no estimate. Load Line > Distortion test "
        "level... sets a smaller one.")

# ---- Warnings: a setting outside a limit is allowed; the red text at the right of the status bar says so, and the
# readout row it is about is red (its explanation says more)
WARN_PAST_ONSET = "Operating point is past the grid current onset ({onset})"
WARN_OUTSIDE_TANGENTS = "Operating point is outside the grid voltage tangents"
WARN_LEVEL_TOO_LARGE = "Test level beyond the swing limits, no distortion estimate"
WARN_MORE = "{first} (+{count} more)"
READOUT_INFO_WARN_PAST_ONSET = (
        "Warning: the operating point is past the onset of grid current ({onset}), so the grid already draws current "
        "here. The swing limits and the distortion estimate don't cover grid current: the swing is zero and there is "
        "no distortion estimate. A point further right on the load line (a more negative grid voltage), or the "
        "datasheet's onset (Graph > Electrical limits...), changes this.")

# ---- Tags drawn on the graph
AC_LOAD_TAG = "{sym_external_ac_R} = {rac}"
LOAD_LINE_TAG_RESISTOR = "{sym_external_R} = {ra}"
LOAD_LINE_TAG_RK = "{sym_external_R} = {ra}\n{sym_cathode_R} = {rk}"
LOAD_LINE_TAG_CURRENT = "{sym_anode_I} = {current}"
LIMIT_TAG_POWER = "{watts} max"
LIMIT_TAG_VOLTAGE = "{volts} max"
LIMIT_TAG_CURRENT = "{ma} max"

# ---- File problems: shown when a file can't be used (the names in them are the file's own keys): the file itself
FILE_NOT_JSON_OBJECT = "the file does not contain a JSON object"
FILE_WRONG_FORMAT = "wrong file format: format is {fmt!r}, expected {expected!r}"
FILE_WRONG_KIND = (
        "this is {other} file, but a {kind} file was expected (format is {fmt!r}, expected {expected!r})")
FILE_MISSING_TOP = "missing data: {items}"
FILE_MISSING_DATA = "{label}: missing data: {items}"
FILE_UNEXPECTED_DATA = "{label}: unexpected data: {items}"
FILE_NOT_NUMBERS = "{label}: these values must be finite numbers: {items}"
FILE_IMAGE_DATA = "contains image data ({items}); the image must be referred to by image_path and image_sha256 instead"
FILE_IMAGE_PATH = "image_path must be a non-empty text value"
FILE_IMAGE_SHA = "image_sha256 must be a text value"
FILE_NOT_OBJECT = "{label} must be an object"
FILE_NOT_OBJECT_OR_NULL = "{label} must be an object or null"
FILE_NOT_TRUE_FALSE = "{label} must be true or false"
FILE_UNKNOWN_VISIBILITY = "{label}: unknown visibility {value!r}"
FILE_GRAPH_TYPE = "graph_type must be one of: {allowed}"
FILE_SCREEN_GRID_NEEDED = "screen_grid_V must be a positive number for {kind}"
FILE_SCREEN_GRID_NOT_ALLOWED = "screen_grid_V is not allowed for {kind}"
FILE_GRID_CURRENT = "grid_current_V must be a number, zero or below"
FILE_DISTORTION_LEVEL = (
        "distortion_level must have a side (input or output), a kind (peak or rms) and a value greater than zero")

# ---- File problems: the axes
FILE_NO_AXES = "the file has no axis definitions"
FILE_AXES_FIELD = "axes: {key}"

# ---- File problems: the labels
FILE_LABEL_ITEM = "labels[{index}]"
FILE_LABELS_LIST = "labels must be a list"
FILE_LABEL_OBJECT = "labels[{index}] must be an object"
FILE_LABEL_TEXT = "labels[{index}]: text must be a non-empty text value"
FILE_LABEL_POSITION = "labels[{index}]: x and y must be finite numbers"
FILE_UNKNOWN_BACKGROUND = "{label}: unknown background {value!r}"

# ---- File problems: the load line
FILE_LOAD_LINE_FIELD = "load_line: {key}"
FILE_LOAD_LINE_KIND = "load_line: unknown kind {kind!r} (expected 'resistor' or 'current')"
FILE_LIMIT_POSITIVE = "{label}: {key} must be greater than zero"  # (RI#2)
FILE_RA_POSITIVE = "load_line: ra_kohm must be greater than zero"
FILE_OPERATING_TYPE = "load_line: operating_point_plate_V must be a number or null"
FILE_OPERATING_WITH_RK = "load_line: operating_point_plate_V does not belong with a cathode resistor (it is calculated)"
FILE_OPERATING_OFF = "load_line: the operating point is not on the load line"
FILE_RK_RESISTOR_ONLY = "load_line: rk_kohm only belongs to a resistor load line"
FILE_RK_POSITIVE = "load_line: rk_kohm must be a number greater than zero"
FILE_LOAD_LINE_OFF_GRAPH = "load_line: the load line is completely off the graph"

# ---- File problems: the AC load line
FILE_AC_LOAD_LINE = "load_line ac_load_line"
FILE_AC_LOAD_FIELD = "load_line ac_load_line: {key}"
FILE_AC_RL_POSITIVE = "load_line ac_load_line: rl_kohm must be a number greater than zero"
FILE_AC_NO_LOAD_CURRENT = "load_line ac_load_line: a constant current load line needs rl_kohm (it can't have no load)"
FILE_AC_NEEDS_OPERATING = "load_line ac_load_line: needs an operating point"

# ---- File problems: the grid voltage tangents
FILE_TANGENT_AT = "{where} grid_tangents[{index}]"
FILE_TANGENTS_LIST = "{where}: grid_tangents must be a list"
FILE_TANGENT_OBJECT = "{where}: grid_tangents[{index}] must be an object"
FILE_TANGENT_OFF = "{where}: a grid voltage tangent is not on the load line"
FILE_TANGENT_ORDER = "{where}: grid_tangents: {order}"

_resolve_module(globals())
