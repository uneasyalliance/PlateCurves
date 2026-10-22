"""Checking the structure of a loaded template / .pcg file. No Qt."""
from .axis_calibration import AXIS_FIELDS
from .filekinds import SAVED_KINDS


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_document(data, kind):
    """Check the structure of a loaded template / .pcg file (kind is TEMPLATE_FILE or GRAPH_FILE).
    Returns a list of human-readable problems (empty if the file is well formed)."""
    with_load_line = kind.has_load_line
    if not isinstance(data, dict):
        return ["the file does not contain a JSON object"]

    fmt = data.get("format")
    if fmt != kind.format:
        other = next((k for k in SAVED_KINDS if k.format == fmt), None)
        if other is not None:
            return [f"this is {other.description} file, but a {kind.key} file was expected "
                    f"(format is {fmt!r}, expected {kind.format!r})"]
        return [f"wrong file format: format is {fmt!r}, expected {kind.format!r}"]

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
            "contains image data (" + ", ".join(image_data) + "); the image must be referred to "
            "by image_path and image_sha256 instead"
        )

    if "image_path" in data and not (isinstance(data["image_path"], str) and data["image_path"]):
        problems.append("image_path must be a non-empty text value")
    if "image_sha256" in data and not isinstance(data["image_sha256"], str):
        problems.append("image_sha256 must be a text value")
    for key in ("axes_visible", "power_visible"):
        if key in data and not isinstance(data[key], bool):
            problems.append(f"{key} must be true or false")
    if "max_power_watts" in data and data["max_power_watts"] is not None:
        if not _is_number(data["max_power_watts"]):
            problems.append("max_power_watts must be a number or null")
    if with_load_line and "template_path" in data and data["template_path"] is not None:
        if not isinstance(data["template_path"], str):
            problems.append("template_path must be a text value or null")

    axes = data.get("axes")
    if "axes" in data and axes is not None:
        if not isinstance(axes, dict):
            problems.append("axes must be an object or null")
        else:
            a_missing = [k for k in AXIS_FIELDS if k not in axes]
            a_extra = [k for k in axes if k not in AXIS_FIELDS]
            a_bad = [k for k in axes if k in AXIS_FIELDS and not _is_number(axes[k])]
            if a_missing:
                problems.append("axes: missing data: " + ", ".join(a_missing))
            if a_extra:
                problems.append("axes: unexpected data: " + ", ".join(a_extra))
            if a_bad:
                problems.append("axes: these values must be numbers: " + ", ".join(a_bad))

    ll = data.get("load_line")
    if with_load_line and "load_line" in data and ll is not None:
        if not isinstance(ll, dict):
            problems.append("load_line must be an object or null")
        else:
            kind = ll.get("kind")
            fields = {"resistor": ("kind", "ra_kohm", "b_plus_v"), "current": ("kind", "current_ma")}
            if kind not in fields:
                problems.append(f"load_line: unknown kind {kind!r} (expected 'resistor' or 'current')")
            else:
                l_missing = [k for k in fields[kind] if k not in ll]
                l_extra = [k for k in ll if k not in fields[kind]]
                l_bad = [k for k in fields[kind][1:] if k in ll and not _is_number(ll[k])]
                if l_missing:
                    problems.append("load_line: missing data: " + ", ".join(l_missing))
                if l_extra:
                    problems.append("load_line: unexpected data: " + ", ".join(l_extra))
                if l_bad:
                    problems.append("load_line: these values must be numbers: " + ", ".join(l_bad))
                if kind == "resistor" and _is_number(ll.get("ra_kohm")) and ll["ra_kohm"] <= 0:
                    problems.append("load_line: ra_kohm must be greater than zero")
            if axes is None:
                problems.append("the file has a load line but no axis definitions")
    return problems
