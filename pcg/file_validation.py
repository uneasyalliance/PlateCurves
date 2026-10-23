"""Checking the structure of a loaded template / .pcg file. No Qt."""
from collections.abc import Sequence

from .aliases import JsonDict
from .axis_calibration import AXIS_FIELDS, AxisCalibration
from .electrical_limits import ELECTRICAL_LIMITS
from .filekinds import SAVED_KINDS, FileKind
from .load_line_model import LoadLine

LOAD_LINE_FIELDS = {"resistor": ("kind", "ra_kohm", "b_plus_v"), "current": ("kind", "current_ma")}
BIAS_POINT_FIELDS = ("plate_V", "plate_mA")


def _is_number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _field_problems(
        label: str,
        obj: JsonDict,
        fields: Sequence[str],
        numeric: Sequence[str]) -> list[str]:
    """Problems with the keys of `obj` (a dict): missing ones, ones not in `fields`, and ones in
    `numeric` that are not numbers."""
    problems = []
    missing = [k for k in fields if k not in obj]
    extra = [k for k in obj if k not in fields]
    bad = [k for k in numeric if k in obj and not _is_number(obj[k])]
    if missing:
        problems.append(f"{label}: missing data: " + ", ".join(missing))
    if extra:
        problems.append(f"{label}: unexpected data: " + ", ".join(extra))
    if bad:
        problems.append(f"{label}: these values must be numbers: " + ", ".join(bad))
    return problems


def _wrong_format(data: JsonDict, kind: FileKind) -> list[str] | None:
    """A one-item list of problems if the file is not of this kind, else None."""
    fmt = data.get("format")
    if fmt == kind.format:
        return None

    other = next((k for k in SAVED_KINDS if k.format == fmt), None)
    if other is not None:
        return [f"this is {other.description} file, but a {kind.key} file was expected "
                f"(format is {fmt!r}, expected {kind.format!r})"]

    return [f"wrong file format: format is {fmt!r}, expected {kind.format!r}"]


def _basic_problems(data: JsonDict, kind: FileKind) -> list[str]:
    """Problems with the required keys and the simple values."""
    required = kind.required_keys
    problems = []
    missing = [k for k in required if k not in data]
    if missing:
        problems.append("missing data: " + ", ".join(missing))
    # Other fields that aren't recognized are ignored, but a file must not contain the image
    # itself: it has to refer to the image by path and checksum.
    image_data = [k for k in data if "image" in k.lower() and k not in required]
    if image_data:
        problems.append(
                "contains image data (" + ", ".join(
                        image_data) + "); the image must be referred to "
                        "by image_path and image_sha256 instead")

    if "image_path" in data and not (isinstance(data["image_path"], str) and data["image_path"]):
        problems.append("image_path must be a non-empty text value")
    if "image_sha256" in data and not isinstance(data["image_sha256"], str):
        problems.append("image_sha256 must be a text value")
    for key in ["axes_visible"] + [limit.file_visible_key for limit in ELECTRICAL_LIMITS]:
        if key in data and not isinstance(data[key], bool):
            problems.append(f"{key} must be true or false")
    for limit in ELECTRICAL_LIMITS:
        value = data.get(limit.file_value_key)
        if value is not None and not _is_number(value):
            problems.append(f"{limit.file_value_key} must be a number or null")
    if kind.has_load_line:
        template_path = data.get("template_path")
        if template_path is not None and not isinstance(template_path, str):
            problems.append("template_path must be a text value or null")
    return problems


def _axes_problems(axes: object) -> list[str]:
    if axes is None:
        return ["the file has no axis definitions"]  # a template or load line graph is useless without them

    if not isinstance(axes, dict):
        return ["axes must be an object"]

    return _field_problems(
            "axes",
            axes,
            fields=AXIS_FIELDS,
            numeric=AXIS_FIELDS)


def _load_line_problems(load_line: object) -> list[str]:
    if load_line is None:
        return []

    if not isinstance(load_line, dict):
        return ["load_line must be an object or null"]

    line_kind = load_line.get("kind")
    if not isinstance(line_kind, str) or line_kind not in LOAD_LINE_FIELDS:
        return [f"load_line: unknown kind {line_kind!r} (expected 'resistor' or 'current')"]

    fields = LOAD_LINE_FIELDS[line_kind]
    problems = _field_problems(
            "load_line",
            {k: v for k, v in load_line.items() if k != "bias_point"},
            fields=fields,
            numeric=fields[1:])
    if line_kind == "resistor" and _is_number(load_line.get("ra_kohm")) and load_line["ra_kohm"] <= 0:
        problems.append("load_line: ra_kohm must be greater than zero")
    bias_point = load_line.get("bias_point")
    if bias_point is not None:
        problems += _bias_point_problems(bias_point)
    if not problems and bias_point is not None:
        line = LoadLine.from_dict(load_line)
        assert line.bias_point is not None
        if not line.contains(line.bias_point):
            problems.append("load_line: the bias point is not on the load line")
    return problems


def _bias_point_problems(bias_point: object) -> list[str]:
    if not isinstance(bias_point, dict):
        return ["load_line: bias_point must be an object or null"]

    return _field_problems(
            "load_line bias_point",
            bias_point,
            fields=BIAS_POINT_FIELDS,
            numeric=BIAS_POINT_FIELDS)


def _off_graph_problems(axes: JsonDict, load_line: JsonDict) -> list[str]:
    """A problem if the load line has no useful part inside the plot rectangle (both must already be well formed)."""
    try:
        calibration = AxisCalibration(**{k: float(v) for k, v in axes.items()})
        calibration.validate()
    except ValueError:
        return []  # unusable axes are reported when the file is loaded

    if LoadLine.from_dict(load_line).is_visible(calibration):
        return []

    return ["load_line: the load line is completely off the graph"]


def validate_document(data: object, kind: FileKind) -> list[str]:
    """Check the structure of a loaded template / .pcg file (kind is TEMPLATE_FILE or GRAPH_FILE).
    Returns a list of human-readable problems (empty if the file is well formed)."""
    if not isinstance(data, dict):
        return ["the file does not contain a JSON object"]

    wrong = _wrong_format(data, kind)
    if wrong is not None:
        return wrong

    problems = _basic_problems(data, kind)
    axes = data.get("axes")
    problems += _axes_problems(axes)
    if kind.has_load_line and data.get("load_line") is not None:
        problems += _load_line_problems(data["load_line"])
        if not problems and isinstance(axes, dict):
            problems += _off_graph_problems(axes, data["load_line"])
    return problems
