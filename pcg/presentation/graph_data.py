"""The data of the readout (in the side panel): the values of the graph's elements, in groups in the order a user
defines them (or the program derives them): the limits that are defined, the load line, the operating point, and the
small-signal values at the operating point (when it is between two grid voltage tangents). Each group has a heading
and rows of (name, value). A group that has nothing to show is left out. The calculated rows also have an explanation
(`readout_info`), shown from the info icon beside the value. No Qt."""
from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from .. import strings as STR
from ..core.document import Document
from ..core.graph_type import GraphType
from ..core.electrical_limits import ELECTRICAL_LIMITS
from ..core.ac_load import AcSwing, plate_load_kohm
from ..core.load_line_model import LoadLine
from ..calc.tube_calc import SmallSignal, loaded_gain, small_signal

Rows = list[tuple[str, str]]


class Group(NamedTuple):
    """A heading of the readout and its rows (name, value)."""
    heading: str
    rows: Rows


Groups = list[Group]
Info = dict[str, str]  # the explanation of a calculated row, by the row's name


def _graph_type_rows(doc: Document) -> Rows:
    """The rows under the graph type's heading: a pentode's screen grid voltage (a triode has none)."""
    if doc.graph_type is None or not doc.graph_type.has_screen_grid or doc.screen_grid_V is None:
        return []

    return [(STR.READOUT_Ec2, STR.scaled(doc.screen_grid_V, STR.UNIT_VOLT))]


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
        return [(STR.READOUT_CONSTANT_CURRENT, STR.scaled(line.current_mA, STR.UNIT_MILLIAMP))]

    rows = [(STR.READOUT_Ra, STR.scaled(line.ra_kohm, STR.UNIT_KILOHM))]
    if line.has_cathode_resistor():
        rows.append((STR.READOUT_Rk, STR.scaled(line.rk_kohm, STR.UNIT_KILOHM)))

    rows.append((STR.READOUT_B_PLUS, STR.scaled(line.b_plus_V, STR.UNIT_VOLT)))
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
    triode = values.graph_type is GraphType.TRIODE  # (a pentode has no rp, mu or Zout rows: not reliable)
    rp_rows = [(STR.READOUT_rp, _optional(values.plate_resistance_kohm, _kilohms))] if triode else []
    mu_rows = [(STR.READOUT_mu, _optional(values.amplification_factor, STR.significant))] if triode else []
    zout_rows = [(STR.READOUT_Zout, _optional(values.output_impedance_kohm, _kilohms))] if triode else []
    return [(STR.READOUT_INTERPOLATED, STR.curves_between(values.grid_V_first, values.grid_V_second)),
            (STR.READOUT_Ec, STR.scaled(values.grid_bias_V, STR.UNIT_VOLT)),
            *rk_rows,
            *rp_rows,
            (STR.READOUT_gm, _optional(
                    values.transconductance_mA_per_V,
                    lambda v: STR.scaled(v, STR.UNIT_mA_PER_V))),
            *mu_rows,
            *zout_rows,
            (STR.READOUT_SMALL_SIGNAL_GAIN, _optional(values.small_signal_gain, STR.gain)),
            (STR.READOUT_SWING_GAIN, _optional(values.swing_gain, STR.gain))]


def _small_signal_rows(doc: Document, operating_preview: float | None) -> Rows:
    line = doc.load_line
    if line is None:
        return []

    plate_V = _operating_plate_V(line, operating_preview)
    values = None if plate_V is None else small_signal(line=line, plate_V=plate_V, graph_type=_graph_type(doc))
    return [] if values is None else small_signal_rows(values, with_rk=not line.has_cathode_resistor())


def _ac_swing(line: LoadLine, operating_preview: float | None) -> AcSwing | None:
    plate_V = _operating_plate_V(line, operating_preview)
    return None if plate_V is None else line.ac_swing(plate_V=plate_V)


def _graph_type(doc: Document) -> GraphType:
    """The document's graph type (a triode where none is chosen yet: only a document that was never imported)."""
    return doc.graph_type or GraphType.TRIODE


def _ac_gain(line: LoadLine, plate_V: float | None, graph_type: GraphType) -> float | None:
    values = None if plate_V is None else small_signal(line=line, plate_V=plate_V, graph_type=graph_type)
    return None if values is None else loaded_gain(values=values, line=line)


def _ac_rows(doc: Document, operating_preview: float | None) -> Rows:
    """The AC load line's rows: the load, Rac, where the line ends, the swing bounds, and (when the small-signal values
    can be calculated) the gain with the load. Nothing without an AC load line through an operating point."""
    line = doc.load_line
    if line is None or line.ac_load is None:
        return []

    values = _ac_swing(line, operating_preview)
    if values is None:
        return []

    rows = [(STR.READOUT_AC_RL, _kilohms(line.ac_load.rl_kohm))]
    if line.has_cathode_resistor():
        rows.append((STR.READOUT_AC_RK, STR.READOUT_YES if line.ac_load.rk_bypassed else STR.READOUT_NO))

    rows += [
            (STR.READOUT_AC_RAC, _kilohms(values.rac_kohm)),
            (STR.READOUT_AC_ZERO_V, STR.scaled(values.current_at_zero_V_mA, STR.UNIT_MILLIAMP)),
            (STR.READOUT_AC_PEAK, STR.READOUT_AC_PEAK_VALUE.format(
                    volts=STR.volts(values.peak_V),
                    ma=STR.milliamps(values.peak_mA)))]
    gain = _ac_gain(line, _operating_plate_V(line, operating_preview), _graph_type(doc))
    if gain is not None:
        rows.append((STR.READOUT_AC_GAIN, STR.gain(gain)))

    return rows


def graph_data_groups(doc: Document, operating_preview: float | None = None) -> Groups:
    """The groups of the readout, in display order; empty if there is nothing to show.
    `operating_preview` is the plate voltage where the operating point would go if the pointer clicked now (shown
    instead of the real operating point while one is being chosen)."""
    groups = [
            Group(heading=STR.READOUT_HEADING_LIMITS, rows=_limit_rows(doc)),
            Group(heading=STR.READOUT_HEADING_DC_LOAD_LINE, rows=_load_line_rows(doc)),
            Group(heading=STR.READOUT_HEADING_OPERATING, rows=_operating_rows(doc, operating_preview)),
            Group(heading=STR.READOUT_HEADING_SMALL_SIGNAL, rows=_small_signal_rows(doc, operating_preview)),
            Group(heading=STR.READOUT_HEADING_AC_LOAD, rows=_ac_rows(doc, operating_preview))]
    shown = [group for group in groups if group.rows]
    if doc.graph_type is None:
        return shown

    return [Group(heading=doc.graph_type.title, rows=_graph_type_rows(doc)), *shown]  # (first, even with no rows)


def _explained(text: str, numbers: str | None) -> str:
    """An explanation: what the value is and its formula, then the formula with the numbers put in (if there are
    any: a value that can't be calculated has none)."""
    return text if numbers is None else text + "\n" + numbers


def _plate_current_info(line: LoadLine, plate_V: float) -> str:
    if line.is_constant_current():
        return STR.READOUT_INFO_Ib_CONSTANT

    if line.has_cathode_resistor():
        rk_numbers = STR.READOUT_INFO_Ib_RK_NUMBERS.format(
                b_plus=STR.given(line.b_plus_V, STR.UNIT_VOLT),
                eb=STR.given(plate_V, STR.UNIT_VOLT),
                ra=STR.given(line.ra_kohm, STR.UNIT_KILOHM),
                rk=STR.given(line.rk_kohm, STR.UNIT_KILOHM),
                ib=STR.both_units(line.current_at(plate_V), STR.UNIT_MILLIAMP))
        return _explained(STR.READOUT_INFO_Ib_RK, rk_numbers)

    numbers = STR.READOUT_INFO_Ib_NUMBERS.format(
            b_plus=STR.given(line.b_plus_V, STR.UNIT_VOLT),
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

    swing_numbers = None if swing is None else STR.READOUT_INFO_SWING_GAIN_NUMBERS.format(
            eb_first=sig(values.plate_V_first),
            eb_second=sig(values.plate_V_second),
            ec_second=sig(values.grid_V_second),
            ec_first_after=after(values.grid_V_first),
            gain=STR.gain(swing))
    constant = values.ra_kohm is None
    info = {STR.READOUT_INTERPOLATED: STR.READOUT_INFO_INTERPOLATED,
            STR.READOUT_Ec: _explained(STR.READOUT_INFO_Ec, ec_numbers),
            STR.READOUT_Rk: _explained(STR.READOUT_INFO_Rk, rk_numbers),
            STR.READOUT_rp: _explained(STR.READOUT_INFO_rp, rp_numbers),
            STR.READOUT_gm: _explained(STR.READOUT_INFO_gm, gm_numbers),
            STR.READOUT_mu: _explained(STR.READOUT_INFO_mu, mu_numbers),
            STR.READOUT_Zout: _explained(
                    STR.READOUT_INFO_Zout_CONSTANT if constant else STR.READOUT_INFO_Zout,
                    zout_numbers),
            STR.READOUT_SMALL_SIGNAL_GAIN: _explained(
                    STR.READOUT_INFO_SMALL_SIGNAL_GAIN_PENTODE if pentode else STR.READOUT_INFO_SMALL_SIGNAL_GAIN,
                    gain_numbers),
            STR.READOUT_SWING_GAIN: _explained(STR.READOUT_INFO_SWING_GAIN, swing_numbers)}
    if pentode:
        for name in (STR.READOUT_rp, STR.READOUT_mu, STR.READOUT_Zout):
            del info[name]  # (not calculated for a pentode, so no rows)

    return info


def _ac_info(line: LoadLine, plate_V: float, graph_type: GraphType) -> Info:
    """The explanations of the AC load line's rows (empty without an AC load line through the operating point)."""
    ac = line.ac_load
    values = line.ac_swing(plate_V=plate_V)
    if ac is None or values is None:
        return {}

    sig = STR.significant
    ra = None if line.is_constant_current() else line.ra_kohm
    unbypassed = line.has_cathode_resistor() and not ac.rk_bypassed
    formula = STR.READOUT_AC_RL if ra is None else STR.AC_FORMULA_PARALLEL
    numbers = STR.AC_NUMBERS_LOAD.format(rl=sig(ac.rl_kohm)) if ra is None else STR.AC_NUMBERS_PARALLEL.format(
            ra=sig(ra),
            rl=sig(ac.rl_kohm))
    if unbypassed:
        formula += STR.AC_FORMULA_PLUS_RK
        numbers += STR.AC_NUMBERS_PLUS_RK.format(rk=sig(line.rk_kohm))
    rac = values.rac_kohm
    current = line.current_at(plate_V)
    info = {
            STR.READOUT_AC_RL: STR.READOUT_INFO_AC_RL,
            STR.READOUT_AC_RAC: _explained(
                    STR.READOUT_INFO_AC_RAC.format(formula=formula),
                    STR.READOUT_INFO_AC_RAC_NUMBERS.format(
                            numbers=numbers,
                            rac=STR.both_units(rac, STR.UNIT_KILOHM))),
            STR.READOUT_AC_ZERO_V: _explained(
                    STR.READOUT_INFO_AC_ZERO_V,
                    STR.READOUT_INFO_AC_ZERO_V_NUMBERS.format(
                            ib=sig(current),
                            eb=sig(plate_V),
                            rac=sig(rac),
                            current=STR.both_units(values.current_at_zero_V_mA, STR.UNIT_MILLIAMP))),
            STR.READOUT_AC_PEAK: _explained(
                    STR.READOUT_INFO_AC_PEAK,
                    STR.READOUT_INFO_AC_PEAK_NUMBERS.format(
                            eb=sig(plate_V),
                            ib=sig(current),
                            rac=sig(rac),
                            peak=sig(values.peak_V),
                            peak_ma=sig(values.peak_mA)))}
    if line.has_cathode_resistor():
        info[STR.READOUT_AC_RK] = STR.READOUT_INFO_AC_RK

    small = small_signal(line=line, plate_V=plate_V, graph_type=graph_type)
    gain = _ac_gain(line, plate_V, graph_type)
    if small is not None and gain is not None:
        plate_load = plate_load_kohm(ra_kohm=small.ra_kohm, rl_kohm=ac.rl_kohm)
        pentode_numbers = STR.READOUT_INFO_AC_GAIN_PENTODE_NUMBERS.format(
                gm=sig(small.transconductance_mA_per_V or 0.0),
                r=sig(plate_load),
                gain=STR.gain(gain))
        if graph_type is GraphType.PENTODE and unbypassed:
            info[STR.READOUT_AC_GAIN] = _explained(
                    STR.READOUT_INFO_AC_GAIN_PENTODE_UNBYPASSED,
                    STR.READOUT_INFO_AC_GAIN_PENTODE_UNBYPASSED_NUMBERS.format(
                            gm=sig(small.transconductance_mA_per_V or 0.0),
                            r=sig(plate_load),
                            rk=sig(line.rk_kohm),
                            gain=STR.gain(gain)))
        elif graph_type is GraphType.PENTODE:
            info[STR.READOUT_AC_GAIN] = _explained(STR.READOUT_INFO_AC_GAIN_PENTODE, pentode_numbers)
        elif unbypassed:
            gain_numbers = STR.READOUT_INFO_AC_GAIN_UNBYPASSED_NUMBERS.format(
                    mu=sig(small.amplification_factor or 0.0),
                    r=sig(plate_load),
                    rp=sig(small.plate_resistance_kohm or 0.0),
                    rk=sig(line.rk_kohm),
                    gain=STR.gain(gain))
            info[STR.READOUT_AC_GAIN] = _explained(STR.READOUT_INFO_AC_GAIN_UNBYPASSED, gain_numbers)
        else:
            gain_numbers = STR.READOUT_INFO_AC_GAIN_NUMBERS.format(
                    gm=sig(small.transconductance_mA_per_V or 0.0),
                    rp=sig(small.plate_resistance_kohm or 0.0),
                    r=sig(plate_load),
                    gain=STR.gain(gain))
            info[STR.READOUT_AC_GAIN] = _explained(STR.READOUT_INFO_AC_GAIN, gain_numbers)

    return info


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
    if _graph_type_rows(doc):
        info[STR.READOUT_Ec2] = STR.READOUT_INFO_Ec2

    line = doc.load_line
    if line is None:
        return info

    info.update(_load_line_info(line))
    plate_V = _operating_plate_V(line, operating_preview)
    if doc.axes is None or plate_V is None:
        return info

    info[STR.READOUT_Eb] = STR.READOUT_INFO_Eb
    info[STR.READOUT_Ib] = _plate_current_info(line, plate_V)
    values = small_signal(line=line, plate_V=plate_V, graph_type=_graph_type(doc))
    if values is not None:
        calculated = _small_signal_info(values)
        if line.has_cathode_resistor():
            calculated.pop(STR.READOUT_Rk, None)  # (the line's own Rk is explained in the Load Line group)

        info.update(calculated)

    info.update(_ac_info(line, plate_V, _graph_type(doc)))
    return info
