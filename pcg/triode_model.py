"""A rough model of the plate curves of a triode, fitted to two grid voltage tangents. No Qt.

The model is the three-halves power law of space-charge-limited current (Child-Langmuir) with a different exponent:

    Ip = K (Vg + Vp / mu) ^ X          (zero current while Vg + Vp / mu is below zero)

with the plate current Ip, grid voltage Vg and plate voltage Vp. K scales the current (in Norman Koren's form
`Ip = (Vg + Vp / mu)^X / kG1` it is K = 1 / kG1) and mu is the amplification factor.
From it follow the plate conductance  gp = dIp/dVp = X Ip / (mu (Vg + Vp / mu))  and  Vg = (Ip / K)^(1/X) - Vp / mu.

THE EXPONENT. The textbook exponent is 3/2, but it is only an average: real tubes fit better with a smaller one.
Norman Koren, "Improved vacuum tube models for SPICE simulations", https://normankoren.com/Audio/Tubemodspice_article.html
(his parameter EX, the exponent X of his Eq. 1 and Eq. 4), says it is typically 1.3 to 1.4 and that the curvature of
the lines increases with it. This module uses `EXPONENT` = 1.4, the upper end of his range, as a starting point that
is easy to change; the fit below finds mu and K only. His fuller model (Eq. 4, with kP and kVB) also describes the
region of large negative grid voltage and the knee at positive grid voltage; neither matters on a load line
between two tangents.

The fit uses the two grid voltage tangents that bracket the operating point. Each says the grid voltage, the plate
voltage, the plate current there (from the load line) and the plate conductance (its slope), which is four numbers
for the two unknowns mu and K. The model is only a guide for placing and showing things, not for calculation."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .load_line_model import GridTangent, LoadLine
from .tube_calc import bracketing

EXPONENT = 1.4  # X, see above
MU_LEAST, MU_MOST = 1.0, 1000.0  # the amplification factors tried
_GRID_STEPS = 240  # the search over mu: log-spaced values, then refined around the best
_REFINES = 60


@dataclass(frozen=True)
class TubeModel:
    """The fitted model: mu and K (the exponent is EXPONENT)."""

    mu: float
    k: float

    def argument(self, grid_V: float, plate_V: float) -> float:
        return grid_V + plate_V / self.mu

    def current_mA(self, grid_V: float, plate_V: float) -> float:
        """The plate current of the curve of this grid voltage at this plate voltage."""
        s = self.argument(grid_V, plate_V)
        return self.k * s**EXPONENT if s > 0 else 0.0

    def grid_V_for(self, plate_V: float, current_mA: float) -> float | None:
        """The grid voltage of the curve through this plate voltage and current, or None if there is none."""
        if current_mA <= 0 or self.k <= 0:
            return None

        return (current_mA / self.k) ** (1.0 / EXPONENT) - plate_V / self.mu

    def slope_mA_per_V(self, grid_V: float, plate_V: float) -> float | None:
        """The plate conductance of the curve of this grid voltage at this plate voltage, or None if it carries no
        current there."""
        s = self.argument(grid_V, plate_V)
        if s <= 0:
            return None

        return EXPONENT * self.k * s ** (EXPONENT - 1.0) / self.mu


def _errors(mu: float, points: list[tuple[GridTangent, float]]) -> tuple[float, float] | None:
    """(the squared error, K) of the model with this mu, over the tangents (with their plate currents): the log errors
    of the currents (with the best K) and of the conductances. None if some argument is not positive."""
    logs = []
    for tangent, current in points:
        s = tangent.grid_V + tangent.plate_V / mu
        if s <= 0 or current <= 0 or tangent.slope_mA_per_V <= 0:
            return None

        logs.append((math.log(current) - EXPONENT * math.log(s), tangent, current, s))

    log_k = sum(item[0] for item in logs) / len(logs)
    error = sum((item[0] - log_k) ** 2 for item in logs)
    for _, tangent, current, s in logs:
        model_slope = EXPONENT * current / (mu * s)
        error += (math.log(model_slope) - math.log(tangent.slope_mA_per_V)) ** 2

    return error, math.exp(log_k)


def fit(first: GridTangent, second: GridTangent, current_first: float, current_second: float) -> TubeModel | None:
    """The model that best fits the two tangents (with the plate currents of the load line where they are), or None
    if none does: a slope or current that is not positive, or no mu making the arguments positive."""
    points = [(first, current_first), (second, current_second)]
    ratio = (MU_MOST / MU_LEAST) ** (1.0 / (_GRID_STEPS - 1))
    best: tuple[float, float, float] | None = None  # (error, mu, K)
    for i in range(_GRID_STEPS):
        mu = MU_LEAST * ratio**i
        result = _errors(mu, points)
        if result is not None and (best is None or result[0] < best[0]):
            best = (result[0], mu, result[1])

    if best is None:
        return None

    low, high = best[1] / ratio, best[1] * ratio  # refine by golden section search on log mu
    golden = (math.sqrt(5) - 1) / 2
    for _ in range(_REFINES):
        a, b = high / (high / low) ** golden, low * (high / low) ** golden
        ea, eb = _errors(a, points), _errors(b, points)
        if ea is None or eb is None:
            break

        if ea[0] < eb[0]:
            high = b
        else:
            low = a

    mu = math.sqrt(low * high)
    result = _errors(mu, points)
    if result is None:
        return TubeModel(mu=best[1], k=best[2])

    return TubeModel(mu=mu, k=result[1])


@dataclass(frozen=True)
class ModelTangent:
    """The model's tangent at an operating point: the grid voltage of the curve through it, and its slope."""

    grid_V: float
    slope_mA_per_V: float


def model_tangent(line: LoadLine, plate_V: float) -> ModelTangent | None:
    """The tangent of the curve through the operating point at this plate voltage, from the model fitted to the two
    grid voltage tangents that bracket it; None if it is not between two tangents or the model does not fit."""
    pair = bracketing(line.grid_tangents, plate_V)
    if pair is None:
        return None

    model = fit(
            first=pair.first,
            second=pair.second,
            current_first=line.current_at(pair.first.plate_V),
            current_second=line.current_at(pair.second.plate_V))
    if model is None:
        return None

    grid_V = model.grid_V_for(plate_V=plate_V, current_mA=line.current_at(plate_V))
    if grid_V is None:
        return None

    slope = model.slope_mA_per_V(grid_V=grid_V, plate_V=plate_V)
    return None if slope is None else ModelTangent(grid_V=grid_V, slope_mA_per_V=slope)


def _gap(model: TubeModel, line: LoadLine, grid_V: float, plate_V: float) -> float:
    """How far the model's current of this grid voltage is above the load line's at this plate voltage."""
    return model.current_mA(grid_V, plate_V) - line.current_at(plate_V)


@dataclass(frozen=True)
class PredictedCrossing:
    """Where the model says the curve of a grid voltage crosses the load line, and its slope there."""

    plate_V: float
    slope_mA_per_V: float


def predict_crossing(
        line: LoadLine,
        first: GridTangent,
        second: GridTangent,
        grid_V: float,
        plate_V_from: float,
        plate_V_to: float) -> PredictedCrossing | None:
    """Where the curve of `grid_V` crosses the load line between the plate voltages `plate_V_from` and `plate_V_to`,
    by the model fitted to the tangents `first` and `second` (the model is run on past them: this is for a guess).
    None if the model does not fit or the curve does not cross the line there (the model's current is below the
    line's at the first and above it at the last, as it is for a curve of a lower grid voltage to the right)."""
    model = fit(
            first=first,
            second=second,
            current_first=line.current_at(first.plate_V),
            current_second=line.current_at(second.plate_V))
    if model is None:
        return None

    low, high = plate_V_from, plate_V_to
    if not low < high or not _gap(model, line, grid_V, low) < 0 < _gap(model, line, grid_V, high):
        return None

    for _ in range(_REFINES):
        middle = (low + high) / 2
        if _gap(model, line, grid_V, middle) < 0:
            low = middle
        else:
            high = middle

    plate_V = (low + high) / 2
    slope = model.slope_mA_per_V(grid_V=grid_V, plate_V=plate_V)
    return None if slope is None or slope <= 0 else PredictedCrossing(plate_V=plate_V, slope_mA_per_V=slope)


@dataclass(frozen=True)
class ExpectedGrid:
    """The grid voltage the model expects for the curve through a point of the load line, and the grid step between
    the two tangents it was fitted to (the scale to judge a difference by)."""

    grid_V: float
    step_V: float


def expected_grid_V(line: LoadLine, points: list[GridTangent], plate_V: float) -> ExpectedGrid | None:
    """The grid voltage of the curve through the point of the load line at `plate_V`, by the model fitted to the two
    tangents among `points` nearest to it: the ones on either side if there are, else the two nearest on one side.
    The model does not use the grid steps between the tangents, only the positions, so a chart with closer curves in
    one region is no problem. None with fewer than two tangents, or if the model does not fit."""
    ordered = sorted(points, key=lambda point: point.plate_V)
    if len(ordered) < 2:
        return None

    pair = bracketing(ordered, plate_V)
    if pair is not None:
        first, second = pair.first, pair.second
    elif plate_V > ordered[-1].plate_V:
        first, second = ordered[-2], ordered[-1]
    else:
        first, second = ordered[0], ordered[1]

    model = fit(
            first=first,
            second=second,
            current_first=line.current_at(first.plate_V),
            current_second=line.current_at(second.plate_V))
    if model is None:
        return None

    grid_V = model.grid_V_for(plate_V=plate_V, current_mA=line.current_at(plate_V))
    return None if grid_V is None else ExpectedGrid(grid_V=grid_V, step_V=abs(first.grid_V - second.grid_V))
