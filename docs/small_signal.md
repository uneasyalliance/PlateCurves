# Small-signal values at the operating point (`pcg/tube_calc.py`, Qt-free)
Shown in the readout as the group "Small-Signal Values" (after Operating Point) whenever the operating point is between
two grid voltage tangents (`grid_rules.operating_between`; no extrapolation, user's decision). Following the choosing
of the operating point, the values follow the preview too (`graph_data_groups(operating_preview=)`).

Decisions (user's): only the two tangents that bracket the operating point are used (more tangents may be entered; they
are for later large-signal features such as distortion); gains are shown as the unitless factor and in dB on ONE line
("-32.5 (30.2 dB)", decibels of the size, the sign says the stage inverts); the gains are called "Small-signal gain"
(the usual figure, from gm and rp; unloaded: no load but the load line's own Ra) and "Swing gain" (over the swing between
the two curves). The row that says which curves are used is "Interpolated between:". Display uses the American tube-era (RCA, 1960s) abbreviations, plain letters without
subscripts: Eb, Ib (plate voltage and current), Ec (grid bias), rp, gm, mu (shown as the Greek letter), Zout, Ra (the
load resistor). The code uses descriptive names (`grid_bias_V`, `plate_resistance_kohm`, `transconductance_mA_per_V`,
`amplification_factor`, `output_impedance_kohm`, `small_signal_gain`, `swing_gain`); "plate" stays the app's word for
now. The abbreviations are only label text (`STR.READOUT_*`).

Maths (see the module docstring), with tangent 0 the one with the lower plate voltage (the higher grid voltage) and
t = (Eb - plate_V0) / (plate_V1 - plate_V0):
- Ec = grid_V0 + t (grid_V1 - grid_V0)
- Rk = -Ec / Ib, Ib = the load line's current at Eb (the "cathode resistor" of self-bias); "—" unless Ec is below zero (operating points at or above 0 V grid are refused, but a loaded file may have one)
  and Ib above. Row "Rk" comes right after Ec. The operating point can also be set from a value of Rk, Ib or Ec
  (`docs/operating_point.md`, `pcg/operating_params.py`).
- rp = 1 / (slope0 + t (slope1 - slope0)) in kilohms (the slopes are in mA/V); "—" if the slope is not positive
- gm = (I0 - I1) / (grid_V0 - grid_V1), Ik = the plate current of curve k at Eb, from its tangent line:
  `load_line.current_at(plate_Vk) + slopek (Eb - plate_Vk)`
- mu = gm rp; Zout = rp in parallel with Ra (rp alone on a constant current line); small-signal gain = -gm Zout
- swing gain = (plate_V1 - plate_V0) / (grid_V1 - grid_V0): the large-signal gain over the swing between the two
  curves, from the two crossings alone (the slopes are not used); it should be close to the small-signal gain, so a big
  difference points at a badly placed tangent or strongly curved characteristics
- "Interpolated between:" lists the two grid voltages used, so the basis is visible.
A value that can't be calculated shows "—" (`STR.READOUT_UNAVAILABLE`). Numbers have three significant figures, no
exponent (`STR.significant`); the gain wording is `STR.gain`.

Tests: `tests/test_tube_calc.py` uses an ideal triode (mu 20, rp 10 k) where every value is known exactly.
The Rk row is left out when the load line has its own cathode resistor (`LoadLine.rk_kohm`, see `docs/operating_point.md`):
there is only one Rk, and the operating point of such a line is where -Ec = Rk * Ib. The values here still use Ra alone
(Zout, the gains assume a bypassed Rk).
Next (open): the AC load line, and the unbypassed gain with Rk.

Also kept in `SmallSignal`, for the explanations and the drawing: `plate_V` (the operating point), `plate_V_first/second`
(the crossings), `fraction` (t), `slope_mA_per_V` (interpolated), `current_first_mA/second_mA` (each curve's current at
Eb) and `ra_kohm` (None for a constant current line).

Interpolated tangent (`OverlayRenderer._draw_interpolated_tangent`): a dashed line (`style.dashed_pen`, dash and gap equal: `style.EVEN_DASH`) in the tangents'
blue through the operating point, with the interpolated slope, drawn like the placed tangents (same length, 8% of the
image height, same width at any zoom, `Z_GRID_TICK`), and, when the grid voltage labels are shown, labelled with Ec at its
upper end. Drawn whenever the small-signal group is shown (also for the preview while choosing the point), not when the
slope is not positive. It is not hit-tested (nothing can be picked or moved there).

Info icons: every row has one (see `docs/side_panel.md`); `graph_data.readout_info` builds the explanation
(`STR.READOUT_INFO_*`: meaning and formula, then the formula with the numbers in it; `STR.operand` brackets a negative
number that follows an operator, so the templates have a field for each use, e.g. `ec_first` and `ec_first_after`).

Units (`STR.scaled`, `STR.volts` / `milliamps` / `watts` / `kilohms`, `_LADDERS` in `STR/domain.py`): ONE rule for every
electrical quantity shown anywhere (readout, tags on the graph, status messages, tooltips, the pointer's V / I readout,
popup hints and warnings): 3 significant figures, in the unit where the number is from 1 to 1000. Volts µV / mV / V / kV,
currents nA / µA / mA / A, resistances mΩ / Ω / kΩ / MΩ, watts µW / mW / W / kW, mA/V as nA/V / µA/V / mA/V / A/V (a number
that rounds to 1000 is 1 of the next unit up; only the top of a ladder shows 1000); zero and gains stay as
they are. There are no exceptions (typed values, ranges, Eb and Ib follow it too; stored values stay exact, only the
text rounds). The unit "A" is allowed in the strings although it is also the gain's symbol (`AMBIGUOUS_UNITS` in
`tests/test_strings.py`). In the info texts the operands of a formula stay in the units they are calculated in
(`STR.given`), and the result also names the better unit when there is one: "Rk = -(-3) / 8 = 0.375 kΩ (375 Ω)"
(`STR.both_units`).

Input: every number box (`dialogs.number_edit`, `NumberValidator`) accepts only a sign, digits and a decimal point, with
at most 3 significant figures (`geometry.significant_digits`: from the first digit that is not 0 to the last; the key
that would make a fourth is not accepted, nothing is shown), so what is typed is shown back exactly. A box that opens
with a longer prefilled number keeps it; typing around it is blocked until it is valid.

## Triode model (`pcg/triode_model.py`, Qt-free; first pass)
- A rough model for placing and showing things, not for calculation: `Ip = K (Vg + Vp/mu)^X` (Child-Langmuir with a
  different exponent). `EXPONENT` X = 1.4 is a fixed constant (Norman Koren, "Improved vacuum tube models for SPICE
  simulations", https://normankoren.com/Audio/Tubemodspice_article.html: typically 1.3 to 1.4; the textbook 3/2 is only
  an average). `fit(first, second, current_first, current_second)` finds mu and K from the two tangents that bracket the
  operating point (each gives Vg, Vp, Ip and the slope: four numbers for two unknowns; a log-spaced search over mu with
  K from the current errors, then golden-section refinement); None if a slope or current is not positive.
- `model_tangent(line, plate_V) -> ModelTangent | None`: the grid voltage and slope of the curve through the operating
  point, `Vg = (Ip/K)^(1/X) - Vp/mu`, `gp = X K (Vg + Vp/mu)^(X-1) / mu`; no extrapolation, like `small_signal`.
- Not used for the readout or drawn: it was tried (a second, green dashed tangent beside the interpolated one). The
  linear interpolation is already within about 0.5% in slope and under 1% of the grid step in Ec on exact curves, is
  exact at the placed tangents, and agreed with the model to 0.002 V on an ECC83 chart, whereas a fit to both tangents
  does not reproduce either tangent's slope exactly (4% off at the 0 V end there). So it is for rough uses only:
  `predict_crossing` (where the model puts the next curve on the load line) was tried for the first guess of the next
  gauge in a marking sequence and replaced by a plain shrinking gap (docs/grid_tangents.md); it is not used now.
  `expected_grid_V` (the grid voltage the model expects for a point) is used to question a typed grid voltage that
  does not fit the curves around (docs/grid_tangents.md). Tests:
  `tests/test_triode_model.py` (exact curves with mu 20, X = EXPONENT).
