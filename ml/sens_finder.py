"""Phase 8 analytics: DPI calibrator, HFOV MDM, passive window, A/B sweep & Bayesian tools."""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Mapping, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.adraw_reader import AdRawSession, SessionCsvRow, load_sessions_dir
from ml.features import _safe_float, extract_session_features
from ml.sens_bayes import (
    LOCAL_AB_BANDS,
    PAD_CM360_FACTOR,
    gp_suggest_next_cm360,
    sprt_evaluate,
    thompson_select_band,
)

CM_PER_INCH = 2.54
AB_BANDS: tuple[str, ...] = ("slow_-12%", "base", "fast_+12%")
MIN_PASSIVE_RUNS = 18
MIN_DISTINCT_DAYS = 3
CHRONIC_BIAS_THRESHOLD = 0.45
CHRONIC_LAG_THRESHOLD_DEG = 0.35
TRAINING_SENS_DELTA = 0.10
CONTEXT_CM360_TOL = 0.01
DEFAULT_FATIGUE_RMSE_TH = 0.5
DEFAULT_FATIGUE_TOT_TH = -5.0

_METRIC_WEIGHTS: dict[str, float] = {
    "acc_or_tot": 0.25, "avg_ttk_ms": -0.10, "error_deg": -0.15,
    "sparc": 0.10, "ldlj": 0.05, "abs_signed_error_ratio": -0.10,
    "overshoot": -0.10, "corrective_ms": -0.08, "abs_timing_offset_ms": -0.05,
    "abs_signed_lag_bias_deg": -0.10, "reactive_latency_ms": -0.10,
    "path_efficiency": -0.07, "optimal_choice": 0.03,
    "fatigue_rmse": -0.10, "fatigue_tot": -0.10, "fatigue": -0.10,
}


def _parse_date_key(timestamp: str) -> str:
    text = timestamp.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return text[:10] if len(text) >= 10 else text


def _linear_slope(values: Sequence[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    x_mean, y_mean = (n - 1) / 2.0, statistics.fmean(values)
    num = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(values))
    den = sum((i - x_mean) ** 2 for i in range(n))
    return (num / den) if den > 1e-12 else 0.0


def _mad(values: Sequence[float]) -> float:
    if len(values) < 2:
        return 0.0
    med = statistics.median(values)
    return 1.4826 * statistics.median(abs(v - med) for v in values)


def _mean_ci95(values: Sequence[float]) -> tuple[float, float, float, float]:
    """Return (mean, se, ci_low, ci_high) using normal 95% interval."""
    if not values:
        return 0.0, 0.0, 0.0, 0.0
    mean = statistics.fmean(values)
    if len(values) < 2:
        return mean, 0.0, mean, mean
    se = statistics.stdev(values) / math.sqrt(len(values))
    return mean, se, mean - 1.96 * se, mean + 1.96 * se


def _zscore_list(values: list[float]) -> list[float]:
    if len(values) < 2:
        return [0.0] * len(values)
    mean, std = statistics.fmean(values), statistics.pstdev(values)
    return [0.0] * len(values) if std <= 1e-12 else [(v - mean) / std for v in values]


def calibrate_true_dpi(
    counts_measured: float,
    physical_cm: float,
    nominal_dpi: float | None = None,
) -> dict[str, float | None]:
    """Compute true mouse sensor DPI from measured raw counts across a physical cm distance."""
    if counts_measured <= 0.0:
        raise ValueError(f"counts_measured must be > 0, got {counts_measured}")
    if physical_cm <= 0.0:
        raise ValueError(f"physical_cm must be > 0, got {physical_cm}")
    dpi_real = counts_measured / (physical_cm / CM_PER_INCH)
    result: dict[str, float | None] = {
        "counts_measured": _safe_float(counts_measured, 2),
        "physical_cm": _safe_float(physical_cm, 4),
        "dpi_real": _safe_float(dpi_real, 2),
        "nominal_dpi": None,
        "error_pct": None,
        "correction_factor": None,
    }
    if nominal_dpi is not None:
        if nominal_dpi <= 0.0:
            raise ValueError(f"nominal_dpi must be > 0, got {nominal_dpi}")
        result["nominal_dpi"] = _safe_float(nominal_dpi, 2)
        result["error_pct"] = _safe_float((dpi_real - nominal_dpi) / nominal_dpi * 100.0, 3)
        result["correction_factor"] = _safe_float(nominal_dpi / dpi_real, 5)
    return result


def vfov_to_hfov_deg(vfov_deg: float, aspect_ratio: float = 16.0 / 9.0) -> float:
    """Convert vertical FOV (deg) to horizontal FOV (deg) for the given aspect ratio."""
    if not (0.0 < vfov_deg < 180.0):
        raise ValueError(f"vfov_deg must be in (0, 180), got {vfov_deg}")
    if aspect_ratio <= 0.0:
        raise ValueError(f"aspect_ratio must be > 0, got {aspect_ratio}")
    return math.degrees(2.0 * math.atan(math.tan(math.radians(vfov_deg) * 0.5) * aspect_ratio))


def mdm_multiplier(base_hfov_deg: float, zoom_hfov_deg: float, coeff_p: float = 0.0) -> float:
    """Monitor Distance Match zoom multiplier using **HFOV** degrees.

    Contract: `base_hfov_deg` and `zoom_hfov_deg` MUST be horizontal FOV (use
    `vfov_to_hfov_deg` first when starting from VFOV). For `coeff_p = 0.0` (0% MDM,
    focal length matching), aspect ratio cancels out; for `coeff_p > 0`, HFOV is required.
    """
    if not (0.0 < base_hfov_deg < 180.0) or not (0.0 < zoom_hfov_deg < 180.0):
        raise ValueError(f"HFOV values must be in (0, 180), got {base_hfov_deg}, {zoom_hfov_deg}")
    if coeff_p < 0.0:
        raise ValueError(f"coeff_p must be >= 0, got {coeff_p}")
    tan_base = math.tan(math.radians(base_hfov_deg) * 0.5)
    tan_zoom = math.tan(math.radians(zoom_hfov_deg) * 0.5)
    if coeff_p <= 1e-12:
        return tan_zoom / tan_base
    return math.atan(coeff_p * tan_zoom) / math.atan(coeff_p * tan_base)


def analyze_passive_window(
    paired: Sequence[tuple[SessionCsvRow, AdRawSession | None]],
    *,
    window_size: int = 100,
    target_cm360: float | None = None,
    min_runs: int = MIN_PASSIVE_RUNS,
    min_days: int = MIN_DISTINCT_DAYS,
) -> dict[str, object]:
    """Passive rolling-window analyzer with context isolation, tracking branch, 95% CI, and MAD fatigue."""
    raw_window = list(paired[-window_size:]) if window_size > 0 else list(paired)
    if not raw_window:
        return {
            "status": "insufficient_data", "allow_permanent_change": False,
            "recommended_action": "collect_more_data", "reason": "No sessions available.",
            "context_key": "none", "target_cm360": None, "filtered_out_runs": 0,
            "run_count": 0, "distinct_days": 0, "fatigue_runs": 0, "fatigue_dominant": False,
            "fatigue_rmse_threshold": DEFAULT_FATIGUE_RMSE_TH, "fatigue_tot_threshold": DEFAULT_FATIGUE_TOT_TH,
            "mean_rmse_delta_q4_q1": 0.0, "mean_tot_delta_q4_q1": 0.0,
            "mean_overshoot_rate": 0.0, "mean_undershoot_rate": 0.0,
            "mean_signed_overshoot_ratio": 0.0, "signed_bias_ci_low": 0.0, "signed_bias_ci_high": 0.0,
            "chronic_overshoot": False, "chronic_undershoot": False,
            "tracking_lag_bias_deg": 0.0, "tracking_lag_ci_low": 0.0, "tracking_lag_ci_high": 0.0,
            "mean_reactive_latency_ms": None, "mean_angular_rmse_deg": 0.0,
            "sparc_trend": 0.0, "ldlj_trend": 0.0, "mean_tot_pct": 0.0, "tot_trend": 0.0,
        }

    ref_cm = float(target_cm360) if target_cm360 is not None else float(raw_window[-1][0].cm360)
    context_key = f"cm360:{ref_cm:.2f}"
    window = [x for x in raw_window if abs(float(x[0].cm360) - ref_cm) <= ref_cm * CONTEXT_CM360_TOL] if ref_cm > 0.0 else list(raw_window)
    filtered_out = len(raw_window) - len(window)
    distinct_days = len({_parse_date_key(r.timestamp) for r, _ in window if r.timestamp.strip()})
    run_count = len(window)

    over_r: list[float] = []
    under_r: list[float] = []
    signed_r: list[float] = []
    lags: list[float] = []
    reacts: list[float] = []
    armses: list[float] = []
    sparcs: list[float] = []
    ldljs: list[float] = []
    tots: list[float] = []
    rmse_d: list[float] = []
    tot_d: list[float] = []
    raw_fat: list[bool] = []

    for row, sess in window:
        tots.append(float(row.acc_or_tot))
        if sess is None:
            continue
        feats = extract_session_features(sess)
        flick, trk, fat = feats.get("flick"), feats.get("tracking"), feats.get("fatigue")
        if isinstance(flick, dict) and int(flick.get("flick_count", 0)) > 0:
            over_r.append(float(flick["overshoot_rate"]))
            under_r.append(float(flick["undershoot_rate"]))
            signed_r.append(float(flick["mean_signed_error_ratio"]))
        if isinstance(trk, dict):
            if trk.get("signed_lag_bias_deg") is not None:
                lags.append(float(trk["signed_lag_bias_deg"]))
            if trk.get("reactive_latency_ms") is not None:
                reacts.append(float(trk["reactive_latency_ms"]))
            if trk.get("angular_rmse_deg") is not None:
                armses.append(float(trk["angular_rmse_deg"]))
        sparcs.append(float(feats["sparc"]))
        ldljs.append(float(feats["log_dimensionless_jerk"]))
        if isinstance(fat, dict):
            rmse_d.append(float(fat["rmse_delta_q4_q1"]))
            tot_d.append(float(fat["tot_delta_q4_q1"]))
            raw_fat.append(bool(fat.get("fatigue_detected", False)))

    mean_over = statistics.fmean(over_r) if over_r else 0.0
    mean_under = statistics.fmean(under_r) if under_r else 0.0
    mean_signed, _, s_lo, s_hi = _mean_ci95(signed_r)
    mean_lag, _, l_lo, l_hi = _mean_ci95(lags)
    mean_react = statistics.fmean(reacts) if reacts else None
    mean_armse = statistics.fmean(armses) if armses else 0.0
    mean_tot = statistics.fmean(tots) if tots else 0.0
    mean_rmse_d = statistics.fmean(rmse_d) if rmse_d else 0.0
    mean_tot_d = statistics.fmean(tot_d) if tot_d else 0.0

    # MAD-normalized unilateral fatigue thresholds when n >= 4; fallback otherwise.
    rmse_th = max(DEFAULT_FATIGUE_RMSE_TH, statistics.median(rmse_d) + 1.5 * _mad(rmse_d)) if len(rmse_d) >= 4 and _mad(rmse_d) > 1e-9 else DEFAULT_FATIGUE_RMSE_TH
    tot_th = min(DEFAULT_FATIGUE_TOT_TH, statistics.median(tot_d) - 1.5 * _mad(tot_d)) if len(tot_d) >= 4 and _mad(tot_d) > 1e-9 else DEFAULT_FATIGUE_TOT_TH
    fatigue_runs = sum(1 for i in range(len(rmse_d)) if rmse_d[i] > rmse_th or tot_d[i] < tot_th or (i < len(raw_fat) and raw_fat[i]))
    fatigue_dom = bool((run_count > 0 and fatigue_runs >= max(1, run_count // 2)) or mean_rmse_d > rmse_th or mean_tot_d < tot_th)

    c_over = bool(over_r and mean_over > CHRONIC_BIAS_THRESHOLD and mean_over >= mean_under and s_lo > 0.0)
    c_under = bool(under_r and mean_under > CHRONIC_BIAS_THRESHOLD and mean_under > mean_over and s_hi < 0.0)
    c_lag = bool(lags and mean_lag < -CHRONIC_LAG_THRESHOLD_DEG and l_hi < 0.0)
    c_lead = bool(lags and mean_lag > CHRONIC_LAG_THRESHOLD_DEG and l_lo > 0.0)

    allow = False
    if run_count < min_runs:
        status, action, reason = "insufficient_data", "collect_more_data", f"Need >= {min_runs} valid runs in context {context_key} (have {run_count})."
    elif distinct_days < min_days:
        status, action, reason = "single_day_blocked", "collect_multi_day_data", f"Need >= {min_days} distinct calendar days (have {distinct_days})."
    elif fatigue_dom:
        status, action, reason = "fatigue_confounded", "hold_fatigue", "Q4 vs Q1 degradation indicates session fatigue; permanent sensitivity change blocked."
    elif c_over:
        status, action, allow = "ready", "consider_slower_sens", True
        reason = f"Chronic overshoot ({mean_over:.2%}, CI95 [{s_lo:.3f}, {s_hi:.3f}]) across {distinct_days} days."
    elif c_under:
        status, action, allow = "ready", "consider_faster_sens", True
        reason = f"Chronic undershoot ({mean_under:.2%}, CI95 [{s_lo:.3f}, {s_hi:.3f}]) across {distinct_days} days."
    elif c_lag:
        status, action, allow = "ready", "consider_faster_sens", True
        reason = f"Chronic tracking lag ({mean_lag:.3f} deg, CI95 [{l_lo:.3f}, {l_hi:.3f}]) across {distinct_days} days."
    elif c_lead:
        status, action, allow = "ready", "consider_slower_sens", True
        reason = f"Chronic tracking lead ({mean_lag:.3f} deg, CI95 [{l_lo:.3f}, {l_hi:.3f}]) across {distinct_days} days."
    else:
        status, action, reason = "ready", "hold_base", "No statistically significant chronic bias detected across multi-day window."

    return {
        "status": status, "allow_permanent_change": allow, "recommended_action": action, "reason": reason,
        "context_key": context_key, "target_cm360": _safe_float(ref_cm, 3), "filtered_out_runs": filtered_out,
        "run_count": run_count, "distinct_days": distinct_days, "fatigue_runs": fatigue_runs,
        "fatigue_dominant": fatigue_dom, "fatigue_rmse_threshold": _safe_float(rmse_th, 4),
        "fatigue_tot_threshold": _safe_float(tot_th, 2), "mean_rmse_delta_q4_q1": _safe_float(mean_rmse_d, 4),
        "mean_tot_delta_q4_q1": _safe_float(mean_tot_d, 2), "mean_overshoot_rate": _safe_float(mean_over, 4),
        "mean_undershoot_rate": _safe_float(mean_under, 4), "mean_signed_overshoot_ratio": _safe_float(mean_signed, 4),
        "signed_bias_ci_low": _safe_float(s_lo, 4), "signed_bias_ci_high": _safe_float(s_hi, 4),
        "chronic_overshoot": c_over, "chronic_undershoot": c_under,
        "tracking_lag_bias_deg": _safe_float(mean_lag, 4), "tracking_lag_ci_low": _safe_float(l_lo, 4),
        "tracking_lag_ci_high": _safe_float(l_hi, 4),
        "mean_reactive_latency_ms": _safe_float(mean_react, 2) if mean_react is not None else None,
        "mean_angular_rmse_deg": _safe_float(mean_armse, 4),
        "sparc_trend": _safe_float(_linear_slope(sparcs), 5), "ldlj_trend": _safe_float(_linear_slope(ldljs), 5),
        "mean_tot_pct": _safe_float(mean_tot, 2), "tot_trend": _safe_float(_linear_slope(tots), 4),
    }


def generate_ab_block_order(seed: int = 42, blocks: int = 3, bands: Sequence[str] = AB_BANDS) -> list[str]:
    """Generate a deterministic randomized block order with zero consecutive boundary repeats."""
    if blocks < 1:
        raise ValueError(f"blocks must be >= 1, got {blocks}")
    band_list = list(bands)
    if not band_list:
        raise ValueError("bands must be non-empty.")
    rng = random.Random(seed)
    order: list[str] = []
    for _ in range(blocks):
        block = list(band_list)
        rng.shuffle(block)
        if order and len(block) > 1 and block[0] == order[-1]:
            swap_idx = next((i for i in range(1, len(block)) if block[i] != order[-1]), 1)
            block[0], block[swap_idx] = block[swap_idx], block[0]
        order.extend(block)
    return order


def _parse_sweep_entry(entry: Mapping[str, object]) -> dict[str, float]:
    parsed: dict[str, float] = {}
    if "score" in entry:
        parsed["score"] = float(entry["score"])  # type: ignore[arg-type]
    for src, dst in (
        ("acc_or_tot", "acc_or_tot"), ("tot_pct", "acc_or_tot"), ("acc_pct", "acc_or_tot"),
        ("avg_ttk_ms", "avg_ttk_ms"), ("angular_rmse_deg", "error_deg"), ("mean_shot_error_deg", "error_deg"),
        ("sparc", "sparc"), ("ldlj", "ldlj"), ("log_dimensionless_jerk", "ldlj"),
        ("overshoot_rate", "overshoot"), ("overshoot", "overshoot"),
        ("corrective_ms", "corrective_ms"), ("reactive_latency_ms", "reactive_latency_ms"),
        ("path_efficiency", "path_efficiency"), ("optimal_choice", "optimal_choice"),
    ):
        if src in entry and entry[src] is not None:
            parsed[dst] = float(entry[src])  # type: ignore[arg-type]
    for src, dst in (
        ("mean_signed_error_ratio", "abs_signed_error_ratio"), ("signed_error_ratio", "abs_signed_error_ratio"),
        ("timing_offset_ms", "abs_timing_offset_ms"), ("signed_lag_bias_deg", "abs_signed_lag_bias_deg"),
    ):
        if src in entry and entry[src] is not None:
            parsed[dst] = abs(float(entry[src]))  # type: ignore[arg-type]
    # Unilateral fatigue ONLY: warming up (Q4 better than Q1) incurs 0.0 penalty.
    if "rmse_q4" in entry and "rmse_q1" in entry:
        parsed["fatigue_rmse"] = max(0.0, float(entry["rmse_q4"]) - float(entry["rmse_q1"]))  # type: ignore[arg-type]
    if "tot_q1" in entry and "tot_q4" in entry:
        parsed["fatigue_tot"] = max(0.0, float(entry["tot_q1"]) - float(entry["tot_q4"]))  # type: ignore[arg-type]
    if "fatigue_delta" in entry:
        parsed["fatigue"] = max(0.0, float(entry["fatigue_delta"]))  # type: ignore[arg-type]
    elif "fatigue" in entry:
        parsed["fatigue"] = max(0.0, float(entry["fatigue"]))  # type: ignore[arg-type]
    return parsed


def _cluster_robust_se(diffs_by_day: dict[str, list[float]]) -> float | None:
    day_means = [statistics.fmean(vals) for vals in diffs_by_day.values() if vals]
    d_cnt = len(day_means)
    if d_cnt < 2:
        return None
    grand = statistics.fmean(day_means)
    return math.sqrt(max(0.0, sum((m - grand) ** 2 for m in day_means) / (d_cnt * (d_cnt - 1))))


def evaluate_ab_sweep(
    results_by_band: Mapping[str, Sequence[object]],
    *,
    pad_width_cm: float | None = None,
    band_cm360: Mapping[str, float] | None = None,
) -> dict[str, object]:
    """Evaluate A/B sweep with washout drop, unilateral fatigue, block-centering, cluster SE & pad cap."""
    pad_max = (PAD_CM360_FACTOR * pad_width_cm) if (pad_width_cm is not None and pad_width_cm > 0.0) else None
    pad_max_r = _safe_float(pad_max, 3) if pad_max is not None else None
    flat_items: list[tuple[str, dict[str, float], str | None, str | None]] = []
    washout_dropped = 0

    for band, runs in results_by_band.items():
        for entry in runs:
            if isinstance(entry, (int, float)):
                flat_items.append((band, {"score": float(entry)}, None, None))
            elif isinstance(entry, dict):
                if bool(entry.get("is_washout", False)):
                    washout_dropped += 1
                    continue
                bid = str(entry["block_id"]) if entry.get("block_id") is not None else None
                day = str(entry["day"]) if entry.get("day") is not None else None
                flat_items.append((band, _parse_sweep_entry(entry), bid, day))

    if not flat_items:
        return {
            "selected_band": "base", "changed_from_base": False, "washout_dropped": washout_dropped,
            "pad_max_cm360": pad_max_r, "blocked_by_pad": [],
            "reason": "No non-washout A/B sweep results provided.", "bands": {},
        }

    if any(any(k in it for k in _METRIC_WEIGHTS) for _, it, _, _ in flat_items):
        present = [k for k in _METRIC_WEIGHTS if sum(1 for _, it, _, _ in flat_items if k in it) >= 2]
        z_map = {k: _zscore_list([it.get(k, 0.0) for _, it, _, _ in flat_items]) for k in present}
        w_sum = sum(abs(_METRIC_WEIGHTS[k]) for k in present) or 1.0
        scores = [sum(_METRIC_WEIGHTS[k] * z_map[k][i] for k in present) / w_sum for i in range(len(flat_items))]
    else:
        scores = [it.get("score", 0.0) for _, it, _, _ in flat_items]

    block_groups: dict[str, list[int]] = {}
    for idx, (_, _, bid, _) in enumerate(flat_items):
        if bid is not None:
            block_groups.setdefault(bid, []).append(idx)
    block_centered = bool(block_groups)
    for idxs in block_groups.values():
        b_mean = statistics.fmean(scores[i] for i in idxs)
        for i in idxs:
            scores[i] -= b_mean

    scores_by_band: dict[str, list[float]] = {b: [] for b in results_by_band}
    by_band_block: dict[str, dict[str, list[tuple[float, str | None]]]] = {}
    for idx, (band, _, bid, day) in enumerate(flat_items):
        scores_by_band.setdefault(band, []).append(scores[idx])
        if bid is not None:
            by_band_block.setdefault(band, {}).setdefault(bid, []).append((scores[idx], day))

    band_stats: dict[str, dict[str, float | int | None]] = {}
    for band, vals in scores_by_band.items():
        if not vals:
            continue
        mean, se, ci_lo, ci_hi = _mean_ci95(vals)
        band_stats[band] = {
            "n": len(vals), "mean": _safe_float(mean, 4),
            "std": _safe_float(statistics.stdev(vals) if len(vals) >= 2 else 0.0, 4),
            "se": _safe_float(se, 4), "ci_low": _safe_float(ci_lo, 4), "ci_high": _safe_float(ci_hi, 4),
            "ci_margin": _safe_float(1.96 * se, 4), "se_cluster": None,
        }

    blocked = [b for b in band_stats if pad_max is not None and band_cm360 and b in band_cm360 and float(band_cm360[b]) > pad_max]
    if "base" not in band_stats:
        eligible = [b for b in band_stats if b not in blocked] or list(band_stats)
        best = max(eligible, key=lambda b: float(band_stats[b]["mean"] or 0.0))
        return {
            "selected_band": best, "changed_from_base": False, "washout_dropped": washout_dropped,
            "block_centered": block_centered, "pad_max_cm360": pad_max_r, "blocked_by_pad": blocked,
            "reason": "Base band missing; reported highest eligible mean band without switching.", "bands": band_stats,
        }

    base = band_stats["base"]
    base_mean, base_margin = float(base["mean"] or 0.0), float(base["ci_margin"] or 0.0)
    selected, best_delta, best_thresh = "base", 0.0, 0.0
    for band, st in band_stats.items():
        if band == "base" or band in blocked or int(st["n"] or 0) < 2 or int(base["n"] or 0) < 2:
            continue
        delta = float(st["mean"] or 0.0) - base_mean
        diff_margin = math.hypot(float(st["ci_margin"] or 0.0), base_margin)
        diffs_by_day: dict[str, list[float]] = {}
        for bid, b_entries in by_band_block.get(band, {}).items():
            base_entries = by_band_block.get("base", {}).get(bid)
            if not base_entries:
                continue
            day_k = next((d for _, d in b_entries if d is not None), None) or next((d for _, d in base_entries if d is not None), None)
            if day_k is not None:
                diffs_by_day.setdefault(day_k, []).append(statistics.fmean(v for v, _ in b_entries) - statistics.fmean(v for v, _ in base_entries))
        se_cluster = _cluster_robust_se(diffs_by_day)
        if se_cluster is not None:
            st["se_cluster"] = _safe_float(se_cluster, 4)
            diff_margin = 1.96 * se_cluster
        if delta > diff_margin and delta > best_delta:
            selected, best_delta, best_thresh = band, delta, diff_margin

    changed = selected != "base"
    return {
        "selected_band": selected, "changed_from_base": changed, "washout_dropped": washout_dropped,
        "block_centered": block_centered, "pad_max_cm360": pad_max_r, "blocked_by_pad": blocked,
        "reason": f"{selected} beat base by +{best_delta:.4f} (> 95% CI margin {best_thresh:.4f})." if changed else "No eligible candidate band exceeded the 95% confidence uncertainty margin over base.",
        "bands": band_stats,
    }


def suggest_training_sens(base_cm360: float, overshoot_rate: float, undershoot_rate: float) -> dict[str, object]:
    """Temporary error-augmentation training sens (RefleK's style); revert always required."""
    if base_cm360 <= 0.0:
        raise ValueError(f"base_cm360 must be > 0, got {base_cm360}")
    if overshoot_rate > CHRONIC_BIAS_THRESHOLD and overshoot_rate >= undershoot_rate:
        rounds = int(max(5, min(10, 5 + round(min(1.0, (overshoot_rate - CHRONIC_BIAS_THRESHOLD) / 0.45) * 5))))
        return {
            "recommended": True, "direction": "faster_sens", "multiplier": round(1.0 + TRAINING_SENS_DELTA, 2),
            "base_cm360": _safe_float(base_cm360, 3), "training_cm360": _safe_float(base_cm360 / (1.0 + TRAINING_SENS_DELTA), 3),
            "rounds": rounds, "revert_required": True, "rationale": "Chronic overshoot > 45%: +10% temporary sens forces micro-control.",
        }
    if undershoot_rate > CHRONIC_BIAS_THRESHOLD and undershoot_rate > overshoot_rate:
        rounds = int(max(5, min(10, 5 + round(min(1.0, (undershoot_rate - CHRONIC_BIAS_THRESHOLD) / 0.45) * 5))))
        return {
            "recommended": True, "direction": "slower_sens", "multiplier": round(1.0 - TRAINING_SENS_DELTA, 2),
            "base_cm360": _safe_float(base_cm360, 3), "training_cm360": _safe_float(base_cm360 / (1.0 - TRAINING_SENS_DELTA), 3),
            "rounds": rounds, "revert_required": True, "rationale": "Chronic undershoot > 45%: -10% temporary sens trains decisive flicks.",
        }
    return {
        "recommended": False, "direction": "none", "multiplier": 1.0,
        "base_cm360": _safe_float(base_cm360, 3), "training_cm360": _safe_float(base_cm360, 3),
        "rounds": 0, "revert_required": False, "rationale": "Balanced overshoot/undershoot profile; no temporary training sens needed.",
    }


def analyze_sessions_dir(
    sessions_dir: str | Path,
    *,
    window_size: int = 100,
    pad_width_cm: float | None = None,
    target_cm360: float | None = None,
) -> dict[str, object]:
    """Run passive window, training drill, Thompson band & GP-UCB suggestion on a sessions dir."""
    paired = load_sessions_dir(sessions_dir, require_adraw=False)
    passive = analyze_passive_window(paired, window_size=window_size, target_cm360=target_cm360)
    base_cm = float(target_cm360) if target_cm360 is not None else (paired[-1][0].cm360 if paired else 40.0)
    pad_max = (PAD_CM360_FACTOR * pad_width_cm) if (pad_width_cm is not None and pad_width_cm > 0.0) else None
    training = suggest_training_sens(base_cm, float(passive["mean_overshoot_rate"]), float(passive["mean_undershoot_rate"]))

    last_sc = paired[-1][0].scenario_idx if paired else 0
    same_sc = [(r, s) for r, s in paired if r.scenario_idx == last_sc and r.cm360 > 0.0 and r.score > 0]
    scores = [float(r.score) for r, _ in same_sc]
    scale = max(scores) if scores else 1.0
    gp_obs = [(float(r.cm360), float(r.score) / scale) for r, _ in same_sc]
    gp_suggestion = gp_suggest_next_cm360(gp_obs, pad_width_cm=pad_width_cm)
    next_band = thompson_select_band({b: 0.0 for b in LOCAL_AB_BANDS}, {b: 0.01 for b in LOCAL_AB_BANDS}, seed=42)

    recommended_cm = base_cm
    if passive["allow_permanent_change"]:
        recommended_cm = base_cm / 1.08 if passive["recommended_action"] == "consider_faster_sens" else (base_cm / 0.92 if passive["recommended_action"] == "consider_slower_sens" else base_cm)
    if pad_max is not None:
        recommended_cm = min(recommended_cm, pad_max)
    confidence = "high" if passive["allow_permanent_change"] else ("low" if passive["status"] == "insufficient_data" else "medium")

    return {
        "action": passive["recommended_action"], "recommended_cm360": _safe_float(recommended_cm, 3),
        "pad_max_cm360": _safe_float(pad_max, 3) if pad_max is not None else None,
        "confidence": confidence, "reason": passive["reason"], "passive": passive,
        "training_sens": training, "next_band_suggestion": next_band,
        "gp_suggestion": gp_suggestion, "ab_block_order_example": generate_ab_block_order(seed=42, blocks=3),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="adrenalina Phase 8 sensitivity finder analyzer.")
    parser.add_argument("--sessions", default="data/sessions", help="Directory with sessions.csv and .adraw files.")
    parser.add_argument("--window", type=int, default=100, help="Rolling window size (default: 100).")
    parser.add_argument("--pad-cm", type=float, default=None, help="Usable mousepad width in cm (anti-snail cap).")
    parser.add_argument("--target-cm360", type=float, default=None, help="Optional context cm/360 override.")
    parser.add_argument("--json", action="store_true", help="Emit full JSON report.")
    args = parser.parse_args(argv)
    report = analyze_sessions_dir(args.sessions, window_size=args.window, pad_width_cm=args.pad_cm, target_cm360=args.target_cm360)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    pw, gp = report["passive"], report["gp_suggestion"]
    print(f"SENS FINDER | action={report['action']} rec_cm360={report['recommended_cm360']} pad_max={report['pad_max_cm360']} conf={report['confidence']}")
    print(f"  Passive: status={pw['status']} context={pw['context_key']} runs={pw['run_count']} days={pw['distinct_days']} filtered={pw['filtered_out_runs']} fatigue={pw['fatigue_dominant']}")
    print(f"  Bias: over={pw['mean_overshoot_rate']:.2%} under={pw['mean_undershoot_rate']:.2%} lag={pw['tracking_lag_bias_deg']:.3f}deg | GP next={gp['suggested_cm360']}cm")
    return 0


__all__ = [
    "AB_BANDS", "LOCAL_AB_BANDS", "MIN_PASSIVE_RUNS", "MIN_DISTINCT_DAYS", "PAD_CM360_FACTOR",
    "analyze_passive_window", "analyze_sessions_dir", "calibrate_true_dpi", "evaluate_ab_sweep",
    "generate_ab_block_order", "gp_suggest_next_cm360", "mdm_multiplier", "sprt_evaluate",
    "suggest_training_sens", "thompson_select_band", "vfov_to_hfov_deg",
]

if __name__ == "__main__":
    raise SystemExit(main())
