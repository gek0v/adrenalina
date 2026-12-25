"""Phase 8 analytics: DPI calibrator, MDM zoom multiplier, passive sens window & A/B sweep."""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.adraw_reader import AdRawSession, SessionCsvRow, load_sessions_dir
from ml.features import _safe_float, extract_session_features

CM_PER_INCH = 2.54
AB_BANDS: tuple[str, ...] = ("slow_-12%", "base", "fast_+12%")
MIN_PASSIVE_RUNS = 6
MIN_DISTINCT_DAYS = 2
CHRONIC_BIAS_THRESHOLD = 0.45
TRAINING_SENS_DELTA = 0.10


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
    x_mean = (n - 1) / 2.0
    y_mean = statistics.fmean(values)
    num = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(values))
    den = sum((i - x_mean) ** 2 for i in range(n))
    return (num / den) if den > 1e-12 else 0.0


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

    inches = physical_cm / CM_PER_INCH
    dpi_real = counts_measured / inches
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


def mdm_multiplier(
    base_fov_deg: float,
    zoom_fov_deg: float,
    coeff_p: float = 0.0,
) -> float:
    """Monitor Distance Match zoom sensitivity multiplier (coeff_p=0.0 is focal-length 0%)."""
    if not (0.0 < base_fov_deg < 180.0):
        raise ValueError(f"base_fov_deg must be in (0, 180), got {base_fov_deg}")
    if not (0.0 < zoom_fov_deg < 180.0):
        raise ValueError(f"zoom_fov_deg must be in (0, 180), got {zoom_fov_deg}")
    if coeff_p < 0.0:
        raise ValueError(f"coeff_p must be >= 0, got {coeff_p}")

    tan_base = math.tan(math.radians(base_fov_deg) * 0.5)
    tan_zoom = math.tan(math.radians(zoom_fov_deg) * 0.5)
    if coeff_p <= 1e-12:
        return tan_zoom / tan_base
    return math.atan(coeff_p * tan_zoom) / math.atan(coeff_p * tan_base)


def analyze_passive_window(
    paired: Sequence[tuple[SessionCsvRow, AdRawSession | None]],
    *,
    window_size: int = 100,
) -> dict[str, object]:
    """Passive rolling-window analyzer with multi-day anti-placebo and fatigue guardrails."""
    window = list(paired[-window_size:]) if window_size > 0 else list(paired)
    if not window:
        return {
            "status": "insufficient_data",
            "allow_permanent_change": False,
            "recommended_action": "collect_more_data",
            "reason": "No sessions available.",
            "run_count": 0,
            "distinct_days": 0,
            "fatigue_runs": 0,
            "fatigue_dominant": False,
            "mean_overshoot_rate": 0.0,
            "mean_undershoot_rate": 0.0,
            "mean_signed_overshoot_ratio": 0.0,
            "sparc_trend": 0.0,
            "ldlj_trend": 0.0,
            "mean_tot_pct": 0.0,
            "tot_trend": 0.0,
        }

    days = {_parse_date_key(row.timestamp) for row, _ in window if row.timestamp.strip()}
    distinct_days = len(days)
    run_count = len(window)

    overshoot_rates: list[float] = []
    undershoot_rates: list[float] = []
    signed_ratios: list[float] = []
    sparc_vals: list[float] = []
    ldlj_vals: list[float] = []
    tot_vals: list[float] = []
    rmse_deltas: list[float] = []
    tot_deltas: list[float] = []
    fatigue_runs = 0

    for row, sess in window:
        tot_vals.append(float(row.acc_or_tot))
        if sess is None:
            continue
        feats = extract_session_features(sess)
        flick = feats["flick"]
        fatigue = feats["fatigue"]
        if isinstance(flick, dict) and int(flick.get("flick_count", 0)) > 0:
            overshoot_rates.append(float(flick["overshoot_rate"]))
            undershoot_rates.append(float(flick["undershoot_rate"]))
            signed_ratios.append(float(flick["mean_signed_error_ratio"]))
        sparc_vals.append(float(feats["sparc"]))
        ldlj_vals.append(float(feats["log_dimensionless_jerk"]))
        if isinstance(fatigue, dict):
            rmse_deltas.append(float(fatigue["rmse_delta_q4_q1"]))
            tot_deltas.append(float(fatigue["tot_delta_q4_q1"]))
            if bool(fatigue.get("fatigue_detected", False)):
                fatigue_runs += 1

    mean_over = statistics.fmean(overshoot_rates) if overshoot_rates else 0.0
    mean_under = statistics.fmean(undershoot_rates) if undershoot_rates else 0.0
    mean_signed = statistics.fmean(signed_ratios) if signed_ratios else 0.0
    mean_tot = statistics.fmean(tot_vals) if tot_vals else 0.0
    mean_rmse_delta = statistics.fmean(rmse_deltas) if rmse_deltas else 0.0
    mean_tot_delta = statistics.fmean(tot_deltas) if tot_deltas else 0.0
    fatigue_dominant = bool(
        (fatigue_runs >= max(1, run_count // 2))
        or mean_rmse_delta > 0.5
        or mean_tot_delta < -5.0
    )

    allow_permanent_change = False
    if run_count < MIN_PASSIVE_RUNS:
        status = "insufficient_data"
        action = "collect_more_data"
        reason = f"Need >= {MIN_PASSIVE_RUNS} valid runs (have {run_count})."
    elif distinct_days < MIN_DISTINCT_DAYS:
        status = "single_day_blocked"
        action = "collect_multi_day_data"
        reason = f"Need >= {MIN_DISTINCT_DAYS} distinct calendar days (have {distinct_days})."
    elif fatigue_dominant:
        status = "fatigue_confounded"
        action = "hold_fatigue"
        reason = "Q4 vs Q1 drift indicates session fatigue; permanent sensitivity change blocked."
    elif mean_over > CHRONIC_BIAS_THRESHOLD and mean_over >= mean_under:
        status = "ready"
        action = "consider_slower_sens"
        reason = f"Chronic overshoot ({mean_over:.2%}) across {distinct_days} days without fatigue."
        allow_permanent_change = True
    elif mean_under > CHRONIC_BIAS_THRESHOLD and mean_under > mean_over:
        status = "ready"
        action = "consider_faster_sens"
        reason = f"Chronic undershoot ({mean_under:.2%}) across {distinct_days} days without fatigue."
        allow_permanent_change = True
    else:
        status = "ready"
        action = "hold_base"
        reason = "No chronic overshoot/undershoot bias detected across multi-day window."

    return {
        "status": status,
        "allow_permanent_change": allow_permanent_change,
        "recommended_action": action,
        "reason": reason,
        "run_count": run_count,
        "distinct_days": distinct_days,
        "fatigue_runs": fatigue_runs,
        "fatigue_dominant": fatigue_dominant,
        "mean_rmse_delta_q4_q1": _safe_float(mean_rmse_delta, 4),
        "mean_tot_delta_q4_q1": _safe_float(mean_tot_delta, 2),
        "mean_overshoot_rate": _safe_float(mean_over, 4),
        "mean_undershoot_rate": _safe_float(mean_under, 4),
        "mean_signed_overshoot_ratio": _safe_float(mean_signed, 4),
        "sparc_trend": _safe_float(_linear_slope(sparc_vals), 5),
        "ldlj_trend": _safe_float(_linear_slope(ldlj_vals), 5),
        "mean_tot_pct": _safe_float(mean_tot, 2),
        "tot_trend": _safe_float(_linear_slope(tot_vals), 4),
    }


def generate_ab_block_order(seed: int = 42, blocks: int = 3) -> list[str]:
    """Generate a deterministic randomized block order of slow_-12%, base, and fast_+12%."""
    if blocks < 1:
        raise ValueError(f"blocks must be >= 1, got {blocks}")
    rng = random.Random(seed)
    order: list[str] = []
    for _ in range(blocks):
        block = list(AB_BANDS)
        rng.shuffle(block)
        order.extend(block)
    return order


def _zscore_dict(values: list[float]) -> list[float]:
    if len(values) < 2:
        return [0.0] * len(values)
    mean = statistics.fmean(values)
    std = statistics.pstdev(values)
    if std <= 1e-12:
        return [0.0] * len(values)
    return [(v - mean) / std for v in values]


def evaluate_ab_sweep(results_by_band: dict[str, Sequence[object]]) -> dict[str, object]:
    """Evaluate A/B sensitivity sweep bands using composite normalized score and 95% CI."""
    metric_weights: dict[str, float] = {
        "sparc": 0.20,
        "ldlj": 0.15,
        "overshoot": -0.20,
        "tot_or_acc": 0.35,
        "fatigue": -0.10,
    }
    flat_items: list[tuple[str, dict[str, float]]] = []
    for band, runs in results_by_band.items():
        for entry in runs:
            if isinstance(entry, (int, float)):
                flat_items.append((band, {"score": float(entry)}))
                continue
            if not isinstance(entry, dict):
                continue
            parsed: dict[str, float] = {}
            if "score" in entry:
                parsed["score"] = float(entry["score"])
            if "sparc" in entry:
                parsed["sparc"] = float(entry["sparc"])
            if "ldlj" in entry:
                parsed["ldlj"] = float(entry["ldlj"])
            if "overshoot_rate" in entry:
                parsed["overshoot"] = float(entry["overshoot_rate"])
            elif "overshoot" in entry:
                parsed["overshoot"] = float(entry["overshoot"])
            if "tot_pct" in entry:
                parsed["tot_or_acc"] = float(entry["tot_pct"])
            elif "acc_pct" in entry:
                parsed["tot_or_acc"] = float(entry["acc_pct"])
            if "fatigue_delta" in entry:
                parsed["fatigue"] = abs(float(entry["fatigue_delta"]))
            elif "fatigue" in entry:
                parsed["fatigue"] = abs(float(entry["fatigue"]))
            flat_items.append((band, parsed))

    if not flat_items:
        return {
            "selected_band": "base",
            "changed_from_base": False,
            "reason": "No A/B sweep results provided.",
            "bands": {},
        }

    has_composite = any(any(k in item for k in metric_weights) for _, item in flat_items)
    scores_by_band: dict[str, list[float]] = {b: [] for b in results_by_band}

    if has_composite:
        present_metrics = [
            k for k in metric_weights if sum(1 for _, it in flat_items if k in it) >= 2
        ]
        z_map: dict[str, list[float]] = {}
        for k in present_metrics:
            col = [it.get(k, 0.0) for _, it in flat_items]
            z_map[k] = _zscore_dict(col)
        weight_sum = sum(abs(metric_weights[k]) for k in present_metrics) or 1.0
        for idx, (band, _) in enumerate(flat_items):
            composite = sum(metric_weights[k] * z_map[k][idx] for k in present_metrics) / weight_sum
            scores_by_band.setdefault(band, []).append(composite)
    else:
        for band, item in flat_items:
            if "score" in item:
                scores_by_band.setdefault(band, []).append(item["score"])

    band_stats: dict[str, dict[str, float | int]] = {}
    for band, vals in scores_by_band.items():
        if not vals:
            continue
        mean = statistics.fmean(vals)
        std = statistics.stdev(vals) if len(vals) >= 2 else 0.0
        se = std / math.sqrt(len(vals)) if len(vals) >= 2 else 0.0
        margin = 1.96 * se
        band_stats[band] = {
            "n": len(vals),
            "mean": _safe_float(mean, 4),
            "std": _safe_float(std, 4),
            "se": _safe_float(se, 4),
            "ci_low": _safe_float(mean - margin, 4),
            "ci_high": _safe_float(mean + margin, 4),
            "ci_margin": _safe_float(margin, 4),
        }

    if "base" not in band_stats:
        best_band = max(band_stats, key=lambda b: float(band_stats[b]["mean"]))
        return {
            "selected_band": best_band,
            "changed_from_base": False,
            "reason": "Base band missing; reported highest mean band without switching.",
            "bands": band_stats,
        }

    base = band_stats["base"]
    base_mean = float(base["mean"])
    base_margin = float(base["ci_margin"])
    selected = "base"
    best_delta = 0.0
    best_thresh = 0.0

    for band, st in band_stats.items():
        if band == "base" or int(st["n"]) < 2 or int(base["n"]) < 2:
            continue
        delta = float(st["mean"]) - base_mean
        diff_margin = math.hypot(float(st["ci_margin"]), base_margin)
        if delta > diff_margin and delta > best_delta:
            selected = band
            best_delta = delta
            best_thresh = diff_margin

    changed = selected != "base"
    reason = (
        f"{selected} beat base by +{best_delta:.4f} (> 95% CI diff margin {best_thresh:.4f})."
        if changed
        else "No candidate band exceeded the 95% confidence uncertainty margin over base."
    )
    return {
        "selected_band": selected,
        "changed_from_base": changed,
        "reason": reason,
        "bands": band_stats,
    }


def suggest_training_sens(
    base_cm360: float,
    overshoot_rate: float,
    undershoot_rate: float,
) -> dict[str, object]:
    """Temporary error-augmentation training sens (RefleK's style); revert always required."""
    if base_cm360 <= 0.0:
        raise ValueError(f"base_cm360 must be > 0, got {base_cm360}")

    if overshoot_rate > CHRONIC_BIAS_THRESHOLD and overshoot_rate >= undershoot_rate:
        # +10% higher sensitivity (lower cm/360) forces finer micro-control.
        severity = min(1.0, (overshoot_rate - CHRONIC_BIAS_THRESHOLD) / 0.45)
        rounds = 5 + round(severity * 5)
        return {
            "recommended": True,
            "direction": "faster_sens",
            "multiplier": round(1.0 + TRAINING_SENS_DELTA, 2),
            "base_cm360": _safe_float(base_cm360, 3),
            "training_cm360": _safe_float(base_cm360 / (1.0 + TRAINING_SENS_DELTA), 3),
            "rounds": int(max(5, min(10, rounds))),
            "revert_required": True,
            "rationale": "Chronic overshoot > 45%: +10% temporary sens forces micro-control.",
        }

    if undershoot_rate > CHRONIC_BIAS_THRESHOLD and undershoot_rate > overshoot_rate:
        # -10% slower sensitivity (higher cm/360) trains decisive flicks.
        severity = min(1.0, (undershoot_rate - CHRONIC_BIAS_THRESHOLD) / 0.45)
        rounds = 5 + round(severity * 5)
        return {
            "recommended": True,
            "direction": "slower_sens",
            "multiplier": round(1.0 - TRAINING_SENS_DELTA, 2),
            "base_cm360": _safe_float(base_cm360, 3),
            "training_cm360": _safe_float(base_cm360 / (1.0 - TRAINING_SENS_DELTA), 3),
            "rounds": int(max(5, min(10, rounds))),
            "revert_required": True,
            "rationale": "Chronic undershoot > 45%: -10% temporary sens trains decisive flicks.",
        }

    return {
        "recommended": False,
        "direction": "none",
        "multiplier": 1.0,
        "base_cm360": _safe_float(base_cm360, 3),
        "training_cm360": _safe_float(base_cm360, 3),
        "rounds": 0,
        "revert_required": False,
        "rationale": "Balanced overshoot/undershoot profile; no temporary training sens needed.",
    }


def analyze_sessions_dir(sessions_dir: str | Path, *, window_size: int = 100) -> dict[str, object]:
    """Run passive sensitivity window analysis and temporary drill suggestion on a sessions dir."""
    paired = load_sessions_dir(sessions_dir)
    passive = analyze_passive_window(paired, window_size=window_size)
    base_cm = paired[-1][0].cm360 if paired else 40.0
    training = suggest_training_sens(
        base_cm360=base_cm,
        overshoot_rate=float(passive["mean_overshoot_rate"]),
        undershoot_rate=float(passive["mean_undershoot_rate"]),
    )
    return {
        "passive_window": passive,
        "training_sens": training,
        "ab_block_order_example": generate_ab_block_order(seed=42, blocks=3),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="adrenalina Phase 8 sensitivity finder analyzer.")
    parser.add_argument("--sessions", default="data/sessions", help="Directory with sessions.csv and .adraw files.")
    parser.add_argument("--window", type=int, default=100, help="Rolling window size (default: 100).")
    parser.add_argument("--json", action="store_true", help="Emit full JSON report.")
    args = parser.parse_args(argv)

    report = analyze_sessions_dir(args.sessions, window_size=args.window)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    pw = report["passive_window"]
    ts = report["training_sens"]
    print(
        f"SENS FINDER | status={pw['status']} runs={pw['run_count']} "
        f"days={pw['distinct_days']} allow_change={pw['allow_permanent_change']}"
    )
    print(
        f"  Bias: overshoot={pw['mean_overshoot_rate']:.2%} undershoot={pw['mean_undershoot_rate']:.2%} "
        f"fatigue_runs={pw['fatigue_runs']} action={pw['recommended_action']}"
    )
    print(
        f"  Training sens: recommended={ts['recommended']} dir={ts['direction']} "
        f"cm360={ts['training_cm360']} rounds={ts['rounds']} revert={ts['revert_required']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
