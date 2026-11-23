"""The readout's Distortion group and the texts of the test level popup, from a distortion estimate. No Qt."""
from __future__ import annotations

from .. import strings as STR
from ..calc.distortion import MAX_DEGREE, Estimate
from ..core.constants import SINE_PEAK_TO_RMS
from ..core.signal_level import LevelKind, LevelSide, SignalLevel

Rows = list[tuple[str, str]]
Info = dict[str, str]
_HARMONIC_NAMES = {
        2: STR.READOUT_DIST_H2,
        3: STR.READOUT_DIST_H3,
        4: STR.READOUT_DIST_H4}


def peak_text(peak_V: float) -> str:
    """A level as its peak and, in brackets, the RMS value of a sine wave with that peak: "1.41 V pk (1 V rms)"."""
    return STR.READOUT_SWING_VALUE.format(peak=STR.volts(peak_V), rms=STR.volts(peak_V / SINE_PEAK_TO_RMS))


def _rms_text(peak_V: float) -> str:
    """The same with the RMS value first: "1 V rms (1.41 V pk)"."""
    return STR.READOUT_DIST_RMS_VALUE.format(rms=STR.volts(peak_V / SINE_PEAK_TO_RMS), peak=STR.volts(peak_V))


def level_label(level: SignalLevel) -> str:
    """A level the way it was given: "Output 5 V pk (3.54 V rms)"."""
    text = peak_text(level.peak_V()) if level.kind is LevelKind.PEAK else _rms_text(level.peak_V())
    side = STR.DIST_SIDE_INPUT if level.side is LevelSide.INPUT else STR.DIST_SIDE_OUTPUT
    return STR.DIST_LEVEL_TEXT.format(side=side, value=text)


def rows(estimate: Estimate) -> Rows:
    """The rows of the group: the levels, the gain and the harmonics (only those the tangents allow) and their total."""
    result = estimate.distortion
    if result is None:
        return [(STR.READOUT_DIST_LEVEL, STR.READOUT_DIST_TOO_LARGE)]

    harmonics = [(_HARMONIC_NAMES[order], STR.percent(value)) for order, value in enumerate(result.harmonics, 2)]
    return [(STR.READOUT_DIST_INPUT, peak_text(result.input_peak_V)),
            (STR.READOUT_DIST_OUTPUT, peak_text(result.output_peak_V)),
            (STR.READOUT_DIST_GAIN, STR.gain(result.gain)),
            *harmonics,
            (STR.READOUT_DIST_THD, STR.percent(result.thd))]


def _source(estimate: Estimate) -> str:
    return STR.READOUT_INFO_DIST_SOURCE_SET.format(level=level_label(estimate.level))


def info(estimate: Estimate, points: int) -> Info:
    """The explanations of the rows (`points`: how many grid voltage tangents the curve was fitted through)."""
    result = estimate.distortion
    if result is None:
        return {STR.READOUT_DIST_LEVEL: STR.READOUT_INFO_DIST_TOO_LARGE.format(
                level=level_label(estimate.level),
                input=peak_text(estimate.limit_input_peak_V),
                output=peak_text(estimate.limit_output_peak_V))}

    explained = {
            STR.READOUT_DIST_INPUT: STR.READOUT_INFO_DIST_INPUT.format(source=_source(estimate)),
            STR.READOUT_DIST_OUTPUT: STR.READOUT_INFO_DIST_OUTPUT.format(source=_source(estimate)),
            STR.READOUT_DIST_GAIN: STR.READOUT_INFO_DIST_GAIN + "\n" + STR.READOUT_INFO_DIST_GAIN_NUMBERS.format(
                    output=STR.given(result.gain * result.input_peak_V, STR.UNIT_VOLT),
                    input=STR.given(result.input_peak_V, STR.UNIT_VOLT),
                    gain=STR.significant(result.gain)),
            STR.READOUT_DIST_THD: STR.READOUT_INFO_DIST_THD}
    more = STR.READOUT_INFO_DIST_MORE.format(most=MAX_DEGREE + 1) if points - 1 < MAX_DEGREE else ""
    degree = min(MAX_DEGREE, points - 1)
    for order, value in enumerate(result.harmonics, 2):
        name = _HARMONIC_NAMES[order]
        text = STR.READOUT_INFO_DIST_HARMONIC.format(name=name, degree=degree, points=points) + more
        explained[name] = text + "\n" + STR.READOUT_INFO_DIST_HARMONIC_NUMBERS.format(
                number=order,
                amplitude=STR.given(value * result.output_peak_V, STR.UNIT_VOLT),
                fundamental=STR.given(result.output_peak_V, STR.UNIT_VOLT),
                part=STR.percent(value))
    return explained


def dialog_text(estimate: Estimate | None) -> tuple[str, bool]:
    """What the test level popup shows under the level box, and whether it is a warning (red): the levels at the input
    and the output, or the warning that the level is beyond the swing limits (it can be set anyway)."""
    if estimate is None:
        return "", False

    result = estimate.distortion
    if result is None:
        return STR.DIST_TOO_LARGE_WARNING.format(
                input=peak_text(estimate.limit_input_peak_V),
                output=peak_text(estimate.limit_output_peak_V)), True

    return "\n".join([
            STR.DIST_LINE.format(name=STR.DIST_SIDE_INPUT, value=peak_text(result.input_peak_V)),
            STR.DIST_LINE.format(name=STR.DIST_SIDE_OUTPUT, value=peak_text(result.output_peak_V))]), False
