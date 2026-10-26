"""Checking the structure of a loaded template / .pcg file. No Qt."""
import math
from collections.abc import Sequence

from . import text
from .aliases import JsonDict
from .axis_calibration import AXIS_FIELDS, AxisCalibration
from .display import Background, Visibility
from .electrical_limits import ELECTRICAL_LIMITS, ElectricalLimit
from .filekinds import SAVED_KINDS, FileKind
from .grid_rules import order_problem
from .load_line_model import LoadLine

LOAD_LINE_FIELDS = {"resistor": ("kind", "ra_kohm", "b_plus_v"), "current": ("kind", "current_ma")}
# These keys of a load line are checked on their own
LOAD_LINE_OPTIONAL = (
        "operating_point_plate_V",
        "label",
        "grid_tangents",
        "grid_labels_shown")
GRID_TANGENT_FIELDS = ("grid_V", "plate_V", "slope_mA_per_V")
PLACEMENT_FIELDS = ("dx", "dy", "background")


def _is_number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_finite_number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _field_problems(
        label: str,
        obj: JsonDict,
        fields: Sequence[str],
        numeric: Sequence[str],
        optional: Sequence[str] = ()) -> list[str]:
    """Problems with the keys of `obj` (a dict): missing ones, ones not in `fields` or `optional`,
    and ones in `numeric` that are not numbers. (The `optional` keys may be left out.)"""
    problems = []
    missing = [k for k in fields if k not in obj]
    extra = [k for k in obj if k not in fields and k not in optional]
    bad = [k for k in numeric if k in obj and not _is_number(obj[k])]
    if missing:
        problems.append(text.FILE_MISSING_DATA.format(label=label, items=", ".join(missing)))
    if extra:
        problems.append(text.FILE_UNEXPECTED_DATA.format(label=label, items=", ".join(extra)))
    if bad:
        problems.append(text.FILE_NOT_NUMBERS.format(label=label, items=", ".join(bad)))
    return problems


def _wrong_format(data: JsonDict, kind: FileKind) -> list[str] | None:
    """A one-item list of problems if the file is not of this kind, else None."""
    fmt = data.get("format")
    if fmt == kind.format:
        return None

    other = next((k for k in SAVED_KINDS if k.format == fmt), None)
    if other is not None:
        return [
                text.FILE_WRONG_KIND.format(
                        other=other.description,
                        kind=kind.name,
                        fmt=fmt,
                        expected=kind.format)]

    return [text.FILE_WRONG_FORMAT.format(fmt=fmt, expected=kind.format)]


def _basic_problems(data: JsonDict, kind: FileKind) -> list[str]:
    """Problems with the required keys and the simple values."""
    required = kind.required_keys
    problems = []
    missing = [k for k in required if k not in data]
    if missing:
        problems.append(text.FILE_MISSING_TOP.format(items=", ".join(missing)))
    # Other fields that aren't recognized are ignored, but a file must not contain the image
    # itself: it has to refer to the image by path and checksum.
    image_data = [k for k in data if "image" in k.lower() and k not in required]
    if image_data:
        problems.append(text.FILE_IMAGE_DATA.format(items=", ".join(image_data)))

    if "image_path" in data and not (isinstance(data["image_path"], str) and data["image_path"]):
        problems.append(text.FILE_IMAGE_PATH)
    if "image_sha256" in data and not isinstance(data["image_sha256"], str):
        problems.append(text.FILE_IMAGE_SHA)
    for limit in ELECTRICAL_LIMITS:
        problems += _limit_problems(limit, data.get(limit.file_key))
    if kind.has_load_line:
        template_path = data.get("template_path")
        if template_path is not None and not isinstance(template_path, str):
            problems.append(text.FILE_TEMPLATE_PATH)
    return problems


def _placement_problems(label: str, placement: object, optional: Sequence[str] = ()) -> list[str]:
    """Problems with a label's placement: offsets that are numbers and a known background. (`optional` are
    other keys the object may have.)"""
    if placement is None:
        return []

    if not isinstance(placement, dict):
        return [text.FILE_NOT_OBJECT.format(label=label)]

    problems = _field_problems(
            label,
            placement,
            fields=(),
            numeric=("dx", "dy"),
            optional=PLACEMENT_FIELDS + tuple(optional))
    if any(_is_number(placement.get(k)) and not math.isfinite(placement[k]) for k in ("dx", "dy")):
        problems.append(text.FILE_DX_DY.format(label=label))
    background = placement.get("background")
    if "background" in placement and background not in [b.value for b in Background]:
        problems.append(text.FILE_UNKNOWN_BACKGROUND.format(label=label, value=background))
    return problems


def _label_display_problems(label: str, display: object) -> list[str]:
    """Problems with a label that is shown or hidden on its own: its placement and a true / false `shown`."""
    problems = _placement_problems(label, display, optional=("shown",))
    if isinstance(display, dict) and "shown" in display and not isinstance(display["shown"], bool):
        problems.append(text.FILE_NOT_TRUE_FALSE.format(label=f"{label}: shown"))
    return problems


def _limit_problems(limit: ElectricalLimit, defined: object) -> list[str]:
    """Problems with the saved form of a limit (null = not defined)."""
    label = limit.file_key
    if defined is None:
        return []

    if not isinstance(defined, dict):
        return [text.FILE_NOT_OBJECT_OR_NULL.format(label=label)]

    problems = _field_problems(
            label,
            defined,
            fields=(limit.value_key,),
            numeric=(limit.value_key,),
            optional=("visibility", "label"))
    visibility = defined.get("visibility")
    if "visibility" in defined and visibility not in [v.value for v in Visibility]:
        problems.append(text.FILE_UNKNOWN_VISIBILITY.format(label=label, value=visibility))
    return problems + _placement_problems(f"{label} label", defined.get("label"))


def _axes_problems(axes: object) -> list[str]:
    if axes is None:
        return [text.FILE_NO_AXES]  # a template or load line graph is useless without them

    if not isinstance(axes, dict):
        return [text.FILE_NOT_OBJECT.format(label="axes")]

    problems = _field_problems(
            "axes",
            axes,
            fields=AXIS_FIELDS,
            numeric=AXIS_FIELDS,
            optional=("visible", "x_title", "y_title"))
    if "visible" in axes and not isinstance(axes["visible"], bool):
        problems.append(text.FILE_NOT_TRUE_FALSE.format(label="axes: visible"))
    problems += _placement_problems("axes x_title", axes.get("x_title"))
    problems += _placement_problems("axes y_title", axes.get("y_title"))
    return problems


def _load_line_problems(load_line: object) -> list[str]:
    if load_line is None:
        return []

    if not isinstance(load_line, dict):
        return [text.FILE_NOT_OBJECT_OR_NULL.format(label="load_line")]

    line_kind = load_line.get("kind")
    if not isinstance(line_kind, str) or line_kind not in LOAD_LINE_FIELDS:
        return [text.FILE_LOAD_LINE_KIND.format(kind=line_kind)]

    fields = LOAD_LINE_FIELDS[line_kind]
    problems = _field_problems(
            "load_line",
            {k: v for k, v in load_line.items() if k not in LOAD_LINE_OPTIONAL},
            fields=fields,
            numeric=fields[1:])
    problems += _label_display_problems("load_line label", load_line.get("label"))
    if line_kind == "resistor" and _is_number(load_line.get("ra_kohm")) and load_line["ra_kohm"] <= 0:
        problems.append(text.FILE_RA_POSITIVE)
    operating = load_line.get("operating_point_plate_V")
    if operating is not None and not _is_finite_number(operating):
        problems.append(text.FILE_OPERATING_TYPE)
    problems += _grid_tangents_problems(load_line)
    if not problems and operating is not None:
        if not LoadLine.from_dict(load_line).spans(float(operating)):
            problems.append(text.FILE_OPERATING_OFF)

    if not problems and load_line.get("grid_tangents"):
        line = LoadLine.from_dict(load_line)
        if not all(line.spans(tangent.plate_V) for tangent in line.grid_tangents):
            problems.append(text.FILE_TANGENT_OFF)

        order = order_problem(line.grid_tangents)
        if order is not None:
            problems.append(text.FILE_TANGENT_ORDER.format(order=order))

    return problems


def _grid_tangents_problems(load_line: JsonDict) -> list[str]:
    """What is wrong with the shapes of grid_tangents and grid_labels_shown (not with the values' relations)."""
    problems = []
    if "grid_labels_shown" in load_line and not isinstance(load_line["grid_labels_shown"], bool):
        problems.append(text.FILE_NOT_TRUE_FALSE.format(label="load_line: grid_labels_shown"))
    points = load_line.get("grid_tangents")
    if points is None:
        return problems

    if not isinstance(points, list):
        return [*problems, text.FILE_TANGENTS_LIST]

    for index, point in enumerate(points):
        if not isinstance(point, dict):
            problems.append(text.FILE_TANGENT_OBJECT.format(index=index))
            continue

        problems += _field_problems(
                f"load_line grid_tangents[{index}]",
                point,
                fields=GRID_TANGENT_FIELDS,
                numeric=GRID_TANGENT_FIELDS)
        infinite = [k for k in GRID_TANGENT_FIELDS if _is_number(point.get(k)) and not _is_finite_number(point[k])]
        if infinite:
            problems.append(text.FILE_TANGENT_FINITE.format(index=index, items=", ".join(infinite)))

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

    return [text.FILE_LOAD_LINE_OFF_GRAPH]


def validate_document(data: object, kind: FileKind) -> list[str]:
    """Check the structure of a loaded template / .pcg file (kind is TEMPLATE_FILE or GRAPH_FILE).
    Returns a list of human-readable problems (empty if the file is well formed)."""
    if not isinstance(data, dict):
        return [text.FILE_NOT_JSON_OBJECT]

    wrong = _wrong_format(data, kind)
    if wrong is not None:
        return wrong

    problems = _basic_problems(data, kind)
    if kind.has_load_line:
        problems += _label_display_problems("data_label", data.get("data_label"))
    axes = data.get("axes")
    problems += _axes_problems(axes)
    if kind.has_load_line and data.get("load_line") is not None:
        problems += _load_line_problems(data["load_line"])
        if not problems and isinstance(axes, dict):
            problems += _off_graph_problems(axes, data["load_line"])
    return problems
