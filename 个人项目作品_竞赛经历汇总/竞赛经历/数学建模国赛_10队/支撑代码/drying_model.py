# Standalone adaptation of drying_model.py; original SHA256 and line map in source_provenance.json.
# Only input paths, metadata lookup and time controls were adapted; PDE expressions are retained.
"""Node-centred cylindrical FVM for the explicitly authorized effective model.

Temperatures are Celsius in the state and Kelvin only in diffusivity formulas.
No latent heat, moving-domain advection, dilution, or wet-density mass accounting.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import hashlib
import math
import time

import numpy as np
from scipy.integrate import solve_ivp
from scipy.sparse import lil_matrix

INPUTS = Path(__file__).resolve().parent / "inputs"
R0 = 0.02
T0 = 28.0
C0 = 2.55
THRESHOLD = 0.15
H = 25.0
HM = 8e-7
ENV_END = 14400.0
RADIUS_END = 72 * 3600.0
DENOM_EPS = 1e-14
SEED = 20260911


def _read_numeric_workbook(path: Path, columns: int) -> np.ndarray:
    """Read only; reject formulas rather than relying on possibly stale caches."""
    from openpyxl import load_workbook
    for data_only in (False, True):
        workbook = load_workbook(path, read_only=True, data_only=data_only)
        try:
            if len(workbook.sheetnames) != 1:
                raise ValueError(f"Expected one worksheet: {path}")
            rows = list(workbook.active.iter_rows(values_only=True))
            if len(rows[0]) != columns:
                raise ValueError(f"Unexpected number of columns: {path}")
            if not data_only and any(
                isinstance(v, str) and v.startswith("=")
                for row in rows[1:] for v in row
            ):
                raise ValueError(f"Formula in measured input: {path}")
        finally:
            workbook.close()
    a = np.asarray(rows[1:], dtype=float)
    if a.ndim != 2 or a.shape[1] != columns or not np.isfinite(a).all():
        raise ValueError(f"Non-numeric or nonfinite measured input: {path}")
    if a[0, 0] != 0 or not np.all(np.diff(a[:, 0]) > 0):
        raise ValueError(f"Times must start at zero and strictly increase: {path}")
    return a


@dataclass
class InputTables:
    env_t: np.ndarray
    env_T: np.ndarray
    env_C: np.ndarray
    radius_t: np.ndarray
    radius_m: np.ndarray
    sources: dict = field(default_factory=dict)

    def __post_init__(self):
        for name in ("env_t", "env_T", "env_C", "radius_t", "radius_m"):
            setattr(self, name, np.asarray(getattr(self, name), dtype=float))
        for times, values in ((self.env_t, self.env_T), (self.env_t, self.env_C),
                              (self.radius_t, self.radius_m)):
            if times.ndim != 1 or times.shape != values.shape or len(times) < 2:
                raise ValueError("Inconsistent input table shapes")
            if not np.isfinite(times).all() or not np.isfinite(values).all():
                raise ValueError("Nonfinite input table")
            if times[0] != 0 or not np.all(np.diff(times) > 0):
                raise ValueError("Input times must start at zero and increase")
        if self.env_t[-1] != ENV_END or self.radius_t[-1] != RADIUS_END:
            raise ValueError("Expected 4 h environment and 72 h radius coverage")
        if np.any(self.radius_m <= 0) or np.any(self.env_C < 0):
            raise ValueError("Nonpositive radius or negative environmental moisture")

    @classmethod
    def load(cls, directory: Path = INPUTS) -> "InputTables":
        directory = Path(directory)
        env_path = directory / "附件1.xlsx"
        radius_path = directory / "附件2.xlsx"
        env = _read_numeric_workbook(env_path, 3)
        rad = _read_numeric_workbook(radius_path, 2)
        if not np.allclose(env[-1, 1:], [50.165, 0.04986], rtol=0, atol=1e-12):
            raise ValueError("Measured endpoint differs from authorized A continuation")
        if rad[0, 1] != 2.0:
            raise ValueError("Initial measured radius differs from R0")
        sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (env_path, radius_path)}
        return cls(env[:, 0], env[:, 1], env[:, 2], rad[:, 0], rad[:, 1] / 100,
                   sources)

    def environment(self, t: float) -> tuple[float, float]:
        if not np.isfinite(t) or t < 0:
            raise ValueError("Invalid environment time")
        # np.interp uses the final observation for t > 4 h: authorized choice A.
        return (float(np.interp(t, self.env_t, self.env_T)),
                float(np.interp(t, self.env_t, self.env_C)))

    def radius(self, t):
        a = np.asarray(t, dtype=float)
        if not np.isfinite(a).all() or np.any(a < 0) or np.any(a > RADIUS_END):
            raise ValueError("Radius time outside [0, 72 h]; extrapolation forbidden")
        return np.interp(a, self.radius_t, self.radius_m)


@dataclass
class Grid:
    N: int = 60

    def __post_init__(self):
        if not isinstance(self.N, int) or self.N < 2:
            raise ValueError("N must be an integer >= 2")
        self.xi = np.linspace(0.0, 1.0, self.N + 1)
        self.faces = np.r_[0.0, 0.5 * (self.xi[:-1] + self.xi[1:]), 1.0]
        self.w = np.diff(self.faces**2)
        self.dxi = np.diff(self.xi)
        self.n = self.N + 1

    def divergence_rhs(self, flux: np.ndarray, R: float) -> np.ndarray:
        """Minus divergence of outward radial face flux, including both boundaries."""
        return -2.0 / (R * self.w) * np.diff(self.faces * flux)


def harmonic(a, b):
    """Stable equal-half-distance harmonic average; zero coefficient gives zero."""
    low, high = np.minimum(a, b), np.maximum(a, b)
    return 2 * low / (1 + low / np.maximum(high, np.finfo(float).tiny))


def properties(T, C, family: str):
    """Denominator protection only; never modify the integrated/output C state."""
    T, C = np.broadcast_arrays(np.asarray(T, float), np.asarray(C, float))
    Cden = np.maximum(C, DENOM_EPS)
    ratio = C / np.maximum(C + 1, DENOM_EPS)
    kelvin = np.maximum(T + 273.15, DENOM_EPS)
    if family == "Q1":
        rho = np.full_like(C, 820.0)
        cp = np.full_like(C, 2600.0)
        k = np.full_like(C, 0.36)
        D = 7e-9 * np.exp(-0.89 / Cden)
    elif family == "Q23":
        rho = 650.0 + 128.0 * C
        cp = 1450.0 + 2736.0 * ratio
        k = 0.21 + 0.38 * ratio
        D = 2.4e-3 * np.exp(-0.45 / Cden - 3850.0 / kelvin)
    elif family == "Q4":
        rho = 760.0 + 90.0 * C
        cp = 1850.0 + 2150.0 * ratio
        k = 0.12 + 0.20 * ratio
        D = 4.2e-4 * np.exp(-0.30 / Cden - 3850.0 / kelvin)
    else:
        raise ValueError(f"Unknown property family: {family}")
    return rho, cp, k, D


class DryingModel:
    def __init__(self, tables: InputTables, family="Q23", shrinking=False, N=60):
        if family not in ("Q1", "Q23", "Q4"):
            raise ValueError("Unknown property family")
        self.tables, self.family, self.shrinking = tables, family, bool(shrinking)
        self.grid = Grid(N)
        self.protected_rhs_calls = 0
        n = self.grid.n
        # Every local heat/water equation may depend on T and C at i-1,i,i+1.
        pattern = lil_matrix((2 * n + 1, 2 * n + 1), dtype=bool)
        for i in range(n):
            for j in range(max(0, i - 1), min(n, i + 2)):
                for row in (i, n + i):
                    pattern[row, j] = True
                    pattern[row, n + j] = True
        pattern[-1, 2 * n - 1] = True  # Integrated outward loss depends only on Cs.
        self.jac_sparsity = pattern.tocsr()
        self.atol = np.r_[np.full(n, 1e-7), np.full(n, 1e-9), 1e-9]

    def radius(self, t):
        return self.tables.radius(t) if self.shrinking else np.full_like(
            np.asarray(t, float), R0)

    def initial_state(self):
        n = self.grid.n
        return np.r_[np.full(n, T0), np.full(n, C0), 0.0]

    def fluxes(self, t: float, y: np.ndarray):
        n = self.grid.n
        T, C = y[:n], y[n:2*n]
        R = float(self.radius(t))
        Te, Ce = self.tables.environment(t)
        rho, cp, k, D = properties(T, C, self.family)
        heat = np.zeros(n + 1)
        water = np.zeros(n + 1)
        heat[1:-1] = -harmonic(k[:-1], k[1:]) * np.diff(T) / (R * self.grid.dxi)
        water[1:-1] = -harmonic(D[:-1], D[1:]) * np.diff(C) / (R * self.grid.dxi)
        heat[-1] = H * (T[-1] - Te)
        water[-1] = HM * (C[-1] - Ce)
        return R, rho * cp, heat, water

    def rhs(self, t: float, y: np.ndarray):
        n = self.grid.n
        if np.any(y[n:2*n] < DENOM_EPS) or np.any(y[:n] + 273.15 < DENOM_EPS):
            self.protected_rhs_calls += 1
        R, b, heat, water = self.fluxes(t, y)
        return np.r_[self.grid.divergence_rhs(heat, R) / b,
                     self.grid.divergence_rhs(water, R), 2.0 / R * water[-1]]

    def event(self, t, y):
        # Piecewise-linear radial reconstruction has its maximum at a node.
        n = self.grid.n
        return float(np.max(y[n:2*n]) - THRESHOLD)


@dataclass
class CaseSolution:
    model: DryingModel
    segments: list
    root: float | None
    strict_end: float | None
    end: float
    status: str
    wall_seconds: float
    diagnostics: dict

    def evaluate(self, times):
        t = np.atleast_1d(np.asarray(times, float))
        if np.any(t < 0) or np.any(t > self.end) or not np.isfinite(t).all():
            raise ValueError("Evaluation outside solved interval")
        ends = np.array([s.t[-1] for s in self.segments])
        indices = np.searchsorted(ends, t, side="left")
        result = np.empty((len(t), 2 * self.model.grid.n + 1))
        for i in np.unique(indices):
            selection = indices == i
            result[selection] = self.segments[int(i)].sol(t[selection]).T
        return result


def integrate_case(model: DryingModel, *, fixed_end: float | None = None,
                   time_guard: float = 365 * 86400.0) -> CaseSolution:
    """One PDE implementation; restart at 1 h, 4 h and all Q4 radius knots.

    Fixed-radius threshold integration has a declared 365-day safety guard, not a
    radius extrapolation limit. A guard hit is never reported as completion.
    """
    started = time.perf_counter()
    event_enabled = fixed_end is None
    horizon = (RADIUS_END if model.shrinking else time_guard) if event_enabled else fixed_end
    if horizon <= 0 or (model.shrinking and horizon > RADIUS_END):
        raise ValueError("Invalid integration horizon")
    breaks = [3600.0, ENV_END]
    if model.shrinking:
        breaks += model.tables.radius_t.tolist()
    breaks = sorted(set(float(t) for t in breaks if 0 < t < horizon))
    segments = []
    t, y = 0.0, model.initial_state()
    root = strict_end = None

    def event(time_s, state):
        return model.event(time_s, state)
    event.terminal = True
    event.direction = -1

    def advance(target, detect):
        nonlocal t, y
        stops = [b for b in breaks if t < b < target] + [float(target)]
        for stop in stops:
            sol = solve_ivp(model.rhs, (t, stop), y, method="BDF",
                            rtol=1e-9, atol=model.atol,
                            jac_sparsity=model.jac_sparsity, dense_output=True,
                            max_step=15.0 if t < ENV_END else 150.0,
                            events=event if detect else None)
            if not sol.success:
                raise RuntimeError(f"BDF failed at {sol.t[-1]}: {sol.message}")
            if not np.isfinite(sol.y).all():
                raise FloatingPointError("Nonfinite accepted state")
            n = model.grid.n
            if np.min(sol.y[n:2*n]) < 0:
                raise FloatingPointError("Negative accepted C; no clipping permitted")
            segments.append(sol)
            t, y = float(sol.t[-1]), sol.y[:, -1].copy()
            if detect and len(sol.t_events[0]):
                return float(sol.t_events[0][0])
        return None

    root = advance(horizon, event_enabled)
    if root is not None:
        requested_strict = float(math.ceil(root) + 1)
        if model.shrinking and requested_strict > RADIUS_END:
            if t < RADIUS_END:
                advance(RADIUS_END, False)
            status = "blocked_radius_extent"
        else:
            advance(requested_strict, False)
            if not np.all(y[model.grid.n:2*model.grid.n] < THRESHOLD):
                raise RuntimeError("Post-root integer-second strict threshold check failed")
            strict_end = t
            status = "threshold_reached"
    else:
        status = ("fixed_duration_complete" if not event_enabled else
                  "blocked_radius_extent" if model.shrinking else "blocked_time_guard")
    n = model.grid.n
    accepted = np.concatenate([s.y for s in segments], axis=1)
    residual = model.grid.w @ accepted[n:2*n] + accepted[-1] - C0
    diagnostics = {
        "accepted_state_min_C": float(accepted[n:2*n].min()),
        "accepted_max_abs_water_balance_residual": float(np.max(np.abs(residual))),
        "final_max_C": float(np.max(y[n:2*n])),
        "final_min_C": float(np.min(y[n:2*n])),
        "final_weighted_C": float(model.grid.w @ y[n:2*n]),
        "final_cumulative_loss": float(y[-1]),
        "final_water_balance_residual": float(model.grid.w @ y[n:2*n] + y[-1] - C0),
        "root_event_abs_residual": None,
        "strict_margin_below_threshold": None if strict_end is None else
            float(THRESHOLD - np.max(y[n:2*n])),
        "strict_delay_from_root_seconds": None if strict_end is None else strict_end - root,
        "nfev": sum(s.nfev for s in segments),
        "njev": sum(s.njev for s in segments),
        "nlu": sum(s.nlu for s in segments),
        "segments": len(segments),
        "accepted_steps": sum(len(s.t) - 1 for s in segments),
        "denominator_protected_rhs_calls": model.protected_rhs_calls,
        "negative_C_clipped": False,
    }
    result = CaseSolution(model, segments, root, strict_end, t, status,
                          time.perf_counter() - started, diagnostics)
    if root is not None:
        diagnostics["root_event_abs_residual"] = abs(model.event(root, result.evaluate([root])[0]))
    return result
