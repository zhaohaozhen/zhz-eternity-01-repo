"""Production grid and all-node root checks; source mapping in source_provenance.json."""
import math
import numpy as np
import drying_model as dm

LIMITS = {"root_residual_kg_per_kg": 1e-10}

def check(condition, message):
    if not condition:
        raise RuntimeError(message)


class NonuniformGrid:
    """含真实轴心和表面节点的非均匀圆柱节点型有限体积网格。"""

    def __init__(self, n_intervals: int, power: float):
        if not isinstance(n_intervals, int) or n_intervals < 2:
            raise ValueError("N must be an integer >= 2")
        if not np.isfinite(power) or power <= 1.0:
            raise ValueError("surface clustering power must be > 1")
        z = np.linspace(0.0, 1.0, n_intervals + 1)
        self.xi = 1.0 - (1.0 - z) ** power
        self.xi[0] = 0.0
        self.xi[-1] = 1.0
        self.faces = np.r_[0.0, 0.5 * (self.xi[:-1] + self.xi[1:]), 1.0]
        self.w = np.diff(self.faces ** 2)
        self.dxi = np.diff(self.xi)
        self.n = n_intervals + 1
        if not (np.all(np.diff(self.xi) > 0) and np.all(self.w > 0)):
            raise ValueError("invalid nonuniform grid")

    def divergence_rhs(self, flux: np.ndarray, radius: float):
        return -2.0 / (radius * self.w) * np.diff(self.faces * flux)


def model_for(dm, tables, case, n_intervals, power):
    shrinking = case == "Q4"
    model = dm.DryingModel(tables, case, shrinking, N=n_intervals)
    model.grid = NonuniformGrid(n_intervals, power)
    # The Jacobian sparsity pattern depends only on the number of nodes.
    model.atol = np.r_[np.full(model.grid.n, 1e-9),
                       np.full(model.grid.n, 1e-11), 1e-11]
    return model


def first_root(solution):
    """First downward crossing of max(C at ALL nodes), never the mean or surface."""
    import numpy as np
    from scipy.optimize import brentq
    import drying_model as dm
    n = solution.model.grid.n
    if solution.model.family == "Q1":
        return {"root_time_s": None, "strict_end_time_s": None,
                "root_residual": None, "strict_margin": None,
                "root_definition": "Not applicable to the fixed 1800 s Q1 window"}
    previous = None
    for segment_index, segment in enumerate(solution.segments):
        values = np.max(segment.y[n:2*n], axis=0) - dm.THRESHOLD
        check(values[0] > 0 if previous is None else True,
              "Initial state is already below threshold")
        crossing = np.flatnonzero((values[:-1] > 0) & (values[1:] <= 0))
        if crossing.size:
            j = int(crossing[0])
            a, b = float(segment.t[j]), float(segment.t[j+1])
            root = float(brentq(lambda t: solution.model.event(t, segment.sol(t)),
                                a, b, xtol=1e-7, rtol=1e-13))
            strict = float(math.ceil(root) + 1)
            check(strict <= solution.end, "Insufficient solved coverage after root")
            yr, ys = solution.evaluate([root, strict])
            residual = abs(float(np.max(yr[n:2*n]) - dm.THRESHOLD))
            margin = float(dm.THRESHOLD - np.max(ys[n:2*n]))
            check(residual <= LIMITS["root_residual_kg_per_kg"], "Root residual too large")
            check(margin > 0, "Strict endpoint is not strictly dry at all nodes")
            eps = min(0.1, (root-a)/2, (b-root)/2)
            if eps <= 0:
                eps = 1e-4
            before, after = solution.evaluate([root-eps, root+eps])
            check(np.max(before[n:2*n]) > dm.THRESHOLD and
                  np.max(after[n:2*n]) < dm.THRESHOLD,
                  "Not a downward full-domain crossing")
            # For this radial problem the centre node stays above threshold up
            # to the event. Check its dense polynomials, not only accepted steps.
            certificate = centre_polynomial_certificate(solution, root, dm.THRESHOLD)
            check(certificate["passed"], "Earlier dense-output threshold crossing not excluded")
            return {"root_time_s": root, "strict_end_time_s": strict,
                    "root_residual": residual, "strict_margin": margin,
                    "root_definition": "First downward zero of max(all-node C)-0.15; piecewise-linear radial maximum equals nodal maximum",
                    "bracket_s": [a, b], "segment_index": segment_index,
                    "maximizing_node_at_root": int(np.argmax(yr[n:2*n])),
                    "strict_delay_s": strict-root,
                    "strict_rule": "ceil(root)+1 s; root itself is NOT strict attainment",
                    "first_crossing_dense_certificate": certificate}
        check(np.all(values > 0), "A prior segment contains an unbracketed crossing")
        previous = values[-1]
    raise RuntimeError("No downward threshold crossing in solved interval")


def centre_polynomial_certificate(solution, full_root, threshold):
    """Exclude an earlier all-node crossing using a single positive centre node.

    A BDF dense interpolant is a degree<=5 polynomial. Convert its centre C
    to a polynomial on s=(t-left)/(right-left), find ALL real zeros inside
    each accepted interval, and certify that no centre zero precedes the
    all-node event. This is a numerical polynomial check, not an exact proof.
    """
    import numpy as np
    from numpy.polynomial import Polynomial
    n = solution.model.grid.n
    first = None
    intervals = 0
    min_left = float("inf")
    for segment in solution.segments:
        for left, right, interp in zip(segment.sol.ts[:-1], segment.sol.ts[1:],
                                       segment.sol.interpolants):
            if left > full_root:
                break
            dt = right-left
            p = Polynomial([float(interp.D[0, n]) - threshold])
            product = Polynomial([1.0])
            for k in range(interp.order):
                product *= Polynomial([(left-interp.t_shift[k])/interp.denom[k],
                                       dt/interp.denom[k]])
                p += float(interp.D[k+1, n]) * product
            intervals += 1
            min_left = min(min_left, float(p(0)))
            # A constant-dominated polynomial is strictly positive throughout
            # s in [0,1]. Do NOT send tiny high-order coefficients from the
            # initially unchanged centre into an ill-conditioned companion
            # matrix: that can overflow although the state is perfectly finite.
            # The coefficient bound preserves every term, without clipping.
            strictly_positive_bound = float(p.coef[0] - np.sum(np.abs(p.coef[1:])))
            roots = np.array([], dtype=complex) if strictly_positive_bound > 0 else p.roots()
            real = [float(z.real) for z in roots
                    if abs(z.imag) < 1e-8 and -1e-9 <= z.real <= 1+1e-9]
            if real:
                candidate = float(left + min(max(0., min(1., r)) for r in real)*dt)
                first = candidate if first is None else min(first, candidate)
            if right >= full_root:
                break
        if segment.t[-1] >= full_root:
            break
    passed = first is not None and abs(first-full_root) <= 2e-5 and min_left > 0
    return {"passed": bool(passed), "method": "all real roots of the centre-node BDF dense polynomials before the event",
            "accepted_intervals_checked": intervals,
            "first_centre_threshold_zero_s": first,
            "difference_from_full_node_event_s": None if first is None else first-full_root,
            "minimum_centre_margin_at_pre_event_interval_left": min_left,
            "numerical_root_agreement_tolerance_s": 2e-5}
