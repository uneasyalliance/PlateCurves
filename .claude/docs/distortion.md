# Distortion estimate (`pcg/calc/distortion.py`, `pcg/presentation/distortion_data.py`, Qt-free)
An estimate of the harmonic distortion of the stage for a sine wave at a chosen level, from the grid voltage tangents of
the DYNAMIC load line (the AC load line if there is one, else the DC line; see `.claude/docs/swing_limits.md`). Shown in the
readout as the group "Distortion" (last, after Swing Limits). Only an estimate: the tangents are read from a drawing, and
the numbers are shown with two significant figures.

It is possible (`possible`, `graph_data.distortion_possible`) when the dynamic line has at least 3 grid voltage tangents
(`MIN_POINTS`; a straight line has no distortion), the operating point is between the outermost ones, and the swing limits
give a swing; otherwise the menu item is grayed out. The group itself also needs a test level (`estimate`).

The curve (`_transfer`): each tangent is a point of the stage's transfer curve: the input voltage (the grid voltage plus,
for an Rk that is not bypassed, the voltage across it: `swing_limits.input_at`) and the output voltage there (the
plate voltage from ground, `swing_limits.output_at`). The operating point is not one of the points. A polynomial of the output voltage change against the input voltage change is
fitted through them: degree = the number of points - 1, at most `MAX_DEGREE` = 4, so 3 points give a parabola (H2 only),
4 a cubic (H2, H3), 5 an exact fourth degree curve (H2 to H4); more than 5 points are fitted in the least squares sense
(normal equations, scaled so that they stay well conditioned). A polynomial of degree d has harmonics up to the d-th and
no others, so the harmonics the tangents can't show are left out of the readout, not shown as zero.

The sine wave (`_analyze`): a sine wave of a given input peak is put through the polynomial at `SAMPLES` points per
period and split into harmonics (a sine and a cosine part each, an `OutputHarmonic` with its `peak`: even harmonics come out as cosines). The output level is
the peak of the FUNDAMENTAL; the large-signal gain is the fundamental over the input peak (signed: minus = inverting).
The input peak is the stage's input (`swing_limits.input_at`: the grid voltage plus the voltage across a cathode
resistor that is not bypassed), so with such a resistor this gain stays below the small-signal value of
`.claude/docs/small_signal.md`, which is per volt of Ec, however small the level; without one a small level brings the two
together. Each harmonic is a part of the fundamental; THD is the square root of the sum of their squares (only the
harmonics shown).

The level (`SignalLevel` in `pcg/core/signal_level.py`): side (input or output), kind (peak or RMS, a sine wave:
peak = RMS x 1.414) and a value above zero. `Document.distortion_level`, None = not set. There is NO default level: until
the user sets one the Distortion group is not shown (only what can be calculated is), and the instructions section says
"Set the distortion test level..." (`HINT_DISTORTION_LEVEL`, in `idle_hint` once `distortion_possible`: it replaces the
usual last hint). An output level is turned into the input peak
by bisection (`_input_peak_for_output`; it assumes the fundamental rises with the input over the range, which holds for
these nearly straight fits but is not checked, RI#6). The fit solves its normal equations by Gaussian elimination
(`_solve`); the tangents' input voltages are all different (the grid voltage strictly falls along the line), so the
matrix is only singular when two are nearly equal (`SINGULAR_PIVOT`, RI#3; a hand-edited file): then nothing is estimated. A level beyond the swing limits (the input peak above `SwingLimits.input_peak_V`,
or an output the largest input can't give) would clip: `Estimate.distortion` is None, and the readout shows only the row
"Test level: beyond the swing limits" (its explanation gives the largest levels).

Readout rows (`distortion_data.rows`, explanations `info`): Input level, Output level (each as "x V pk (y V rms)"), Large-signal
gain, 2nd / 3rd / 4th harmonic (as many as the tangents allow) and THD (percent, `STR.percent`). Each explanation says
the level that was set and the harmonics' say how many tangents the polynomial was fitted
through and how to get more harmonics. `graph_data.distortion_estimate(doc, preview, level)` is the one place the estimate
is made (the groups, the explanations and the popup all use it; `level` tries another level than the document's).

Setting the level: Load Line > "Distortion test level..." (`LoadLineTool.ask_distortion_level`, enabled by
its menu entry's `enabled`, from `distortion_available()`). The popup (`pcg/ui/level_dialog.ask_signal_level`) is an
instruction ("Enter the test level in any one box. The others are calculated from it.") over four number boxes (at most
3 significant figures, like all number boxes) in two columns: the input's peak and RMS at the left, the output's at the
right (`distortion_data.level_in_box`: 0 input peak, 1 input RMS, 2 output peak, 3 output RMS). Editing one makes it THE
box (the one edited last; all four stay enabled, so any can be edited next): the other three show what the number comes to (`distortion_data.level_boxes(estimate)`: the
four texts and a warning); they come back to their starting texts when the box is cleared or changed back. The box being edited keeps its text while it has the focus; when it loses the focus (`_LostFocus`) it is filled in like the others, so a cleared box that is left shows its value again. The output
is the peak of the fundamental, as everywhere here. Beyond the swing limits the level is still accepted: the warning
(`DIST_TOO_LARGE_WARNING`, red, under the boxes) gives the largest levels, and only what is known is filled in (an input
level gives no output boxes, an output level no input boxes; `.claude/docs/warnings.md`). OK is refused only while no box holds a
number above zero (a popup opened on a level and left unchanged returns that level). The boxes start with the level in
use (all four filled in), or empty when there is none; "Remove level" (only when there is one) removes it. A change
gets a status message (it changes the data of the graph); cancelling or the same level again changes nothing.
The level is saved in the file as `distortion_level` (`.claude/docs/file_formats.md`).

Tests: `tests/test_distortion.py` (a made-up fourth degree curve with hand-calculated harmonics, an ideal triode that has
none, the levels, the readout, the file, the command with a fake popup); the popup itself is in `tests_qt/test_real_qt.py`.
Not done (later): power stages (output power, efficiency, dissipation), a screen voltage other than the curves'.
