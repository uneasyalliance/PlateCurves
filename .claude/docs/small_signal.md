# Small-signal values at the operating point (`pcg/calc/tube_calc.py`, Qt-free)
Shown in the readout as the group "Small-Signal Values" (after Operating Point) whenever the operating point is between
two grid voltage tangents (`grid_rules.operating_between`; no extrapolation, user's decision). Following the choosing
of the operating point, the values follow the preview too (`graph_data_groups(operating_preview=)`).

Which tangents (user's decision): the DC load line's when it has a usable set (in order, the operating point between two
of them), otherwise the AC load line's if those are usable. The operating point is on both lines, so the same
interpolation along the AC line gives Ec, rp, gm and the rest (and Rk = -Ec / Ib for a line without a cathode
resistor); the crossing currents then are the AC line's (`swing_limits.ac_current`). This is what makes the values
available for a DC line, an AC load line and AC tangents, without any DC tangents (a line with Rk always has DC tangents
once it has an AC line: its operating point is calculated from them). `tube_calc._source` chooses; `SmallSignal.source`
(`LoadLineKind.DC` / `AC`) says which, and the explanation of the "Interpolated between:" row names the line (`{line}`:
"DC load line" or "AC load line") and, for the AC line, why (`READOUT_INFO_INTERPOLATED_AC`). The accuracy is a little
lower along the AC line: the tangents are extended farther to the operating point's plate voltage.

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
  (`.claude/docs/operating_point.md`, `pcg/core/operating_params.py`).
- rp = 1 / (slope0 + t (slope1 - slope0)) in kilohms (the slopes are in mA/V); "—" if the slope is not positive
- gm = (I0 - I1) / (grid_V0 - grid_V1), Ik = the plate current of curve k at Eb, from its tangent line:
  `load_line.current_at(plate_Vk) + slopek (Eb - plate_Vk)`
- mu = gm rp; Zout = rp in parallel with Ra (rp alone on a constant current line); small-signal gain = -gm Zout.
  The gain is per volt of Ec, the grid voltage measured from the cathode, not per volt at the stage's input: with a
  cathode resistor that is not bypassed the input is larger than Ec (the voltage across Rk is added, see
  `.claude/docs/swing_limits.md`), so the gain from the input is smaller. The explanation says so; the two are the same figure
  only with no cathode resistor or a bypassed one.
- swing gain = (output1 - output0) / (input1 - input0): the large-signal gain over the swing between the two curves,
  from the two crossings alone (the slopes are not used). The output is the plate voltage from ground and the input
  the grid voltage, each plus Rk x I for an Rk the signal passes through (`SmallSignal.swing_rk_kohm`, and the line's
  currents at the crossings, `CurveCrossing.line_current_mA`); without one it is simply plate_V over grid_V (`STR.READOUT_INFO_SWING_GAIN_RK` says it
  otherwise). The small-signal gain stays per volt of Ec, as the formula says; a big difference from the gain it is compared with
  points at a badly placed tangent or strongly curved characteristics. Which gain that is depends on the line the
  tangents are on (`SmallSignal.source`): the small-signal gain for the DC line's tangents, the loaded gain for the AC
  line's, because the swing is then read along the AC load line (`STR.READOUT_INFO_SWING_GAIN_AC`)
- "Interpolated between:" lists the two grid voltages used, so the basis is visible.
A value that can't be calculated shows "—" (`STR.READOUT_UNAVAILABLE`). Numbers have three significant figures, no
exponent (`STR.significant`); the gain wording is `STR.gain`.

Tests: `tests/test_tube_calc.py` uses an ideal triode (mu 20, rp 10 k) where every value is known exactly.
The Rk row is left out when the load line has its own cathode resistor (`LoadLine.rk_kohm`, see `.claude/docs/operating_point.md`):
there is only one Rk, and the operating point of such a line is where -Ec = Rk * Ib. The values here still use Ra alone
(Zout, the gains assume a bypassed Rk).
Next (open): the AC load line, and the unbypassed gain with Rk.

Also kept in `SmallSignal`, for the explanations and the drawing: `plate_V` (the operating point), `curves` (the two
`CurveCrossing`s, the higher grid voltage first: `grid_V`, the crossing's `plate_V`, the curve's `current_mA` at Eb and
`line_current_mA` at the crossing), `fraction` (t), `slope_mA_per_V` (interpolated) and `ra_kohm` (None for a constant
current line).

Interpolated tangent (`OverlayRenderer._draw_interpolated_tangent`): a dashed line (`style.dashed_cosmetic_pen`, dash and gap equal: `style.EVEN_DASH`) in the tangents'
blue through the operating point, with the interpolated slope, drawn like the placed tangents (same length, 8% of the
image height, same width at any zoom, `Z_GRID_TICK`), and, when the grid voltage labels are shown, labelled with Ec at its
upper end. Drawn whenever the small-signal group is shown (also for the preview while choosing the point), not when the
slope is not positive. It is not hit-tested (nothing can be picked or moved there).

Info icons: every row has one (see `.claude/docs/side_panel.md`); `graph_data.readout_info` builds the explanation
(`STR.READOUT_INFO_*`: meaning and formula, then the formula with the numbers in it; `STR.operand` brackets a negative
number that follows an operator, so the templates have a field for each use, e.g. `ec_first` and `ec_first_after`).

Units (`STR.scaled`, `STR.volts` / `milliamps` / `watts` / `kilohms`, `_LADDERS` in `strings/domain.py`): ONE rule for every
electrical quantity shown anywhere (readout, tags on the graph, status messages, tooltips, the pointer's V / I readout,
popup hints and warnings): 3 significant figures, in the unit where the number is from 1 to 1000. Volts µV / mV / V / kV,
currents nA / µA / mA / A, resistances mΩ / Ω / kΩ / MΩ, watts µW / mW / W / kW, mA/V as nA/V / µA/V / mA/V / A/V (a number
that rounds to 1000 is 1 of the next unit up; only the top of a ladder shows 1000); zero and gains stay as
they are. There are no exceptions (entered values, ranges, Eb and Ib follow it too; stored values stay exact, only the
text rounds). The unit "A" is allowed in the strings although it is also the gain's symbol (`AMBIGUOUS_UNITS` in
`tests/test_strings.py`). In the info texts the operands of a formula stay in the units they are calculated in
(`STR.given`), and the result also names the better unit when there is one: "Rk = -(-3) / 8 = 0.375 kΩ (375 Ω)"
(`STR.both_units`).

Input: every number box (`dialogs.number_edit`, `NumberValidator`) accepts only a sign, digits and a decimal point, with
at most 3 significant figures (`geometry._significant_digits`: from the first digit that is not 0 to the last; the key
that would make a fourth is not accepted, nothing is shown), so what is entered is shown back exactly. A box that opens
with a longer prefilled number keeps it; editing around it is blocked until it is valid.

Pentode graphs (`Document.graph_type`, chosen at import; `small_signal(..., graph_type)`): rp, mu and Zout are not
calculated, because they are not reliable, so their rows and explanations are left out. The unloaded "Small-signal
gain" is the usual approximation A = -gm x Ra (no figure for a constant current line), the loaded gain is -gm x R, or
-gm x R / (1 + gm x Rk) with an Rk that is not bypassed. gm, Ec, Rk and the swing gain are as for a triode. The
interpolated tangent (its slope gives rp) is not drawn on a pentode graph, and the visibility popup has no
item for it (the grid labels then need the grid tangents alone).

Loaded gain (`tube_calc.loaded_gain`, shown in the "AC Load Line" group once an AC load line exists): the same formula
with the plate load Ra replaced by Rac's parallel part (Ra || RL); with an unbypassed Rk the gain is degenerated by it.
A constant current load line has no Ra, so the plate load is RL alone and the explanation says that instead of naming
Ra (`STR.READOUT_INFO_AC_GAIN_CURRENT`, and the pentode's).
