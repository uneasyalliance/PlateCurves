#
#  file_validation.py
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

"""Checking the structure of a loaded template / .pcg file. No Qt."""
import math
from collections.abc import Sequence
from typing import TypeGuard

from .. import strings as STR
from .aliases import JsonDict
from .axis_calibration import AXIS_FIELDS, AXIS_VISIBLE_FIELDS, AxisCalibration
from .display import Background, LabeledElementVisibility
from .graph_type import GraphType
from .electrical_limits import ELECTRICAL_LIMITS, ElectricalLimit
from .filekinds import SAVED_KINDS, FileKind
from .grid_rules import plate_order_problem
from .load_line_model import VISIBLE_FIELDS, LoadLine
from .signal_level import level_problem
from .tangent_line import AcTangentLine

LOAD_LINE_FIELDS = {"resistor": ("kind", "ra_kohm", "b_plus_V"), "current": ("kind", "current_mA")}
# These keys of a load line are checked on their own
LOAD_LINE_OPTIONAL = (
        "operating_point_plate_V",
        "rk_kohm",
        "label",
        "grid_tangents",
        "ac_load_line",
        *VISIBLE_FIELDS)
AC_TANGENT_FIELDS = ("grid_tangents", "grid_tangents_visible", "grid_labels_visible")  # (also of the AC load line)
LOAD_LINE_WHERE = "load_line"
AC_LOAD_WHERE = STR.FILE_AC_LOAD_LINE
GRID_TANGENT_FIELDS = ("grid_V", "plate_V", "slope_mA_per_V")
PLACEMENT_FIELDS = (
        "dx_px",
        "dy_px",
        "background",
        "border")


def _is_number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_finite_number(v: object) -> TypeGuard[int | float]:  # (RI#8: a TypeGuard, so callers need no isinstance)
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False

    try:
        return math.isfinite(v)

    except OverflowError:  # an integer too large for a float
        return False


def _field_problems(
        label: str,
        obj: JsonDict,
        fields: Sequence[str],
        numeric: Sequence[str],
        optional: Sequence[str] = ()) -> list[str]:
    """Problems with the keys of `obj` (a dict): missing ones, ones not in `fields` or `optional`,
    and ones in `numeric` that are not finite numbers. (The `optional` keys may be left out.)"""
    problems = []
    missing = [k for k in fields if k not in obj]
    extra = [k for k in obj if k not in fields and k not in optional]
    bad = [k for k in numeric if k in obj and not _is_finite_number(obj[k])]  # RI#1: Infinity and NaN are not numbers
    if missing:
        problems.append(STR.FILE_MISSING_DATA.format(label=label, items=", ".join(missing)))
    if extra:
        problems.append(STR.FILE_UNEXPECTED_DATA.format(label=label, items=", ".join(extra)))
    if bad:
        problems.append(STR.FILE_NOT_NUMBERS.format(label=label, items=", ".join(bad)))
    return problems


def _wrong_format(data: JsonDict, kind: FileKind) -> list[str] | None:
    """A one-item list of problems if the file is not of this kind, else None."""
    fmt = data.get("format")
    if fmt == kind.format:
        return None

    other = next((k for k in SAVED_KINDS if k.format == fmt), None)
    if other is not None:
        return [STR.FILE_WRONG_KIND.format(
                other=other.description,
                kind=kind.name,
                fmt=fmt,
                expected=kind.format)]

    return [STR.FILE_WRONG_FORMAT.format(fmt=fmt, expected=kind.format)]


def _basic_problems(data: JsonDict, kind: FileKind) -> list[str]:
    """Problems with the required keys and the simple values."""
    required = kind.required_keys
    problems = []
    missing = [k for k in required if k not in data]
    if missing:
        problems.append(STR.FILE_MISSING_TOP.format(items=", ".join(missing)))
    # Other fields that aren't recognized are ignored, but a file must not contain the image
    # itself: it has to refer to the image by path and checksum.
    image_data = [k for k in data if "image" in k.lower() and k not in required]
    if image_data:
        problems.append(STR.FILE_IMAGE_DATA.format(items=", ".join(image_data)))

    if "image_path" in data and not (isinstance(data["image_path"], str) and data["image_path"]):
        problems.append(STR.FILE_IMAGE_PATH)
    if "image_sha256" in data and not isinstance(data["image_sha256"], str):
        problems.append(STR.FILE_IMAGE_SHA)
    if "graph_type" in data and data["graph_type"] not in [g.value for g in GraphType]:
        problems.append(STR.FILE_GRAPH_TYPE.format(allowed=", ".join(g.value for g in GraphType)))
    problems += _screen_grid_problems(data)
    onset = data.get("grid_current_V")
    if onset is not None and not (_is_finite_number(onset) and onset <= 0):
        problems.append(STR.FILE_GRID_CURRENT)
    if data.get("distortion_level") is not None and level_problem(data["distortion_level"]):
        problems.append(STR.FILE_DISTORTION_LEVEL)
    for limit in ELECTRICAL_LIMITS:
        problems += _limit_problems(limit, data.get(limit.file_key))
    return problems


def _screen_grid_problems(data: JsonDict) -> list[str]:
    """A pentode graph needs a positive screen grid voltage; a triode graph has none (null is read as none)."""
    kind = next((g for g in GraphType if g.value == data.get("graph_type")), None)
    if kind is None:  # (reported already)
        return []

    screen = data.get("screen_grid_V")
    if kind.has_screen_grid:
        if not (_is_finite_number(screen) and screen > 0):  # RI#8
            return [STR.FILE_SCREEN_GRID_NEEDED.format(kind=kind.title)]

    elif screen is not None:
        return [STR.FILE_SCREEN_GRID_NOT_ALLOWED.format(kind=kind.title)]

    return []


def _settings_problems(label: str, settings: object, optional: Sequence[str] = ()) -> list[str]:
    """Problems with a label's settings: offsets that are numbers and a known background. (`optional` are
    other keys the object may have.)"""
    if settings is None:
        return []

    if not isinstance(settings, dict):
        return [STR.FILE_NOT_OBJECT.format(label=label)]

    problems = _field_problems(
            label,
            settings,
            fields=(),
            numeric=("dx_px", "dy_px"),
            optional=PLACEMENT_FIELDS + tuple(optional))  # (RI#1: non-finite offsets are reported there)

    background = settings.get("background")
    if "background" in settings and background not in [b.value for b in Background]:
        problems.append(STR.FILE_UNKNOWN_BACKGROUND.format(label=label, value=background))
    if "border" in settings and not isinstance(settings["border"], bool):
        problems.append(STR.FILE_NOT_TRUE_FALSE.format(label=f"{label}: border"))

    return problems


def _load_line_label_problems(label: str, data: object) -> list[str]:
    """Problems with a label that is shown or hidden on its own: its settings and a true / false `visible`."""
    problems = _settings_problems(label, data, optional=("visible",))
    if isinstance(data, dict) and "visible" in data and not isinstance(data["visible"], bool):
        problems.append(STR.FILE_NOT_TRUE_FALSE.format(label=f"{label}: visible"))
    return problems


def _free_labels_problems(items: object) -> list[str]:
    """Problems with the user's own labels (the optional `labels` list): text, a position and their settings each."""
    if items is None:
        return []

    if not isinstance(items, list):
        return [STR.FILE_LABELS_LIST]

    problems: list[str] = []
    for index, item in enumerate(items):
        name = STR.FILE_LABEL_ITEM.format(index=index)
        if not isinstance(item, dict):
            problems.append(STR.FILE_LABEL_OBJECT.format(index=index))
            continue

        problems += _settings_problems(name, item, optional=("text", "x_px", "y_px"))
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            problems.append(STR.FILE_LABEL_TEXT.format(index=index))
        if not (_is_finite_number(item.get("x_px")) and _is_finite_number(item.get("y_px"))):
            problems.append(STR.FILE_LABEL_POSITION.format(index=index))
    return problems


def _limit_problems(limit: ElectricalLimit, defined: object) -> list[str]:
    """Problems with the saved form of a limit (null = not defined)."""
    label = limit.file_key
    if defined is None:
        return []

    if not isinstance(defined, dict):
        return [STR.FILE_NOT_OBJECT_OR_NULL.format(label=label)]

    problems = _field_problems(
            label,
            defined,
            fields=(limit.value_key,),
            numeric=(limit.value_key,),
            optional=("visibility", "label"))
    value = defined.get(limit.value_key)
    if _is_finite_number(value) and value <= 0:  # RI#2: a limit is above zero
        problems.append(STR.FILE_LIMIT_POSITIVE.format(label=label, key=limit.value_key))
    return problems + _labeled_element_problems(label, defined)


def _labeled_element_problems(label: str, data: JsonDict) -> list[str]:
    """Problems with the `visibility` and `label` of an element that has them (a limit, the AC load line)."""
    problems = []
    visibility = data.get("visibility")
    if "visibility" in data and visibility not in [v.value for v in LabeledElementVisibility]:
        problems.append(STR.FILE_UNKNOWN_VISIBILITY.format(label=label, value=visibility))
    return problems + _settings_problems(f"{label} label", data.get("label"))


def _ac_load_problems(load_line: JsonDict) -> list[str]:
    """What is wrong with the optional AC load line: its load, the cathode bypass, how it is shown, and that it has an
    operating point to go through (a line with a cathode resistor calculates its own)."""
    ac = load_line.get("ac_load_line")
    if ac is None:
        return []

    label = STR.FILE_AC_LOAD_LINE
    if not isinstance(ac, dict):
        return [STR.FILE_NOT_OBJECT_OR_NULL.format(label=label)]

    load = ac.get("rl_kohm")  # (absent or null: no load)
    problems = _field_problems(
            label,
            {key: value for key, value in ac.items() if key != "rl_kohm" or load is not None},
            fields=(),
            numeric=("rl_kohm",),
            optional=("rl_kohm", "rk_bypassed", "visibility", "label", *AC_TANGENT_FIELDS))
    if load is not None and _is_number(load) and not (_is_finite_number(load) and load > 0):
        problems.append(STR.FILE_AC_RL_POSITIVE)
    if load is None and load_line.get("kind") == "current":
        problems.append(STR.FILE_AC_NO_LOAD_CURRENT)
    if "rk_bypassed" in ac and not isinstance(ac["rk_bypassed"], bool):
        problems.append(STR.FILE_NOT_TRUE_FALSE.format(label=STR.FILE_AC_LOAD_FIELD.format(key="rk_bypassed")))
    problems += _labeled_element_problems(label, ac)
    for key in ("grid_tangents_visible", "grid_labels_visible"):
        if key in ac and not isinstance(ac[key], bool):
            problems.append(STR.FILE_NOT_TRUE_FALSE.format(label=STR.FILE_AC_LOAD_FIELD.format(key=key)))
    problems += _tangent_list_problems(ac, where=AC_LOAD_WHERE)
    if load_line.get("operating_point_plate_V") is None and not _is_number(load_line.get("rk_kohm")):
        problems.append(STR.FILE_AC_NEEDS_OPERATING)
    return problems


def _axes_problems(axes: object) -> list[str]:
    if axes is None:
        return [STR.FILE_NO_AXES]  # a template or load line graph is useless without them

    if not isinstance(axes, dict):
        return [STR.FILE_NOT_OBJECT.format(label="axes")]

    problems = _field_problems(
            "axes",
            axes,
            fields=AXIS_FIELDS,
            numeric=AXIS_FIELDS,
            optional=(*AXIS_VISIBLE_FIELDS, "x_title", "y_title"))
    for key in AXIS_VISIBLE_FIELDS:
        if key in axes and not isinstance(axes[key], bool):
            problems.append(STR.FILE_NOT_TRUE_FALSE.format(label=STR.FILE_AXES_FIELD.format(key=key)))
    problems += _settings_problems("axes x_title", axes.get("x_title"))
    problems += _settings_problems("axes y_title", axes.get("y_title"))
    return problems


def _load_line_problems(load_line: object) -> list[str]:
    if load_line is None:
        return []

    if not isinstance(load_line, dict):
        return [STR.FILE_NOT_OBJECT_OR_NULL.format(label="load_line")]

    line_kind = load_line.get("kind")
    if not isinstance(line_kind, str) or line_kind not in LOAD_LINE_FIELDS:
        return [STR.FILE_LOAD_LINE_KIND.format(kind=line_kind)]

    fields = LOAD_LINE_FIELDS[line_kind]
    problems = _field_problems(
            "load_line",
            {k: v for k, v in load_line.items() if k not in LOAD_LINE_OPTIONAL},
            fields=fields,
            numeric=fields[1:])
    problems += _load_line_label_problems("load_line label", load_line.get("label"))
    if line_kind == "resistor" and _is_number(load_line.get("ra_kohm")) and load_line["ra_kohm"] <= 0:
        problems.append(STR.FILE_RA_POSITIVE)
    problems += _rk_problems(load_line, line_kind)
    operating = load_line.get("operating_point_plate_V")
    if operating is not None and not _is_finite_number(operating):
        problems.append(STR.FILE_OPERATING_TYPE)
    if operating is not None and _is_number(load_line.get("rk_kohm")):
        problems.append(STR.FILE_OPERATING_WITH_RK)
    problems += _grid_tangents_problems(load_line)
    problems += _ac_load_problems(load_line)
    if not problems and operating is not None:
        if not LoadLine.from_dict(load_line).spans(float(operating)):
            problems.append(STR.FILE_OPERATING_OFF)

    if not problems and load_line.get("grid_tangents"):
        line = LoadLine.from_dict(load_line)
        if not all(line.spans(tangent.plate_V) for tangent in line.grid_tangents):
            problems.append(STR.FILE_TANGENT_OFF.format(where=LOAD_LINE_WHERE))

        order = plate_order_problem(line.grid_tangents)  # (grid voltages out of order are allowed: see grid_rules)
        if order is not None:
            problems.append(STR.FILE_TANGENT_ORDER.format(where=LOAD_LINE_WHERE, order=order))

    if not problems and isinstance(load_line.get("ac_load_line"), dict) and load_line["ac_load_line"].get(
            "grid_tangents"):
        problems += _ac_tangent_relation_problems(load_line)
    return problems


def _ac_tangent_relation_problems(load_line: JsonDict) -> list[str]:
    """The AC load line's tangents (well formed): on the AC line, and in order. (An AC load line without an operating
    point is reported elsewhere.)"""
    line = LoadLine.from_dict(load_line)
    ac = line.ac_load
    if ac is None or line.operating_V() is None:
        return []

    problems = []
    on_line = AcTangentLine(line)
    if not all(on_line.spans(tangent.plate_V) for tangent in ac.grid_tangents):
        problems.append(STR.FILE_TANGENT_OFF.format(where=AC_LOAD_WHERE))

    order = plate_order_problem(ac.grid_tangents)
    if order is not None:
        problems.append(STR.FILE_TANGENT_ORDER.format(where=AC_LOAD_WHERE, order=order))
    return problems


def _rk_problems(load_line: JsonDict, line_kind: str) -> list[str]:
    """What is wrong with the optional cathode resistor."""
    rk = load_line.get("rk_kohm")
    if rk is None:  # (absent or null: no cathode resistor)
        return []

    if line_kind != "resistor":
        return [STR.FILE_RK_RESISTOR_ONLY]

    if not _is_finite_number(rk) or rk <= 0:
        return [STR.FILE_RK_POSITIVE]

    return []


def _grid_tangents_problems(load_line: JsonDict) -> list[str]:
    """What is wrong with the shapes of grid_tangents and the true / false settings (not with the values' relations)."""
    problems = []
    for key in VISIBLE_FIELDS:
        if key in load_line and not isinstance(load_line[key], bool):
            problems.append(STR.FILE_NOT_TRUE_FALSE.format(label=STR.FILE_LOAD_LINE_FIELD.format(key=key)))
    return problems + _tangent_list_problems(load_line, where=LOAD_LINE_WHERE)


def _tangent_list_problems(owner: JsonDict, where: str) -> list[str]:
    """What is wrong with the shape of the `grid_tangents` list of `owner` (the load line or its AC load line, called
    `where` in the messages)."""
    points = owner.get("grid_tangents")
    if points is None:
        return []

    if not isinstance(points, list):
        return [STR.FILE_TANGENTS_LIST.format(where=where)]

    problems = []
    for index, point in enumerate(points):
        if not isinstance(point, dict):
            problems.append(STR.FILE_TANGENT_OBJECT.format(where=where, index=index))
            continue

        problems += _field_problems(
                STR.FILE_TANGENT_AT.format(where=where, index=index),
                point,
                fields=GRID_TANGENT_FIELDS,
                numeric=GRID_TANGENT_FIELDS)  # (RI#1: non-finite values are reported there)

    return problems


def _off_graph_problems(axes: JsonDict, load_line: JsonDict) -> list[str]:
    """A problem if the load line has no useful part inside the plot rectangle (both must already be well formed)."""
    try:
        calibration = AxisCalibration.from_dict(axes)
        calibration.validate()
    except ValueError:
        return []  # unusable axes are reported when the file is loaded

    if LoadLine.from_dict(load_line).is_visible(calibration):
        return []

    return [STR.FILE_LOAD_LINE_OFF_GRAPH]


def validate_document(data: object, kind: FileKind) -> list[str]:
    """Check the structure of a loaded template / .pcg file (kind is TEMPLATE_FILE or GRAPH_FILE; both hold the same).
    Returns a list of human-readable problems (empty if the file is well formed)."""
    if not isinstance(data, dict):
        return [STR.FILE_NOT_JSON_OBJECT]

    wrong = _wrong_format(data, kind)
    if wrong is not None:
        return wrong

    problems = _basic_problems(data, kind)
    axes = data.get("axes")
    problems += _axes_problems(axes)
    problems += _free_labels_problems(data.get("labels"))
    if data.get("load_line") is not None:
        problems += _load_line_problems(data["load_line"])
        if not problems and isinstance(axes, dict):
            problems += _off_graph_problems(axes, data["load_line"])
    return problems
