"""Tests of the rough triode model (pcg/triode_model.py). No Qt.

The curves are Ip = K (Vg + Vp / mu)^X with mu = 20, X = EXPONENT and K = 0.5; the tangents are exact for them."""
from helpers import Checks
from pcg import triode_model as tm
from pcg.load_line_model import GridTangent, LoadLine

check = Checks()
MU, K = 20.0, 0.5
X = tm.EXPONENT


def current(grid_V, plate_V):
    s = grid_V + plate_V / MU
    return K * s**X if s > 0 else 0.0


def slope(grid_V, plate_V):
    return X * K * (grid_V + plate_V / MU) ** (X - 1.0) / MU


line = LoadLine.resistor(ra_kohm=10.0, b_plus_v=300.0)


def crossing(grid_V):
    """The plate voltage where the curve of this grid voltage crosses the load line (bisection)."""
    low, high = 0.0, 300.0
    for _ in range(100):
        middle = (low + high) / 2
        if current(grid_V, middle) < line.current_at(middle):
            low = middle
        else:
            high = middle
    return low


line.grid_tangents = [
    GridTangent(grid_V=g, plate_V=crossing(g), slope_mA_per_V=slope(g, crossing(g))) for g in (-2.0, -6.0)]

# the fit finds mu and K, and the model gives the curves between the tangents
first, second = line.grid_tangents
model = tm.fit(first, second, line.current_at(first.plate_V), line.current_at(second.plate_V))
check(model is not None and abs(model.mu - MU) < 1e-3 * MU and abs(model.k - K) < 1e-3 * K, f"fit {model}")
for g in (-3.0, -4.0, -5.0):
    p = crossing(g)
    found = tm.model_tangent(line, p)
    check(found is not None and abs(found.grid_V - g) < 1e-6 and abs(found.slope_mA_per_V - slope(g, p)) < 1e-9,
          f"the tangent at Ec = {g}: {found}")

# the model is nearer the curves than a straight interpolation between the two tangents
p = crossing(-4.0)
t = (p - first.plate_V) / (second.plate_V - first.plate_V)
linear = first.grid_V + t * (second.grid_V - first.grid_V)
check(abs(linear - (-4.0)) > 0.02, f"the straight interpolation is off ({linear})")

# not between two tangents, a tangent that does not rise, or no tangents: no model
check(tm.model_tangent(line, first.plate_V - 5.0) is None and tm.model_tangent(line, second.plate_V + 5.0) is None,
      "no extrapolation")
flat = LoadLine.resistor(ra_kohm=10.0, b_plus_v=300.0)
flat.grid_tangents = [
    GridTangent(grid_V=-2.0, plate_V=first.plate_V, slope_mA_per_V=0.0),
    GridTangent(grid_V=-6.0, plate_V=second.plate_V, slope_mA_per_V=slope(-6.0, second.plate_V))]
check(tm.model_tangent(flat, p) is None, "a tangent that does not rise: none")
check(tm.model_tangent(LoadLine.resistor(ra_kohm=10.0, b_plus_v=300.0), p) is None, "no tangents: none")

# the model's pieces
check(model is not None and model.grid_V_for(100.0, 0.0) is None and model.slope_mA_per_V(-50.0, 100.0) is None,
      "no current, no curve")
# predicting the crossing of the next curve from the last two tangents (run on past them)
steps = [GridTangent(grid_V=g, plate_V=crossing(g), slope_mA_per_V=slope(g, crossing(g))) for g in (-1.0, -2.0, -3.0)]
for g in (-4.0, -5.0):
    found = tm.predict_crossing(line, steps[1], steps[2], g, steps[2].plate_V, 300.0)
    want = crossing(g)
    check(found is not None and abs(found.plate_V - want) < 1e-3 and abs(found.slope_mA_per_V - slope(g, want)) < 1e-6,
          f"the crossing of Ec = {g}: {found} (want {want})")
check(tm.predict_crossing(line, steps[1], steps[2], -4.0, 300.0, 300.0) is None, "an empty range: none")
check(tm.predict_crossing(line, steps[1], steps[2], -4.0, steps[2].plate_V, steps[2].plate_V + 0.01) is None,
      "no crossing in the range: none")
check(tm.predict_crossing(line, steps[1], steps[2], -400.0, steps[2].plate_V, 300.0) is None, "a curve at cutoff: none")
check(tm.predict_crossing(flat, flat.grid_tangents[0], flat.grid_tangents[1], -4.0, 200.0, 300.0) is None,
      "no fit: none")

# the grid voltage the model expects at a point (the neighbours' steps do not matter: only positions)
for g in (-1.0, -2.0, -3.0, -4.0, -5.0):  # (between, and past the last two)
    here = tm.expected_grid_V(line, [steps[1], steps[2]], crossing(g))
    check(here is not None and abs(here.grid_V - g) < 1e-3 and abs(here.step_V - 1.0) < 1e-9, f"Ec at {g}: {here}")
before = tm.expected_grid_V(line, [steps[1], steps[2]], crossing(-1.0) - 5.0)  # (before the first)
check(before is not None and before.grid_V > -1.0, f"before the first: {before}")
check(tm.expected_grid_V(line, [steps[0]], crossing(-2.0)) is None, "one tangent: none")
# the same positions with other grid steps between the tangents give the same answer for a given point
sparse = [steps[0], steps[2]]  # -1 and -3: a missing curve between them is no problem
here = tm.expected_grid_V(line, sparse, crossing(-2.0))
check(here is not None and abs(here.grid_V + 2.0) < 1e-3 and abs(here.step_V - 2.0) < 1e-9, f"sparse ones: {here}")
check(tm.expected_grid_V(flat, flat.grid_tangents, crossing(-4.0)) is None, "no fit: none")

check.finish()
