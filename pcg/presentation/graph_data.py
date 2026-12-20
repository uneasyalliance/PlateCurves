#
#  graph_data.py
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

"""The data of the readout (in the side panel): the values of the graph's elements, in groups in the order a user
defines them (or the program derives them): the limits that are defined, the load line, the operating point, and the
small-signal values at the operating point (when it is between two grid voltage tangents). Each group has a heading
and rows of (name, value). A group that has nothing to show is left out. The calculated rows also have an explanation
(`readout_info`), shown from the info icon beside the value. No Qt."""
from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from .. import strings as STR
from ..core.constants import SINE_PEAK_TO_RMS
from ..core.document import Document
from ..core.graph_type import GraphType
from ..core.electrical_limits import ELECTRICAL_LIMITS
from ..core.ac_load import AcSwing, plate_load_kohm
from ..core.load_line_model import LoadLine
from ..core.tangent_line import LineKind
from ..calc.distortion import Estimate, estimate, possible
from ..calc.swing_limits import DynamicLine, Limit, SwingLimits, dynamic_line, swing_limits
from ..core.signal_level import SignalLevel
from . import distortion_data
from ..calc.tube_calc import SmallSignal, loaded_gain, small_signal

Rows = list[tuple[str, str]]
_LIMIT_NAMES = {
        Limit.CUTOFF: STR.READOUT_LIMIT_CUTOFF,
        Limit.GRID_CURRENT: STR.READOUT_LIMIT_GRID_CURRENT,
        Limit.TANGENTS: STR.READOUT_LIMIT_TANGENTS}


class Group(NamedTuple):
    """A heading of the readout and its rows (name, value)."""
    heading: str
    rows: Rows


Groups = list[Group]


class LimitWarning(NamedTuple):
    """A setting that is outside a limit. It is allowed; the status bar shows `text` in red, and the readout row `row`
    (None: none) is red, its explanation with `explanation` ("" for none) added."""
    text: str
    row: str | None
    explanation: str


Info = dict[str, str]  # the explanation of a calculated row, by the row's name


def _graph_type_rows(doc: Document) -> Rows:
    """The rows under the graph type's heading: a pentode's screen grid voltage (a triode has none)."""
    if doc.graph_type is None or not doc.graph_type.has_screen_grid or doc.screen_grid_V is None:
        return []

    return [(STR.READOUT_Ec2, STR.scaled(number=doc.screen_grid_V, unit=STR.UNIT_VOLT))]


def _limit_rows(doc: Document) -> Rows:
    rows = []
    for limit in ELECTRICAL_LIMITS:
        value = limit.value(doc)
        if value is not None:  # (defined, whether or not it is shown on the graph)
            rows.append((limit.name.capitalize(), STR.scaled(number=value, unit=limit.unit)))
    if doc.grid_current_V is not None:  # (only the entered one: the default is not a value of the graph)
        rows.append((STR.READOUT_GRID_CURRENT, STR.volts(doc.grid_current_V)))
    return rows


def _load_line_rows(doc: Document) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    if line.is_constant_current():
        return [(STR.READOUT_CONSTANT_CURRENT, STR.scaled(number=line.current_mA, unit=STR.UNIT_MILLIAMP))]

    rows = [(STR.READOUT_Ra, STR.scaled(number=line.ra_kohm, unit=STR.UNIT_KILOHM))]
    if line.has_cathode_resistor():
        rows.append((STR.READOUT_Rk, STR.scaled(number=line.rk_kohm, unit=STR.UNIT_KILOHM)))

    rows.append((STR.READOUT_B_PLUS, STR.scaled(number=line.b_plus_V, unit=STR.UNIT_VOLT)))
    return rows


def _operating_plate_V(line: LoadLine, operating_preview: float | None) -> float | None:
    """The plate voltage of the operating point as the readout shows it: the preview while one is being chosen."""
    if operating_preview is None:
        return line.operating_V()

    return operating_preview


def _operating_rows(doc: Document, operating_preview: float | None) -> Rows:
    axes, line = doc.axes, doc.load_line
    if axes is None or line is None:
        return []

    plate_V = _operating_plate_V(line=line, operating_preview=operating_preview)
    if plate_V is None:
        return []

    return line.readout_rows(plate_V=plate_V)


def _optional(value: float | None, text: Callable[[float], str]) -> str:
    if value is None:
        return STR.READOUT_UNAVAILABLE

    return text(value)


def _kilohms(value: float) -> str:
    return STR.scaled(number=value, unit=STR.UNIT_KILOHM)


def small_signal_rows(values: SmallSignal, with_rk: bool = True) -> Rows:
    """The rows of the small-signal values (the gains as the factor and in decibels on one line). The calculated Rk
    row is left out (`with_rk` False) for a line that has its own Rk: there is only one Rk."""
    rk_rows: Rows = []
    if with_rk:
        rk_rows = [(STR.READOUT_Rk, _optional(value=values.cathode_resistance_kohm, text=_kilohms))]

    triode = values.graph_type is GraphType.TRIODE  # (a pentode has no rp, mu or Zout rows: not reliable)
    rp_rows: Rows = []
    mu_rows: Rows = []
    zout_rows: Rows = []
    if triode:
        rp_rows = [(STR.READOUT_rp, _optional(value=values.plate_resistance_kohm, text=_kilohms))]
        mu_rows = [(STR.READOUT_mu, _optional(value=values.amplification_factor, text=STR.significant))]
        zout_rows = [(STR.READOUT_Zout, _optional(value=values.output_impedance_kohm, text=_kilohms))]

    between = STR.curves_between(first_grid_V=values.grid_V_first, second_grid_V=values.grid_V_second)
    return [(STR.READOUT_INTERPOLATED, between),
            (STR.READOUT_Ec, STR.scaled(number=values.grid_bias_V, unit=STR.UNIT_VOLT)),
            *rk_rows,
            *rp_rows,
            (STR.READOUT_gm, _optional(
                    value=values.transconductance_mA_per_V,
                    text=lambda v: STR.scaled(number=v, unit=STR.UNIT_mA_PER_V))),
            *mu_rows,
            *zout_rows,
            (STR.READOUT_SMALL_SIGNAL_GAIN, _optional(value=values.small_signal_gain, text=STR.gain)),
            (STR.READOUT_SWING_GAIN, _optional(value=values.swing_gain, text=STR.gain))]


def _small_signal_rows(doc: Document, operating_preview: float | None) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    plate_V = _operating_plate_V(line=line, operating_preview=operating_preview)
    if plate_V is None:
        return []

    values = small_signal(line=line, plate_V=plate_V, graph_type=_graph_type(doc))
    if values is None:
        return []

    return small_signal_rows(values=values, with_rk=not line.has_cathode_resistor())


def _ac_swing(line: LoadLine, operating_preview: float | None) -> AcSwing | None:
    plate_V = _operating_plate_V(line=line, operating_preview=operating_preview)
    if plate_V is None:
        return None

    return line.ac_swing(plate_V=plate_V)


def _graph_type(doc: Document) -> GraphType:
    """The document's graph type (a triode where none is chosen yet: only a document that was never imported)."""
    return doc.graph_type or GraphType.TRIODE


def _ac_gain(line: LoadLine, plate_V: float | None, graph_type: GraphType) -> float | None:
    if plate_V is None:
        return None

    values = small_signal(line=line, plate_V=plate_V, graph_type=graph_type)
    if values is None:
        return None

    return loaded_gain(values=values, line=line)


def _ac_rows(doc: Document, operating_preview: float | None) -> Rows:
    """The AC load line's rows: the load, Rac, where the line ends, the swing bounds, and (when the small-signal values
    can be calculated) the gain with the load. Nothing without an AC load line through an operating point."""
    line = doc.load_line
    if line is None or line.ac_load is None:
        return []

    values = _ac_swing(line=line, operating_preview=operating_preview)
    if values is None:
        return []

    load = line.ac_load.rl_kohm
    rows = [(STR.READOUT_AC_RL, STR.READOUT_AC_NO_LOAD if load is None else _kilohms(load))]
    if line.has_cathode_resistor():
        rows.append((STR.READOUT_AC_RK, STR.READOUT_YES if line.ac_load.rk_bypassed else STR.READOUT_NO))

    rows += [
            (STR.READOUT_AC_RAC, _kilohms(values.rac_kohm)),
            (STR.READOUT_AC_ZERO_V, STR.scaled(number=values.current_at_zero_V_mA, unit=STR.UNIT_MILLIAMP))]
    if _swing(doc=doc, operating_preview=operating_preview) is None:  # (the Swing Limits group has a better peak swing)
        rows.append((STR.READOUT_AC_PEAK, STR.READOUT_AC_PEAK_VALUE.format(
                volts=STR.volts(values.peak_V),
                ma=STR.milliamps(values.peak_mA))))
    gain = _ac_gain(
            line=line,
            plate_V=_operating_plate_V(line=line, operating_preview=operating_preview),
            graph_type=_graph_type(doc))
    if gain is not None:
        rows.append((STR.READOUT_AC_GAIN, STR.gain(gain)))

    return rows


def _dynamic(doc: Document, operating_preview: float | None) -> tuple[DynamicLine, float] | None:
    """The dynamic load line (the AC load line if there is one, else the DC line) and the plate voltage of the
    operating point on it, or None where there is none of them."""
    line = doc.load_line
    dynamic = dynamic_line(line)
    if line is None or dynamic is None:
        return None

    # RI#27: one rule for both lines. With an AC load line the operating point is locked (it can't be picked or
    # dragged), so there is no preview then and this is the line's own operating point
    plate_V = _operating_plate_V(line=line, operating_preview=operating_preview)
    if plate_V is None:
        return None

    return (dynamic, plate_V)


def _swing(doc: Document, operating_preview: float | None) -> SwingLimits | None:
    """The swing limits of the dynamic load line at the operating point, or None where they can't be calculated."""
    found = _dynamic(doc=doc, operating_preview=operating_preview)
    if found is None:
        return None

    return swing_limits(dynamic=found[0], plate_V=found[1], onset_V=doc.grid_current_onset_V())


def distortion_possible(doc: Document, operating_preview: float | None = None) -> bool:
    """True if the distortion could be estimated for some test level (there is no level unless the user sets one)."""
    found = _dynamic(doc=doc, operating_preview=operating_preview)
    return found is not None and possible(dynamic=found[0], plate_V=found[1], onset_V=doc.grid_current_onset_V())


def distortion_estimate(
        doc: Document,
        operating_preview: float | None = None,
        level: SignalLevel | None = None) -> Estimate | None:
    """The distortion estimate at the operating point for the test level `level` (None: the document's), or None where
    it can't be made: no test level was set, or see calc/distortion.py."""
    found = _dynamic(doc=doc, operating_preview=operating_preview)
    chosen = level or doc.distortion_level
    if found is None or chosen is None:
        return None

    return estimate(dynamic=found[0], plate_V=found[1], onset_V=doc.grid_current_onset_V(), level=chosen)


def readout_warnings(doc: Document, operating_preview: float | None = None) -> list[LimitWarning]:
    """What is outside a limit now: the operating point outside the grid voltage tangents (nothing can be calculated
    from them there: more tangents put it right) or past the onset of grid current, and a distortion test level beyond
    the swing limits. It follows the same operating point as `graph_data_groups`."""
    found = _dynamic(doc=doc, operating_preview=operating_preview)
    if found is None:
        return []

    dynamic, plate_V = found
    if not dynamic.tangents[0].plate_V <= plate_V <= dynamic.tangents[-1].plate_V:
        return [LimitWarning(text=STR.WARN_OUTSIDE_TANGENTS, row=None, explanation="")]

    warnings = []
    onset = doc.grid_current_onset_V()
    values = _swing(doc=doc, operating_preview=operating_preview)
    if values is not None and values.grid_V > onset:
        if _small_signal_rows(doc=doc, operating_preview=operating_preview):
            row = STR.READOUT_Ec
        else:
            row = STR.READOUT_SWING_MAX

        warnings.append(LimitWarning(
                text=STR.WARN_PAST_ONSET.format(onset=STR.volts(onset)),
                row=row,
                explanation=STR.READOUT_INFO_WARN_PAST_ONSET.format(onset=STR.volts(onset))))
    values_distortion = distortion_estimate(doc=doc, operating_preview=operating_preview)
    if values_distortion is not None and values_distortion.too_large():
        warnings.append(LimitWarning(text=STR.WARN_LEVEL_TOO_LARGE, row=STR.READOUT_DIST_LEVEL, explanation=""))
    return warnings


def warning_summary(warnings: list[LimitWarning]) -> str:
    """The text for the status bar: the first warning, and how many more there are ("" for none)."""
    if not warnings:
        return ""

    if len(warnings) == 1:
        return warnings[0].text

    return STR.WARN_MORE.format(first=warnings[0].text, count=len(warnings) - 1)


def _distortion_rows(doc: Document, operating_preview: float | None) -> Rows:
    values = distortion_estimate(doc=doc, operating_preview=operating_preview)
    if values is None:
        return []

    return distortion_data.rows(values)


def _ac_peak_numbers(values: AcSwing, plate_V: float, current: float) -> str:
    """The numbers of the AC peak swing: with an unbypassed cathode resistor the swing at the plate, and the output."""
    sig = STR.significant
    if values.rk_kohm == 0.0:
        return STR.READOUT_INFO_AC_PEAK_NUMBERS.format(
                eb=sig(plate_V),
                ib=sig(current),
                rac=sig(values.rac_kohm),
                peak=sig(values.peak_V),
                peak_ma=sig(values.peak_mA))

    return STR.READOUT_INFO_AC_PEAK_RK_NUMBERS.format(
            eb=sig(plate_V),
            ib=sig(current),
            rac=sig(values.rac_kohm),
            rk=sig(values.rk_kohm),
            peak_eb=sig(values.peak_eb_V),
            peak=sig(values.peak_V),
            peak_ma=sig(values.peak_mA))


def _peak_text(peak: float) -> str:
    """A swing as its peak and, in brackets, the RMS value of a sine wave with that peak."""
    return STR.READOUT_SWING_VALUE.format(peak=STR.volts(peak), rms=STR.volts(peak / SINE_PEAK_TO_RMS))


def _swing_rows(doc: Document, operating_preview: float | None) -> Rows:
    values = _swing(doc=doc, operating_preview=operating_preview)
    if values is None:
        return []

    return [(STR.READOUT_SWING_UP, STR.volts(values.up_V)),
            (STR.READOUT_SWING_DOWN, STR.volts(values.down_V)),
            (STR.READOUT_SWING_MAX, _peak_text(values.peak_V)),
            (STR.READOUT_SWING_INPUT, _peak_text(values.input_peak_V)),
            (STR.READOUT_SWING_LIMITED_BY, _LIMIT_NAMES[values.limited_by])]


def graph_data_groups(doc: Document, operating_preview: float | None = None) -> Groups:
    """The groups of the readout, in display order; empty if there is nothing to show.
    `operating_preview` is the plate voltage where the operating point would go if the pointer clicked now (shown
    instead of the real operating point while one is being chosen)."""
    groups = [
            Group(heading=STR.READOUT_HEADING_LIMITS, rows=_limit_rows(doc)),
            Group(heading=STR.READOUT_HEADING_DC_LOAD_LINE, rows=_load_line_rows(doc)),
            Group(
                    heading=STR.READOUT_HEADING_OPERATING,
                    rows=_operating_rows(doc=doc, operating_preview=operating_preview)),
            Group(
                    heading=STR.READOUT_HEADING_SMALL_SIGNAL,
                    rows=_small_signal_rows(doc=doc, operating_preview=operating_preview)),
            Group(heading=STR.READOUT_HEADING_AC_LOAD, rows=_ac_rows(doc=doc, operating_preview=operating_preview)),
            Group(heading=STR.READOUT_HEADING_SWING, rows=_swing_rows(doc=doc, operating_preview=operating_preview)),
            Group(
                    heading=STR.READOUT_HEADING_DISTORTION,
                    rows=_distortion_rows(doc=doc, operating_preview=operating_preview))]
    shown = [group for group in groups if group.rows]
    if doc.graph_type is None:
        return shown

    return [Group(heading=doc.graph_type.title, rows=_graph_type_rows(doc)), *shown]  # (first, even with no rows)


def _explained(text: str, numbers: str | None) -> str:
    """An explanation: what the value is and its formula, then the formula with the numbers put in (if there are
    any: a value that can't be calculated has none)."""
    if numbers is None:
        return text

    return text + "\n" + numbers


def _plate_current_info(line: LoadLine, plate_V: float) -> str:
    if line.is_constant_current():
        return STR.READOUT_INFO_Ib_CONSTANT

    if line.has_cathode_resistor():
        rk_numbers = STR.READOUT_INFO_Ib_RK_NUMBERS.format(
                b_plus=STR.given(number=line.b_plus_V, unit=STR.UNIT_VOLT),
                eb=STR.given(number=plate_V, unit=STR.UNIT_VOLT),
                ra=STR.given(number=line.ra_kohm, unit=STR.UNIT_KILOHM),
                rk=STR.given(number=line.rk_kohm, unit=STR.UNIT_KILOHM),
                ib=STR.both_units(number=line.current_at(plate_V), unit=STR.UNIT_MILLIAMP))
        return _explained(text=STR.READOUT_INFO_Ib_RK, numbers=rk_numbers)

    numbers = STR.READOUT_INFO_Ib_NUMBERS.format(
            b_plus=STR.given(number=line.b_plus_V, unit=STR.UNIT_VOLT),
            eb=STR.given(number=plate_V, unit=STR.UNIT_VOLT),
            ra=STR.given(number=line.ra_kohm, unit=STR.UNIT_KILOHM),
            ib=STR.both_units(number=line.current_at(plate_V), unit=STR.UNIT_MILLIAMP))
    return _explained(text=STR.READOUT_INFO_Ib, numbers=numbers)


def _interpolated_info(values: SmallSignal) -> str:
    """The explanation of the two tangents the values are between: the line they are on, and why the AC line's if so."""
    if values.source is LineKind.AC:
        return STR.READOUT_INFO_INTERPOLATED.format(line=STR.LINE_AC) + STR.READOUT_INFO_INTERPOLATED_AC

    return STR.READOUT_INFO_INTERPOLATED.format(line=STR.LINE_DC)


def _small_signal_info(values: SmallSignal) -> Info:
    sig, after = STR.significant, STR.operand  # (a number that follows an operator has brackets if it is negative)
    rp, gm = values.plate_resistance_kohm, values.transconductance_mA_per_V
    mu, zout = values.amplification_factor, values.output_impedance_kohm
    gain, swing = values.small_signal_gain, values.swing_gain
    ec_numbers = STR.READOUT_INFO_Ec_NUMBERS.format(
            eb=sig(values.plate_V),
            eb_first=sig(values.plate_V_first),
            eb_second=sig(values.plate_V_second),
            ec_first=sig(values.grid_V_first),
            ec_first_after=after(values.grid_V_first),
            ec_second=sig(values.grid_V_second),
            t=sig(values.fraction),
            ec=STR.both_units(number=values.grid_bias_V, unit=STR.UNIT_VOLT))
    rk = values.cathode_resistance_kohm
    rk_numbers = None
    if rk is not None:
        rk_numbers = STR.READOUT_INFO_Rk_NUMBERS.format(
                ec_after=after(values.grid_bias_V),
                ib=sig(values.current_mA),
                rk=STR.both_units(number=rk, unit=STR.UNIT_KILOHM))

    rp_numbers = None
    if rp is not None:
        rp_numbers = STR.READOUT_INFO_rp_NUMBERS.format(
                slope=STR.given(number=values.slope_mA_per_V, unit=STR.UNIT_mA_PER_V),
                rp=STR.both_units(number=rp, unit=STR.UNIT_KILOHM))

    gm_numbers = None
    if gm is not None:
        gm_numbers = STR.READOUT_INFO_gm_NUMBERS.format(
                i_first=sig(values.current_first_mA),
                i_second_after=after(values.current_second_mA),
                ec_first=sig(values.grid_V_first),
                ec_second_after=after(values.grid_V_second),
                gm=STR.both_units(number=gm, unit=STR.UNIT_mA_PER_V))

    mu_numbers = None
    if mu is not None and gm is not None and rp is not None:
        mu_numbers = STR.READOUT_INFO_mu_NUMBERS.format(
                gm=sig(gm),
                rp=sig(rp),
                mu=sig(mu))

    zout_numbers = None
    if zout is not None and rp is not None and values.ra_kohm is not None:
        zout_numbers = STR.READOUT_INFO_Zout_NUMBERS.format(
                rp=sig(rp),
                ra=sig(values.ra_kohm),
                zout=STR.both_units(number=zout, unit=STR.UNIT_KILOHM))

    pentode = values.graph_type is GraphType.PENTODE
    gain_numbers = None
    if pentode:
        if gain is not None and gm is not None and values.ra_kohm is not None:
            gain_numbers = STR.READOUT_INFO_SMALL_SIGNAL_GAIN_PENTODE_NUMBERS.format(
                    gm_after=after(gm),
                    ra=sig(values.ra_kohm),
                    gain=STR.gain(gain))
    elif gain is not None and gm is not None and zout is not None:
        gain_numbers = STR.READOUT_INFO_SMALL_SIGNAL_GAIN_NUMBERS.format(
                gm_after=after(gm),
                zout=sig(zout),
                gain=STR.gain(gain))

    line_name = STR.LINE_AC if values.source is LineKind.AC else STR.LINE_DC
    rk_signal = values.swing_rk_kohm
    if rk_signal > 0.0:
        swing_info = STR.READOUT_INFO_SWING_GAIN_RK.format(line=line_name)
    else:
        swing_info = STR.READOUT_INFO_SWING_GAIN_AC if values.source is LineKind.AC else STR.READOUT_INFO_SWING_GAIN
    swing_numbers = None
    if swing is not None and rk_signal > 0.0:
        drop_first = rk_signal * values.line_current_first_mA
        drop_second = rk_signal * values.line_current_second_mA
        swing_numbers = STR.READOUT_INFO_SWING_GAIN_RK_NUMBERS.format(
                out_second=sig(values.plate_V_second + drop_second),
                out_first=after(values.plate_V_first + drop_first),
                in_second=sig(values.grid_V_second + drop_second),
                in_first=after(values.grid_V_first + drop_first),
                gain=STR.gain(swing))
    elif swing is not None:
        swing_numbers = STR.READOUT_INFO_SWING_GAIN_NUMBERS.format(
                eb_first=sig(values.plate_V_first),
                eb_second=sig(values.plate_V_second),
                ec_second=sig(values.grid_V_second),
                ec_first_after=after(values.grid_V_first),
                gain=STR.gain(swing))

    constant = values.ra_kohm is None
    info = {STR.READOUT_INTERPOLATED: _interpolated_info(values),
            STR.READOUT_Ec: _explained(text=STR.READOUT_INFO_Ec, numbers=ec_numbers),
            STR.READOUT_Rk: _explained(text=STR.READOUT_INFO_Rk, numbers=rk_numbers),
            STR.READOUT_rp: _explained(text=STR.READOUT_INFO_rp, numbers=rp_numbers),
            STR.READOUT_gm: _explained(text=STR.READOUT_INFO_gm, numbers=gm_numbers),
            STR.READOUT_mu: _explained(text=STR.READOUT_INFO_mu, numbers=mu_numbers),
            STR.READOUT_Zout: _explained(
                    text=STR.READOUT_INFO_Zout_CONSTANT if constant else STR.READOUT_INFO_Zout,
                    numbers=zout_numbers),
            STR.READOUT_SMALL_SIGNAL_GAIN: _explained(
                    text=STR.READOUT_INFO_SMALL_SIGNAL_GAIN_PENTODE if pentode else STR.READOUT_INFO_SMALL_SIGNAL_GAIN,
                    numbers=gain_numbers),
            STR.READOUT_SWING_GAIN: _explained(text=swing_info, numbers=swing_numbers)}
    if pentode:
        for name in (STR.READOUT_rp, STR.READOUT_mu, STR.READOUT_Zout):
            del info[name]  # (not calculated for a pentode, so no rows)

    return info


def _ac_info(line: LoadLine, plate_V: float, graph_type: GraphType, with_peak: bool) -> Info:
    """The explanations of the AC load line's rows (empty without an AC load line through the operating point); the
    peak swing's only `with_peak`."""
    ac = line.ac_load
    values = line.ac_swing(plate_V=plate_V)
    if ac is None or values is None:
        return {}

    sig = STR.significant
    ra = None if line.is_constant_current() else line.ra_kohm
    unbypassed = line.has_cathode_resistor() and not ac.rk_bypassed
    if ac.rl_kohm is None:  # (no load: the plate load is Ra alone)
        formula = STR.READOUT_Ra
        numbers = STR.AC_NUMBERS_NO_LOAD.format(ra=sig(line.ra_kohm))
    elif ra is None:
        formula = STR.READOUT_AC_RL
        numbers = STR.AC_NUMBERS_LOAD.format(rl=sig(ac.rl_kohm))
    else:
        formula = STR.AC_FORMULA_PARALLEL
        numbers = STR.AC_NUMBERS_PARALLEL.format(ra=sig(ra), rl=sig(ac.rl_kohm))
    if unbypassed:
        formula += STR.AC_FORMULA_PLUS_RK
        numbers += STR.AC_NUMBERS_PLUS_RK.format(rk=sig(line.rk_kohm))
    rac = values.rac_kohm
    current = line.current_at(plate_V)
    info = {
            STR.READOUT_AC_RL: STR.READOUT_INFO_AC_RL if ac.rl_kohm is not None else STR.READOUT_INFO_AC_NO_LOAD,
            STR.READOUT_AC_RAC: _explained(
                    text=STR.READOUT_INFO_AC_RAC.format(formula=formula),
                    numbers=STR.READOUT_INFO_AC_RAC_NUMBERS.format(
                            numbers=numbers,
                            rac=STR.both_units(number=rac, unit=STR.UNIT_KILOHM))),
            STR.READOUT_AC_ZERO_V: _explained(
                    text=STR.READOUT_INFO_AC_ZERO_V,
                    numbers=STR.READOUT_INFO_AC_ZERO_V_NUMBERS.format(
                            ib=sig(current),
                            eb=sig(plate_V),
                            rac=sig(rac),
                            current=STR.both_units(number=values.current_at_zero_V_mA, unit=STR.UNIT_MILLIAMP)))}
    if with_peak:
        info[STR.READOUT_AC_PEAK] = _explained(
                text=STR.READOUT_INFO_AC_PEAK,
                numbers=_ac_peak_numbers(values=values, plate_V=plate_V, current=current))
    if line.has_cathode_resistor():
        info[STR.READOUT_AC_RK] = STR.READOUT_INFO_AC_RK

    small = small_signal(line=line, plate_V=plate_V, graph_type=graph_type)
    gain = _ac_gain(line=line, plate_V=plate_V, graph_type=graph_type)
    if small is not None and gain is not None:
        plate_load = plate_load_kohm(ra_kohm=small.ra_kohm, rl_kohm=ac.rl_kohm)
        pentode_numbers = STR.READOUT_INFO_AC_GAIN_PENTODE_NUMBERS.format(
                gm=sig(small.transconductance_mA_per_V or 0.0),
                r=sig(plate_load),
                gain=STR.gain(gain))
        if graph_type is GraphType.PENTODE and unbypassed:
            info[STR.READOUT_AC_GAIN] = _explained(
                    text=STR.READOUT_INFO_AC_GAIN_PENTODE_UNBYPASSED,
                    numbers=STR.READOUT_INFO_AC_GAIN_PENTODE_UNBYPASSED_NUMBERS.format(
                            gm=sig(small.transconductance_mA_per_V or 0.0),
                            r=sig(plate_load),
                            rk=sig(line.rk_kohm),
                            gain=STR.gain(gain)))
        elif graph_type is GraphType.PENTODE:
            pentode_info = STR.READOUT_INFO_AC_GAIN_PENTODE_CURRENT if ra is None else STR.READOUT_INFO_AC_GAIN_PENTODE
            info[STR.READOUT_AC_GAIN] = _explained(text=pentode_info, numbers=pentode_numbers)
        elif unbypassed:
            gain_numbers = STR.READOUT_INFO_AC_GAIN_UNBYPASSED_NUMBERS.format(
                    mu=sig(small.amplification_factor or 0.0),
                    r=sig(plate_load),
                    rp=sig(small.plate_resistance_kohm or 0.0),
                    rk=sig(line.rk_kohm),
                    gain=STR.gain(gain))
            info[STR.READOUT_AC_GAIN] = _explained(text=STR.READOUT_INFO_AC_GAIN_UNBYPASSED, numbers=gain_numbers)
        else:
            gain_numbers = STR.READOUT_INFO_AC_GAIN_NUMBERS.format(
                    gm=sig(small.transconductance_mA_per_V or 0.0),
                    rp=sig(small.plate_resistance_kohm or 0.0),
                    r=sig(plate_load),
                    gain=STR.gain(gain))
            gain_info = STR.READOUT_INFO_AC_GAIN_CURRENT if ra is None else STR.READOUT_INFO_AC_GAIN
            info[STR.READOUT_AC_GAIN] = _explained(text=gain_info, numbers=gain_numbers)

    return info


def _limit_info(doc: Document) -> Info:
    info = {limit.name.capitalize(): STR.READOUT_INFO_LIMIT.format(name=limit.name, noun=limit.noun)
            for limit in ELECTRICAL_LIMITS
            if limit.value(doc) is not None}
    if doc.grid_current_V is not None:
        info[STR.READOUT_GRID_CURRENT] = STR.READOUT_INFO_GRID_CURRENT

    return info


def _load_line_info(line: LoadLine) -> Info:
    if line.is_constant_current():
        return {STR.READOUT_CONSTANT_CURRENT: STR.READOUT_INFO_CONSTANT_CURRENT}

    info = {STR.READOUT_Ra: STR.READOUT_INFO_Ra, STR.READOUT_B_PLUS: STR.READOUT_INFO_B_PLUS}
    if line.has_cathode_resistor():
        info[STR.READOUT_Rk] = STR.READOUT_INFO_Rk_LINE

    return info


def _swing_info(doc: Document, operating_preview: float | None) -> Info:
    """The explanations of the Swing Limits rows (empty where there are no rows)."""
    values = _swing(doc=doc, operating_preview=operating_preview)
    if values is None:
        return {}

    onset = STR.volts(doc.grid_current_onset_V())
    up_limit = values.up_end_V
    down_limit = values.down_end_V
    side_up = values.up_V < values.down_V
    if values.limited_by is Limit.TANGENTS:
        limited = STR.READOUT_INFO_LIMITED_TANGENTS_UP if side_up else STR.READOUT_INFO_LIMITED_TANGENTS_DOWN
    elif values.limited_by is Limit.CUTOFF:
        limited = STR.READOUT_INFO_LIMITED_CUTOFF
    else:
        limited = STR.READOUT_INFO_LIMITED_GRID_CURRENT
    rms = values.peak_V / SINE_PEAK_TO_RMS
    input_rms = values.input_peak_V / SINE_PEAK_TO_RMS
    return {
            STR.READOUT_SWING_UP: _explained(
                    text=STR.READOUT_INFO_SWING_UP,
                    numbers=STR.READOUT_INFO_SWING_UP_NUMBERS.format(
                            limit=STR.given(number=up_limit, unit=STR.UNIT_VOLT),
                            eb=STR.given(number=values.output_V, unit=STR.UNIT_VOLT),
                            up=STR.both_units(number=values.up_V, unit=STR.UNIT_VOLT))),
            STR.READOUT_SWING_DOWN: _explained(
                    text=STR.READOUT_INFO_SWING_DOWN,
                    numbers=STR.READOUT_INFO_SWING_DOWN_NUMBERS.format(
                            eb=STR.given(number=values.output_V, unit=STR.UNIT_VOLT),
                            limit=STR.given(number=down_limit, unit=STR.UNIT_VOLT),
                            down=STR.both_units(number=values.down_V, unit=STR.UNIT_VOLT))),
            STR.READOUT_SWING_MAX: _explained(
                    text=STR.READOUT_INFO_SWING_MAX,
                    numbers=STR.READOUT_INFO_SWING_MAX_NUMBERS.format(
                            up=STR.given(number=values.up_V, unit=STR.UNIT_VOLT),
                            down=STR.given(number=values.down_V, unit=STR.UNIT_VOLT),
                            peak=STR.given(number=values.peak_V, unit=STR.UNIT_VOLT),
                            rms=STR.given(number=rms, unit=STR.UNIT_VOLT))),
            STR.READOUT_SWING_INPUT: _explained(
                    text=STR.READOUT_INFO_SWING_INPUT,
                    numbers=STR.READOUT_INFO_SWING_INPUT_NUMBERS.format(
                            fall=STR.given(number=values.input_up_V, unit=STR.UNIT_VOLT),
                            rise=STR.given(number=values.input_down_V, unit=STR.UNIT_VOLT),
                            peak=STR.given(number=values.input_peak_V, unit=STR.UNIT_VOLT),
                            rms=STR.given(number=input_rms, unit=STR.UNIT_VOLT))),
            STR.READOUT_SWING_LIMITED_BY: limited.format(onset=onset)}


def readout_info(doc: Document, operating_preview: float | None = None) -> Info:
    """The explanation of each value of the readout, by the name of its row. A value the user entered or picked says
    where it comes from; a calculated one says what it is, its formula, and the formula with this graph's numbers in
    it. It follows the same rows (and operating point) as `graph_data_groups`."""
    info = _limit_info(doc)
    if _graph_type_rows(doc):
        info[STR.READOUT_Ec2] = STR.READOUT_INFO_Ec2

    line = doc.load_line
    if line is None:
        return info

    info.update(_load_line_info(line))
    plate_V = _operating_plate_V(line=line, operating_preview=operating_preview)
    if doc.axes is None or plate_V is None:
        return info

    info[STR.READOUT_Eb] = STR.READOUT_INFO_Eb
    info[STR.READOUT_Ib] = _plate_current_info(line=line, plate_V=plate_V)
    values = small_signal(line=line, plate_V=plate_V, graph_type=_graph_type(doc))
    if values is not None:
        calculated = _small_signal_info(values)
        if line.has_cathode_resistor():
            calculated.pop(STR.READOUT_Rk, None)  # (the line's own Rk is explained in the Load Line group)

        info.update(calculated)

    info.update(_ac_info(
            line=line,
            plate_V=plate_V,
            graph_type=_graph_type(doc),
            with_peak=_swing(doc=doc, operating_preview=operating_preview) is None))
    info.update(_swing_info(doc=doc, operating_preview=operating_preview))
    found = _dynamic(doc=doc, operating_preview=operating_preview)
    values_distortion = distortion_estimate(doc=doc, operating_preview=operating_preview)
    if found is not None and values_distortion is not None:
        info.update(distortion_data.info(estimate=values_distortion, points=len(found[0].tangents)))
    for warning in readout_warnings(doc=doc, operating_preview=operating_preview):
        if warning.row is not None and warning.explanation:
            explained = info.get(warning.row)
            if explained is None:
                info[warning.row] = warning.explanation
            else:
                info[warning.row] = f"{explained}\n\n{warning.explanation}"

    return info
