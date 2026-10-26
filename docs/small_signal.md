# Small-signal values at the operating point (`pcg/tube_calc.py`, Qt-free)
Shown in the readout as the group "Small-Signal Values" (after Operating Point) whenever the operating point is between
two grid voltage tangents (`grid_rules.operating_between`; no extrapolation, user's decision). Following the choosing
of the operating point, the values follow the preview too (`graph_data_groups(operating_preview=)`).

Decisions (user's): only the two tangents that bracket the operating point are used (more tangents may be entered; they
are for later large-signal features such as distortion); gains are shown as the unitless factor and in dB on ONE line
("-32.5 (30.2 dB)", decibels of the size, the sign says the stage inverts); the gain is called "Unloaded gain" (no load
but the load line's own Ra). Display uses the American tube-era (RCA, 1960s) abbreviations, plain letters without
subscripts: Eb, Ib (plate voltage and current), Ec (grid bias), rp, gm, mu (shown as the Greek letter), Zout, Ra (the
load resistor). The code uses descriptive names (`grid_bias_V`, `plate_resistance_kohm`, `transconductance_mA_per_V`,
`amplification_factor`, `output_impedance_kohm`, `unloaded_gain`, `gain_from_curves`); "plate" stays the app's word for
now. The abbreviations are only label text (`STR.READOUT_*`).

Maths (see the module docstring), with tangent 0 the one with the lower plate voltage (the higher grid voltage) and
t = (Eb - plate_V0) / (plate_V1 - plate_V0):
- Ec = grid_V0 + t (grid_V1 - grid_V0)
- rp = 1 / (slope0 + t (slope1 - slope0)) in kilohms (the slopes are in mA/V); "—" if the slope is not positive
- gm = (I0 - I1) / (grid_V0 - grid_V1), Ik = the plate current of curve k at Eb, from its tangent line:
  `load_line.current_at(plate_Vk) + slopek (Eb - plate_Vk)`
- mu = gm rp; Zout = rp in parallel with Ra (rp alone on a constant current line); unloaded gain = -gm Zout
- gain from curves = (plate_V1 - plate_V0) / (grid_V1 - grid_V0): from the two crossings alone; it should be close to
  the unloaded gain (a check on the tangents)
- "Between curves" lists the two grid voltages used, so the basis is visible.
A value that can't be calculated shows "—" (`STR.READOUT_UNAVAILABLE`). Numbers have three significant figures, no
exponent (`STR.significant`); the gain wording is `STR.gain`.

Tests: `tests/test_tube_calc.py` uses an ideal triode (mu 20, rp 10 k) where every value is known exactly.
Next (open): cathode resistor bias (Rk = |Ec| / Ib, the shifted load line, the unbypassed gain) builds on Ec.
