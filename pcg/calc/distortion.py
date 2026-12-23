#
#  distortion.py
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

"""An estimate of the distortion of the stage for a sine wave at a chosen level. No Qt.

The grid voltage tangents of the dynamic load line (see swing_limits) are points of the stage's transfer curve: each
says which input voltage gives which output voltage (the plate voltage from ground, see swing_limits.output_at). A
polynomial is fitted through them (the input voltage around the operating point against the output voltage around it;
degree 4 at most, and at most one less than the number
of points, so that three points give a parabola and five an exact fourth degree curve; more than five are fitted in
the least squares sense). The operating point is not one of the points. A sine wave at the input is put through the
polynomial and split into its harmonics (a polynomial of degree d gives harmonics up to the d-th, and no others).

This is an estimate: the tangents are read from a drawing, the curve between them is a polynomial, and the stage is
taken as having no frequency dependence, no grid current and no plate resistance changes beyond what the tangents show.
It is not calculated for a level beyond the swing limits (the signal would be clipped: swing_limits)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import NamedTuple

from ..core.signal_level import LevelSide, SignalLevel
from .swing_limits import DynamicLine, input_at, output_at, swing_limits

# RI#3: a pivot this small means the fit's matrix is singular (its entries are sums of powers of the inputs scaled to at
# most 1, so a sound one is far above this)
SINGULAR_PIVOT = 1e-12
MAX_DEGREE = 4  # the highest degree of the polynomial (so the highest harmonic estimated)
MIN_DISTORTION_TANGENTS = 3  # the fewest tangents with which there is anything to estimate (a straight line has no distortion)
SAMPLES = 64  # points per period of the sine wave (many more than the harmonics need: the result is exact)
_SEARCH_STEPS = 60  # halvings when looking for the input level that gives an output level
_TOLERANCE = 1e-9  # (relative) how much a level may be over the limit and still count as being at it


@dataclass(frozen=True)
class Transfer:
    """The fitted transfer curve: output voltage change = sum of coefficients[k] * (input voltage change) ** k."""
    coefficients: tuple[float, ...]  # from the constant term up; its length is the degree + 1
    degree: int


class OutputHarmonic(NamedTuple):
    """One harmonic of the output: the sine and cosine parts of its wave, in volts.

    With theta the angle of the sine wave at the input (input = A * sin(theta)), harmonic k of the output is
    sine * sin(k * theta) + cosine * cos(k * theta). That is one sine wave of k times the input's frequency, shifted in
    phase; its peak is sqrt(sine ** 2 + cosine ** 2)."""
    sine: float
    cosine: float

    @property
    def peak(self) -> float:
        return math.hypot(self.sine, self.cosine)


@dataclass(frozen=True)
class Distortion:
    """What a sine wave at the input of this peak turns into at the output."""
    input_peak_V: float  # the peak of the sine wave at the input: the grid voltage plus that across an unbypassed Rk
    output_peak_V: float  # the peak of the fundamental at the output (from ground)
    gain: float  # the large-signal gain: the output over the input (minus: it inverts)
    harmonics: tuple[float, ...]  # H2, H3, ... up to the degree: each as a fraction of the fundamental
    thd: float  # all of them together, as a fraction of the fundamental


@dataclass(frozen=True)
class Estimate:
    """The distortion at the level the user set."""

    level: SignalLevel  # the level the user set
    limit_input_peak_V: float  # the largest input level (peak) the swing limits allow ...
    limit_output_peak_V: float  # ... and the largest output swing (peak)
    input_peak_V: float | None  # the level at the input (peak); None if the level is too large for it to be known
    distortion: Distortion | None  # None if the level is too large (beyond the swing limits)

    def too_large(self) -> bool:
        return self.distortion is None


def _solve(matrix: list[list[float]], right: list[float]) -> list[float] | None:
    """Solve the linear equations (Gaussian elimination with the largest pivot first); None if they are singular."""
    size = len(right)

    # each equation as one row: its coefficients, then its right side
    rows = [[*row, value] for row, value in zip(matrix, right)]
    for column in range(size):
        # the row (of those not yet used) with the largest value in this column becomes the pivot row: dividing by the
        # largest value keeps rounding errors from growing
        pivot = max(range(column, size), key=lambda r: abs(rows[r][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]

        # RI#3: the input voltages of the points are all different (see `TangentSet.calculable`), but two can be so
        # nearly equal (from a hand-edited file) that there is no usable fit
        if abs(rows[column][column]) <= SINGULAR_PIVOT:
            return None

        # elimination: subtract the multiple of the pivot row from each row below that makes its value in this column 0
        for r in range(column + 1, size):
            factor = rows[r][column] / rows[column][column]
            for c in range(column, size + 1):
                rows[r][c] -= factor * rows[column][c]

    # back substitution: the last row now has one unknown, the row above it one more, and so on; so solve from the
    # bottom up, putting in the values already found
    result = [0.0] * size
    for r in range(size - 1, -1, -1):
        known = sum(rows[r][c] * result[c] for c in range(r + 1, size))
        result[r] = (rows[r][size] - known) / rows[r][r]

    return result


def _fit(xs: list[float], ys: list[float], degree: int) -> list[float] | None:
    """The coefficients (constant term first) of the polynomial that fits the points best (in the least squares sense:
    exactly through them if there are degree + 1); None if no single polynomial does."""

    # work with u = x / scale, at most 1 in size, so that the high powers stay close to 1 and the equations are
    # well conditioned
    scale = max(abs(x) for x in xs) or 1.0
    us = [x / scale for x in xs]
    size = degree + 1

    # least squares: we want the coefficients c that make sum((y - sum(c[k] * u ** k)) ** 2) over the points smallest.
    # Setting the derivative by each c[k] to 0 gives the "normal equations" (V' V) c = V' y, where V[i][k] = u[i] ** k
    # and V' is V transposed. Element (row, column) of V' V is the sum of u ** (row + column), and element row of V' y
    # is the sum of y * u ** row
    normal = [[sum(u ** (row + column) for u in us) for column in range(size)] for row in range(size)]
    right = [sum(y * u ** row for u, y in zip(us, ys)) for row in range(size)]
    solved = _solve(normal, right)
    if solved is None:
        return None

    # back to x: the coefficient of u ** k is c[k] * scale ** k
    return [value / scale ** k for k, value in enumerate(solved)]


def _transfer(dynamic: DynamicLine, plate_V: float) -> Transfer | None:
    """The fitted transfer curve of the line around the operating point: the output voltage change as a polynomial of
    the input voltage change (None with fewer than MIN_DISTORTION_TANGENTS tangents, or with tangents too close together to fit)."""

    tangents = dynamic.tangents

    # too few tangents to show any bending of the curve
    if len(tangents) < MIN_DISTORTION_TANGENTS:
        return None

    # x of each point: the input voltage at the tangent (the grid voltage, plus the voltage across an unbypassed
    # cathode resistor), from that at the operating point. Only the tangents' places are used, not their slopes
    here = input_at(dynamic, plate_V)
    xs = [input_at(dynamic, tangent.plate_V) - here for tangent in tangents]

    # all at one input voltage: there is no curve to fit
    if max(xs) - min(xs) <= 0:
        return None

    # n points fix a polynomial of degree n - 1; with more points than MAX_DEGREE + 1 it is a best fit
    degree = min(MAX_DEGREE, len(tangents) - 1)

    # y of each point: the output voltage (the plate voltage from ground), from that at the operating point. The
    # operating point is not one of the points, so the constant term need not be 0; it only shifts the output's
    # average and changes no harmonic
    output_here = output_at(dynamic, plate_V)
    coefficients = _fit(
            xs=xs,
            ys=[output_at(dynamic, tangent.plate_V) - output_here for tangent in tangents],
            degree=degree)
    if coefficients is None:
        return None

    return Transfer(coefficients=tuple(coefficients), degree=degree)


def _output_harmonics(curve: Transfer, input_peak_V: float) -> list[OutputHarmonic]:
    """The parts of the output's harmonics 1 to the degree for a sine wave of this input peak."""

    # SAMPLES equally spaced angles theta over one period of the input sine wave
    angles = [2.0 * math.pi * n / SAMPLES for n in range(SAMPLES)]

    # the output at each angle: the input x = A * sin(theta), with A the input peak, put through the polynomial
    outputs = []
    for angle in angles:
        x = input_peak_V * math.sin(angle)
        outputs.append(sum(c * x ** k for k, c in enumerate(curve.coefficients)))

    # pick out each harmonic k with a discrete Fourier sum:
    #     sine = 2 / SAMPLES * sum(y * sin(k * theta)), and cosine the same with cos
    # This is exact, not an approximation: the output has no harmonic above the degree. For degree 4 with
    # coefficients c0 .. c4, the parts that are not 0 are:
    #     harmonic 1, sine:   c1 * A + 3/4 * c3 * A ** 3
    #     harmonic 2, cosine: -(c2 * A ** 2 + c4 * A ** 4) / 2
    #     harmonic 3, sine:   -c3 * A ** 3 / 4
    #     harmonic 4, cosine: c4 * A ** 4 / 8
    parts = []
    for order in range(1, curve.degree + 1):
        sine = 2.0 / SAMPLES * sum(y * math.sin(order * a) for y, a in zip(outputs, angles))
        cosine = 2.0 / SAMPLES * sum(y * math.cos(order * a) for y, a in zip(outputs, angles))
        parts.append(OutputHarmonic(sine=sine, cosine=cosine))

    return parts


def _fundamental_V(curve: Transfer, input_peak_V: float) -> float:
    """The peak of the output's fundamental (harmonic 1) for a sine wave at the input of this peak. It names the
    function of the input peak that `_input_peak_for_output` searches."""
    return _output_harmonics(curve, input_peak_V)[0].peak


def _analyze(curve: Transfer, input_peak_V: float) -> Distortion | None:
    """The distortion for a sine wave at the input of this peak (None if there is no output)."""
    parts = _output_harmonics(curve, input_peak_V)
    first = parts[0].peak

    # no signal in, or none out: nothing to compare with
    if input_peak_V <= 0 or first <= 0:
        return None

    # each harmonic from the 2nd on, as a fraction of the fundamental
    harmonics = tuple(part.peak / first for part in parts[1:])
    return Distortion(
            input_peak_V=input_peak_V,
            output_peak_V=first,
            # the sine part (in phase with the input), so it keeps its sign: minus means the stage inverts
            gain=parts[0].sine / input_peak_V,
            harmonics=harmonics,
            # total harmonic distortion: the square root of the sum of the squares of the harmonics' fractions
            thd=math.sqrt(sum(h * h for h in harmonics)))


def _input_peak_for_output(curve: Transfer, output_peak_V: float, most_V: float) -> float | None:
    """The input peak that gives this output peak (of the fundamental), by bisection; None if even `most_V` at the input
    gives less."""

    # the largest input allowed doesn't reach the wanted output (beyond rounding): there is no answer
    if _fundamental_V(curve, most_V) < output_peak_V * (1.0 - _TOLERANCE):
        return None

    # bisection: the input looked for is between low and high. RI#6: this assumes the fundamental rises with the
    # input peak over 0 .. most_V. That holds for the transfer curves met here (fitted through tangents on one side
    # of cutoff and grid current, nearly straight over the swing), but is not checked: on a curve where it fails,
    # the answer is one of the input peaks that give the output, not necessarily the smallest
    low, high = 0.0, most_V
    for _ in range(_SEARCH_STEPS):
        # halve the range: keep the half in which the fundamental passes output_peak_V
        middle = (low + high) / 2.0
        if _fundamental_V(curve, middle) < output_peak_V:
            low = middle
        else:
            high = middle

    # after _SEARCH_STEPS halvings the range is as narrow as the numbers can tell apart
    return (low + high) / 2.0


def possible(dynamic: DynamicLine, plate_V: float, onset_V: float) -> bool:
    """True if the distortion can be estimated at the operating point for some level (see `estimate`)."""

    # needed: a curve can be fitted, the operating point is between the outermost tangents (else there are no swing
    # limits), and there is room to swing both at the input and at the output
    swing = swing_limits(dynamic=dynamic, plate_V=plate_V, onset_V=onset_V)
    return (_transfer(dynamic, plate_V) is not None
            and swing is not None
            and swing.input_peak_V > 0
            and swing.peak_V > 0)


def estimate(dynamic: DynamicLine, plate_V: float, onset_V: float, level: SignalLevel) -> Estimate | None:
    """The distortion at the operating point for the level.
    None where nothing can be estimated: too few tangents, the operating point outside them, or no swing. With a level
    beyond the swing limits, the result has the limits but no distortion."""

    # how far the signal can swing before it is clipped, and the curve that turns input into output
    swing = swing_limits(dynamic=dynamic, plate_V=plate_V, onset_V=onset_V)
    curve = _transfer(dynamic, plate_V)
    if (swing is None
        or curve is None
        or swing.input_peak_V <= 0
        or swing.peak_V <= 0):
        return None

    # the largest input peak before the signal is clipped
    most_input = swing.input_peak_V
    # the level becomes a peak at the input ...
    if level.side is LevelSide.INPUT:
        # ... an input level directly (an RMS value times the square root of 2) ...
        input_peak: float | None = level.peak_V()
    else:
        # ... an output level by searching the curve for the input that gives it
        input_peak = _input_peak_for_output(curve=curve, output_peak_V=level.peak_V(), most_V=most_input)

    # too large: an output that even most_input does not reach, or an input above most_input (beyond rounding)
    if (input_peak is None
        or input_peak > most_input * (1.0 + _TOLERANCE)):
        distortion = None
    else:
        # split the output at this input peak into its harmonics
        distortion = _analyze(curve, input_peak)

    return Estimate(
            level=level,
            limit_input_peak_V=most_input,
            limit_output_peak_V=swing.peak_V,
            input_peak_V=input_peak,
            distortion=distortion)
