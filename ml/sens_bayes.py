"""Pure-stdlib sequential optimization helpers for Sensitivity Finder (Phase 8/P2).

Includes: Thompson Sampling (5 local bands), Wald SPRT, and GP-UCB (Matérn-3/2 in log cm/360).
"""

from __future__ import annotations

import math
import random
from typing import Mapping, Sequence

LOCAL_AB_BANDS: tuple[str, ...] = ("-16%", "-8%", "base", "+8%", "+16%")
LOCAL_BAND_SENS_DELTAS: dict[str, float] = {
    "-16%": -0.16,
    "-8%": -0.08,
    "base": 0.0,
    "+8%": 0.08,
    "+16%": 0.16,
}
PAD_CM360_FACTOR = 1.8


def thompson_select_band(
    band_means: Mapping[str, float],
    band_vars: Mapping[str, float],
    *,
    seed: int | None = None,
) -> dict[str, object]:
    """Sample one posterior draw per band and select the argmax (Normal Thompson Sampling)."""
    ordered = [b for b in LOCAL_AB_BANDS if b in band_means]
    bands = ordered + [b for b in band_means if b not in ordered]
    if not bands:
        raise ValueError("band_means must contain at least one band.")

    rng = random.Random(seed)
    draws: dict[str, float] = {}
    for band in bands:
        mu = float(band_means[band])
        var = float(band_vars.get(band, 0.0))
        if var < 0.0:
            raise ValueError(f"Variance for band '{band}' must be >= 0, got {var}")
        sigma = math.sqrt(var)
        draws[band] = round(rng.gauss(mu, sigma) if sigma > 0.0 else mu, 6)

    selected = max(bands, key=lambda b: draws[b])
    return {
        "selected_band": selected,
        "draws": draws,
        "band_means": {b: round(float(band_means[b]), 6) for b in bands},
        "band_vars": {b: round(float(band_vars.get(b, 0.0)), 6) for b in bands},
    }


def sprt_evaluate(
    diffs: Sequence[float],
    *,
    mde: float = 0.03,
    sigma_d: float = 0.04,
    alpha: float = 0.05,
    beta: float = 0.20,
) -> dict[str, object]:
    """Exact Wald SPRT on paired performance differences d_i ~ N(delta, sigma_d^2)."""
    if mde <= 0.0 or sigma_d <= 0.0:
        raise ValueError(f"mde and sigma_d must be > 0, got mde={mde}, sigma_d={sigma_d}")
    if not (0.0 < alpha < 1.0) or not (0.0 < beta < 1.0):
        raise ValueError(f"alpha and beta must be in (0, 1), got alpha={alpha}, beta={beta}")

    bound_a = math.log((1.0 - beta) / alpha)
    bound_b = math.log(beta / (1.0 - alpha))
    llr = (mde / (sigma_d * sigma_d)) * sum(float(d) - 0.5 * mde for d in diffs)
    decision = "winner" if llr >= bound_a else ("no_effect" if llr <= bound_b else "continue")
    return {
        "n": len(diffs),
        "llr": round(llr, 6),
        "bound_a": round(bound_a, 6),
        "bound_b": round(bound_b, 6),
        "mde": float(mde),
        "sigma_d": float(sigma_d),
        "alpha": float(alpha),
        "beta": float(beta),
        "decision": decision,
    }


def _matern32(x1: float, x2: float, *, length_scale: float = 0.25, signal_var: float = 1.0) -> float:
    z = math.sqrt(3.0) * abs(x1 - x2) / length_scale
    return signal_var * (1.0 + z) * math.exp(-z)


def _cholesky(matrix: list[list[float]]) -> list[list[float]]:
    """Pure-stdlib Cholesky decomposition A = L L^T with diagonal jitter fallback."""
    n = len(matrix)
    jitter = 0.0
    for _ in range(6):
        lower = [[0.0] * n for _ in range(n)]
        ok = True
        for i in range(n):
            for j in range(i + 1):
                s = sum(lower[i][k] * lower[j][k] for k in range(j))
                if i == j:
                    val = matrix[i][i] + jitter - s
                    if val <= 0.0:
                        ok = False
                        break
                    lower[i][j] = math.sqrt(val)
                else:
                    lower[i][j] = (matrix[i][j] - s) / lower[j][j]
            if not ok:
                break
        if ok:
            return lower
        jitter = 1e-6 if jitter == 0.0 else jitter * 10.0
    raise ValueError("Matrix is not positive definite for Cholesky decomposition.")


def _solve_lower(lower: list[list[float]], rhs: Sequence[float]) -> list[float]:
    n = len(lower)
    y = [0.0] * n
    for i in range(n):
        y[i] = (rhs[i] - sum(lower[i][k] * y[k] for k in range(i))) / lower[i][i]
    return y


def _solve_spd(lower: list[list[float]], rhs: Sequence[float]) -> list[float]:
    n = len(lower)
    y = _solve_lower(lower, rhs)
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (y[i] - sum(lower[k][i] * x[k] for k in range(i + 1, n))) / lower[i][i]
    return x


def gp_suggest_next_cm360(
    observations: Sequence[tuple[float, float]],
    *,
    low_cm: float = 18.0,
    high_cm: float = 65.0,
    pad_width_cm: float | None = None,
    kappa: float = 1.4,
    length_scale: float = 0.25,
    noise_std: float = 0.04,
    grid_size: int = 65,
) -> dict[str, object]:
    """Suggest next cm/360 via GP-UCB (Matérn-3/2 in log cm/360), enforcing 1.8 * pad_width_cm."""
    if low_cm <= 0.0 or high_cm <= low_cm:
        raise ValueError(f"Invalid cm/360 bounds: low_cm={low_cm}, high_cm={high_cm}")
    if grid_size < 5 or length_scale <= 0.0 or noise_std < 0.0:
        raise ValueError("Require grid_size >= 5, length_scale > 0, noise_std >= 0.")

    pad_max = (PAD_CM360_FACTOR * pad_width_cm) if (pad_width_cm is not None and pad_width_cm > 0.0) else None
    eff_high = min(high_cm, pad_max) if pad_max is not None else high_cm
    eff_low = min(low_cm, eff_high)
    log_lo, log_hi = math.log(eff_low), math.log(eff_high)
    valid = [(float(cm), float(y)) for cm, y in observations if cm > 0.0 and math.isfinite(y)]

    def _pack(cm: float, mu: float, sigma: float, ucb: float, n_obs: int) -> dict[str, object]:
        return {
            "suggested_cm360": round(cm, 3),
            "mu": round(mu, 6),
            "sigma": round(sigma, 6),
            "ucb": round(ucb, 6),
            "low_cm": round(eff_low, 3),
            "high_cm": round(eff_high, 3),
            "pad_max_cm360": round(pad_max, 3) if pad_max is not None else None,
            "observations_used": n_obs,
        }

    if eff_high <= eff_low + 1e-9:
        return _pack(eff_high, 0.0, 1.0, kappa, 0)
    if not valid:
        return _pack(math.exp(0.5 * (log_lo + log_hi)), 0.0, 1.0, kappa, 0)

    grid_x = [log_lo + (log_hi - log_lo) * i / (grid_size - 1) for i in range(grid_size)]
    xs = [math.log(cm) for cm, _ in valid]
    ys = [y for _, y in valid]
    y_mean = sum(ys) / len(ys)
    y_centered = [y - y_mean for y in ys]
    signal_var = max(sum(yc * yc for yc in y_centered) / max(1, len(y_centered)), 1e-3)
    noise_var = max(noise_std * noise_std, 1e-8)
    n = len(xs)

    k_mat = [
        [_matern32(xs[i], xs[j], length_scale=length_scale, signal_var=signal_var) + (noise_var if i == j else 0.0) for j in range(n)]
        for i in range(n)
    ]
    lower = _cholesky(k_mat)
    alpha_vec = _solve_spd(lower, y_centered)

    best_x, best_mu, best_sigma, best_ucb = grid_x[0], 0.0, 0.0, -float("inf")
    for x_star in grid_x:
        k_star = [_matern32(x_star, xs[i], length_scale=length_scale, signal_var=signal_var) for i in range(n)]
        mu = y_mean + sum(k_star[i] * alpha_vec[i] for i in range(n))
        v = _solve_lower(lower, k_star)
        sigma = math.sqrt(max(0.0, signal_var - sum(vi * vi for vi in v)))
        ucb = mu + kappa * sigma
        if ucb > best_ucb:
            best_x, best_mu, best_sigma, best_ucb = x_star, mu, sigma, ucb

    suggested = max(eff_low, min(eff_high, math.exp(best_x)))
    return _pack(suggested, best_mu, best_sigma, best_ucb, n)
