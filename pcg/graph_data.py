"""The data of the readout (in the side panel): the values of the graph's elements, in groups in the order a user
defines them (or the program derives them): the limits that are defined, the load line, the operating point, and the
small-signal values at the operating point (when it is between two grid voltage tangents). Each group has a heading
and rows of (name, value). A group that has nothing to show is left out. The calculated rows also have an explanation
(`readout_info`), shown from the info icon beside the value. No Qt."""
from __future__ import annotations

from collections.abc import Callable

from . import STR
from .document import Document
from .electrical_limits import ELECTRICAL_LIMITS
from .load_line_model import LoadLine
from .tube_calc import SmallSignal, small_signal

Rows = list[tuple[str, str]]
Groups = list[tuple[str, Rows]]
Info = dict[str, str]  # the explanation of a calculated row, by the row's name


def _limit_rows(doc: Document) -> Rows:
    rows = []
    for limit in ELECTRICAL_LIMITS:
        value = limit.value(doc)
        if value is not None:  # (defined, whether or not it is shown on the graph)
            rows.append((limit.name.capitalize(), STR.quantity(value, limit.unit)))
    return rows


def _load_line_rows(doc: Document) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    if line.is_constant_current():
        return [(STR.READOUT_CONSTANT_CURRENT, STR.milliamps(line.current_ma))]

    return [(STR.READOUT_RA, STR.kilohms(line.ra_kohm)),
            (STR.READOUT_B_PLUS, STR.volts(line.b_plus_v))]


def _operating_plate_V(line: LoadLine, operating_preview: float | None) -> float | None:
    """The plate voltage of the operating point as the readout shows it: the preview while one is being chosen."""
    return operating_preview if operating_preview is not None else line.operating_point_plate_V


def _operating_rows(doc: Document, operating_preview: float | None) -> Rows:
    axes, line = doc.axes, doc.load_line
    if axes is None or line is None:
        return []

    plate_V = _operating_plate_V(line, operating_preview)
    if plate_V is None:
        return []

    return line.readout_rows(axes=axes, plate_V=plate_V)


def _optional(value: float | None, text: Callable[[float], str]) -> str:
    return STR.READOUT_UNAVAILABLE if value is None else text(value)


def small_signal_rows(values: SmallSignal) -> Rows:
    """The rows of the small-signal values (the gains as the factor and in decibels on one line)."""
    return [
            (STR.READOUT_INTERPOLATED, STR.curves_between(values.grid_V_first, values.grid_V_second)),
            (STR.READOUT_EC, STR.volts(STR.significant(values.grid_bias_V))),
            (STR.READOUT_RP, _optional(values.plate_resistance_kohm, lambda v: STR.kilohms(STR.significant(v)))),
            (STR.READOUT_GM, _optional(
                    values.transconductance_mA_per_V,
                    lambda v: STR.quantity(STR.significant(v), STR.UNIT_MA_PER_V))),
            (STR.READOUT_MU, _optional(values.amplification_factor, STR.significant)),
            (STR.READOUT_ZOUT, _optional(values.output_impedance_kohm, lambda v: STR.kilohms(STR.significant(v)))),
            (STR.READOUT_SMALL_SIGNAL_GAIN, _optional(values.small_signal_gain, STR.gain)),
            (STR.READOUT_SWING_GAIN, _optional(values.swing_gain, STR.gain))]


def _small_signal_rows(doc: Document, operating_preview: float | None) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    plate_V = _operating_plate_V(line, operating_preview)
    values = None if plate_V is None else small_signal(line=line, plate_V=plate_V)
    return [] if values is None else small_signal_rows(values)


def graph_data_groups(doc: Document, operating_preview: float | None = None) -> Groups:
    """The groups of the readout as (heading, rows), in display order; empty if there is nothing to show.
    `operating_preview` is the plate voltage where the operating point would go if the pointer clicked now (shown
    instead of the real operating point while one is being chosen)."""
    groups = [
            (STR.READOUT_HEADING_LIMITS, _limit_rows(doc)),
            (STR.READOUT_HEADING_LOAD_LINE, _load_line_rows(doc)),
            (STR.READOUT_HEADING_OPERATING, _operating_rows(doc, operating_preview)),
            (STR.READOUT_HEADING_SMALL_SIGNAL, _small_signal_rows(doc, operating_preview))]
    return [(heading, rows) for heading, rows in groups if rows]


def _explained(text: str, numbers: str | None) -> str:
    """An explanation: what the value is and its formula, then the formula with the numbers put in (if there are
    any: a value that can't be calculated has none)."""
    return text if numbers is None else text + "\n" + numbers


def _plate_current_info(line: LoadLine, plate_V: float) -> str:
    if line.is_constant_current():
        return STR.READOUT_INFO_IB_CONSTANT

    numbers = STR.READOUT_INFO_IB_NUMBERS.format(
            b_plus=STR.volts(line.b_plus_v),
            eb=STR.volts(STR.significant(plate_V)),
            ra=STR.kilohms(line.ra_kohm),
            ib=STR.milliamps(STR.significant(line.current_at(plate_V))))
    return _explained(STR.READOUT_INFO_IB, numbers)


def _small_signal_info(values: SmallSignal) -> Info:
    sig, num = STR.significant, STR.operand
    rp, gm = values.plate_resistance_kohm, values.transconductance_mA_per_V
    mu, zout = values.amplification_factor, values.output_impedance_kohm
    gain, swing = values.small_signal_gain, values.swing_gain
    ec_numbers = STR.READOUT_INFO_EC_NUMBERS.format(
            eb=num(values.plate_V),
            eb_first=num(values.plate_V_first),
            eb_second=num(values.plate_V_second),
            ec_first=num(values.grid_V_first),
            ec_second=num(values.grid_V_second),
            t=sig(values.fraction),
            ec=STR.volts(sig(values.grid_bias_V)))
    rp_numbers = None if rp is None else STR.READOUT_INFO_RP_NUMBERS.format(
            slope=STR.quantity(sig(values.slope_mA_per_V), STR.UNIT_MA_PER_V),
            rp=STR.kilohms(sig(rp)))
    gm_numbers = None if gm is None else STR.READOUT_INFO_GM_NUMBERS.format(
            i_first=num(values.current_first_mA),
            i_second=num(values.current_second_mA),
            ec_first=num(values.grid_V_first),
            ec_second=num(values.grid_V_second),
            gm=STR.quantity(sig(gm), STR.UNIT_MA_PER_V))
    mu_numbers = None if mu is None or gm is None or rp is None else STR.READOUT_INFO_MU_NUMBERS.format(
            gm=num(gm),
            rp=num(rp),
            mu=sig(mu))
    constant = values.ra_kohm is None
    zout_numbers = None
    if zout is not None and rp is not None and values.ra_kohm is not None:
        zout_numbers = STR.READOUT_INFO_ZOUT_NUMBERS.format(
                rp=num(rp),
                ra=num(values.ra_kohm),
                zout=STR.kilohms(sig(zout)))

    gain_numbers = None
    if gain is not None and gm is not None and zout is not None:
        gain_numbers = STR.READOUT_INFO_SMALL_SIGNAL_GAIN_NUMBERS.format(
                gm=num(gm),
                zout=num(zout),
                gain=STR.gain(gain))

    swing_numbers = None if swing is None else STR.READOUT_INFO_SWING_GAIN_NUMBERS.format(
            eb_first=num(values.plate_V_first),
            eb_second=num(values.plate_V_second),
            ec_first=num(values.grid_V_first),
            ec_second=num(values.grid_V_second),
            gain=STR.gain(swing))
    return {
            STR.READOUT_INTERPOLATED: STR.READOUT_INFO_INTERPOLATED,
            STR.READOUT_EC: _explained(STR.READOUT_INFO_EC, ec_numbers),
            STR.READOUT_RP: _explained(STR.READOUT_INFO_RP, rp_numbers),
            STR.READOUT_GM: _explained(STR.READOUT_INFO_GM, gm_numbers),
            STR.READOUT_MU: _explained(STR.READOUT_INFO_MU, mu_numbers),
            STR.READOUT_ZOUT: _explained(
                    STR.READOUT_INFO_ZOUT_CONSTANT if constant else STR.READOUT_INFO_ZOUT,
                    zout_numbers),
            STR.READOUT_SMALL_SIGNAL_GAIN: _explained(STR.READOUT_INFO_SMALL_SIGNAL_GAIN, gain_numbers),
            STR.READOUT_SWING_GAIN: _explained(STR.READOUT_INFO_SWING_GAIN, swing_numbers)}


def readout_info(doc: Document, operating_preview: float | None = None) -> Info:
    """The explanation of each calculated value of the readout, by the name of its row: what it is, its formula, and
    the formula with this graph's numbers in it. (The values the user entered or picked, such as Ra, B+ and Eb, have
    none. It follows the same operating point as `graph_data_groups`.)"""
    line = doc.load_line
    if doc.axes is None or line is None:
        return {}

    plate_V = _operating_plate_V(line, operating_preview)
    if plate_V is None:
        return {}

    info = {STR.READOUT_IP: _plate_current_info(line, plate_V)}
    values = small_signal(line=line, plate_V=plate_V)
    if values is not None:
        info.update(_small_signal_info(values))

    return info
