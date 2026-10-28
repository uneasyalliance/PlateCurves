"""The data of the readout (in the side panel): the values of the graph's elements, in groups in the order a user
defines them (or the program derives them): the limits that are defined, the load line, the operating point, and the
small-signal values at the operating point (when it is between two grid voltage tangents). Each group has a heading
and rows of (name, value). A group that has nothing to show is left out. The calculated rows also have an explanation
(`readout_info`), shown from the info icon beside the value. No Qt."""
from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from . import STR
from .document import Document
from .electrical_limits import ELECTRICAL_LIMITS
from .load_line_model import LoadLine
from .tube_calc import SmallSignal, small_signal

Rows = list[tuple[str, str]]


class Group(NamedTuple):
    """A heading of the readout and its rows (name, value)."""
    heading: str
    rows: Rows


Groups = list[Group]
Info = dict[str, str]  # the explanation of a calculated row, by the row's name


def _limit_rows(doc: Document) -> Rows:
    rows = []
    for limit in ELECTRICAL_LIMITS:
        value = limit.value(doc)
        if value is not None:  # (defined, whether or not it is shown on the graph)
            rows.append((limit.name.capitalize(), STR.scaled(value, limit.unit)))
    return rows


def _load_line_rows(doc: Document) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    if line.is_constant_current():
        return [(STR.READOUT_CONSTANT_CURRENT, STR.scaled(line.current_ma, STR.UNIT_MILLIAMP))]

    rows = [(STR.READOUT_Ra, STR.scaled(line.ra_kohm, STR.UNIT_KILOHM))]
    if line.has_cathode_resistor():
        rows.append((STR.READOUT_Rk, STR.scaled(line.rk_kohm, STR.UNIT_KILOHM)))

    rows.append((STR.READOUT_B_PLUS, STR.scaled(line.b_plus_v, STR.UNIT_VOLT)))
    return rows


def _operating_plate_V(line: LoadLine, operating_preview: float | None) -> float | None:
    """The plate voltage of the operating point as the readout shows it: the preview while one is being chosen."""
    return operating_preview if operating_preview is not None else line.operating_V()


def _operating_rows(doc: Document, operating_preview: float | None) -> Rows:
    axes, line = doc.axes, doc.load_line
    if axes is None or line is None:
        return []

    plate_V = _operating_plate_V(line, operating_preview)
    if plate_V is None:
        return []

    return line.readout_rows(plate_V=plate_V)


def _optional(value: float | None, text: Callable[[float], str]) -> str:
    return STR.READOUT_UNAVAILABLE if value is None else text(value)


def _kilohms(value: float) -> str:
    return STR.scaled(value, STR.UNIT_KILOHM)


def small_signal_rows(values: SmallSignal, with_rk: bool = True) -> Rows:
    """The rows of the small-signal values (the gains as the factor and in decibels on one line). The calculated Rk
    row is left out (`with_rk` False) for a line that has its own Rk: there is only one Rk."""
    rk_rows = [(STR.READOUT_Rk, _optional(values.cathode_resistance_kohm, _kilohms))] if with_rk else []
    return [(STR.READOUT_INTERPOLATED, STR.curves_between(values.grid_V_first, values.grid_V_second)),
            (STR.READOUT_Ec, STR.scaled(values.grid_bias_V, STR.UNIT_VOLT)),
            *rk_rows,
            (STR.READOUT_rp, _optional(values.plate_resistance_kohm, _kilohms)),
            (STR.READOUT_gm, _optional(
                    values.transconductance_mA_per_V,
                    lambda v: STR.scaled(v, STR.UNIT_mA_PER_V))),
            (STR.READOUT_mu, _optional(values.amplification_factor, STR.significant)),
            (STR.READOUT_Zout, _optional(values.output_impedance_kohm, _kilohms)),
            (STR.READOUT_SMALL_SIGNAL_GAIN, _optional(values.small_signal_gain, STR.gain)),
            (STR.READOUT_SWING_GAIN, _optional(values.swing_gain, STR.gain))]


def _small_signal_rows(doc: Document, operating_preview: float | None) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    plate_V = _operating_plate_V(line, operating_preview)
    values = None if plate_V is None else small_signal(line=line, plate_V=plate_V)
    return [] if values is None else small_signal_rows(values, with_rk=not line.has_cathode_resistor())


def graph_data_groups(doc: Document, operating_preview: float | None = None) -> Groups:
    """The groups of the readout, in display order; empty if there is nothing to show.
    `operating_preview` is the plate voltage where the operating point would go if the pointer clicked now (shown
    instead of the real operating point while one is being chosen)."""
    groups = [
            Group(heading=STR.READOUT_HEADING_LIMITS, rows=_limit_rows(doc)),
            Group(heading=STR.READOUT_HEADING_LOAD_LINE, rows=_load_line_rows(doc)),
            Group(heading=STR.READOUT_HEADING_OPERATING, rows=_operating_rows(doc, operating_preview)),
            Group(heading=STR.READOUT_HEADING_SMALL_SIGNAL, rows=_small_signal_rows(doc, operating_preview))]
    return [group for group in groups if group.rows]


def _explained(text: str, numbers: str | None) -> str:
    """An explanation: what the value is and its formula, then the formula with the numbers put in (if there are
    any: a value that can't be calculated has none)."""
    return text if numbers is None else text + "\n" + numbers


def _plate_current_info(line: LoadLine, plate_V: float) -> str:
    if line.is_constant_current():
        return STR.READOUT_INFO_Ib_CONSTANT

    if line.has_cathode_resistor():
        rk_numbers = STR.READOUT_INFO_Ib_RK_NUMBERS.format(
                b_plus=STR.given(line.b_plus_v, STR.UNIT_VOLT),
                eb=STR.given(plate_V, STR.UNIT_VOLT),
                ra=STR.given(line.ra_kohm, STR.UNIT_KILOHM),
                rk=STR.given(line.rk_kohm, STR.UNIT_KILOHM),
                ib=STR.both_units(line.current_at(plate_V), STR.UNIT_MILLIAMP))
        return _explained(STR.READOUT_INFO_Ib_RK, rk_numbers)

    numbers = STR.READOUT_INFO_Ib_NUMBERS.format(
            b_plus=STR.given(line.b_plus_v, STR.UNIT_VOLT),
            eb=STR.given(plate_V, STR.UNIT_VOLT),
            ra=STR.given(line.ra_kohm, STR.UNIT_KILOHM),
            ib=STR.both_units(line.current_at(plate_V), STR.UNIT_MILLIAMP))
    return _explained(STR.READOUT_INFO_Ib, numbers)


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
            ec=STR.both_units(values.grid_bias_V, STR.UNIT_VOLT))
    rk = values.cathode_resistance_kohm
    rk_numbers = None if rk is None else STR.READOUT_INFO_Rk_NUMBERS.format(
            ec_after=after(values.grid_bias_V),
            ib=sig(values.current_mA),
            rk=STR.both_units(rk, STR.UNIT_KILOHM))
    rp_numbers = None if rp is None else STR.READOUT_INFO_rp_NUMBERS.format(
            slope=STR.given(values.slope_mA_per_V, STR.UNIT_mA_PER_V),
            rp=STR.both_units(rp, STR.UNIT_KILOHM))
    gm_numbers = None if gm is None else STR.READOUT_INFO_gm_NUMBERS.format(
            i_first=sig(values.current_first_mA),
            i_second_after=after(values.current_second_mA),
            ec_first=sig(values.grid_V_first),
            ec_second_after=after(values.grid_V_second),
            gm=STR.both_units(gm, STR.UNIT_mA_PER_V))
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
                zout=STR.both_units(zout, STR.UNIT_KILOHM))

    gain_numbers = None
    if gain is not None and gm is not None and zout is not None:
        gain_numbers = STR.READOUT_INFO_SMALL_SIGNAL_GAIN_NUMBERS.format(
                gm_after=after(gm),
                zout=sig(zout),
                gain=STR.gain(gain))

    swing_numbers = None if swing is None else STR.READOUT_INFO_SWING_GAIN_NUMBERS.format(
            eb_first=sig(values.plate_V_first),
            eb_second=sig(values.plate_V_second),
            ec_second=sig(values.grid_V_second),
            ec_first_after=after(values.grid_V_first),
            gain=STR.gain(swing))
    constant = values.ra_kohm is None
    return {STR.READOUT_INTERPOLATED: STR.READOUT_INFO_INTERPOLATED,
            STR.READOUT_Ec: _explained(STR.READOUT_INFO_Ec, ec_numbers),
            STR.READOUT_Rk: _explained(STR.READOUT_INFO_Rk, rk_numbers),
            STR.READOUT_rp: _explained(STR.READOUT_INFO_rp, rp_numbers),
            STR.READOUT_gm: _explained(STR.READOUT_INFO_gm, gm_numbers),
            STR.READOUT_mu: _explained(STR.READOUT_INFO_mu, mu_numbers),
            STR.READOUT_Zout: _explained(
                    STR.READOUT_INFO_Zout_CONSTANT if constant else STR.READOUT_INFO_Zout,
                    zout_numbers),
            STR.READOUT_SMALL_SIGNAL_GAIN: _explained(STR.READOUT_INFO_SMALL_SIGNAL_GAIN, gain_numbers),
            STR.READOUT_SWING_GAIN: _explained(STR.READOUT_INFO_SWING_GAIN, swing_numbers)}


def _limit_info(doc: Document) -> Info:
    return {limit.name.capitalize(): STR.READOUT_INFO_LIMIT.format(name=limit.name, noun=limit.noun)
            for limit in ELECTRICAL_LIMITS
            if limit.value(doc) is not None}


def _load_line_info(line: LoadLine) -> Info:
    if line.is_constant_current():
        return {STR.READOUT_CONSTANT_CURRENT: STR.READOUT_INFO_CONSTANT_CURRENT}

    info = {STR.READOUT_Ra: STR.READOUT_INFO_Ra, STR.READOUT_B_PLUS: STR.READOUT_INFO_B_PLUS}
    if line.has_cathode_resistor():
        info[STR.READOUT_Rk] = STR.READOUT_INFO_Rk_LINE

    return info


def readout_info(doc: Document, operating_preview: float | None = None) -> Info:
    """The explanation of each value of the readout, by the name of its row. A value the user entered or picked says
    where it comes from; a calculated one says what it is, its formula, and the formula with this graph's numbers in
    it. It follows the same rows (and operating point) as `graph_data_groups`."""
    info = _limit_info(doc)
    line = doc.load_line
    if line is None:
        return info

    info.update(_load_line_info(line))
    plate_V = _operating_plate_V(line, operating_preview)
    if doc.axes is None or plate_V is None:
        return info

    info[STR.READOUT_Eb] = STR.READOUT_INFO_Eb
    info[STR.READOUT_Ib] = _plate_current_info(line, plate_V)
    values = small_signal(line=line, plate_V=plate_V)
    if values is not None:
        calculated = _small_signal_info(values)
        if line.has_cathode_resistor():
            calculated.pop(STR.READOUT_Rk, None)  # (the line's own Rk is explained in the Load Line group)

        info.update(calculated)

    return info
