"""Phase 6 analytics: RESULTS+ polar grid, 2D error heatmap, pace ceiling & CSV export."""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Callable, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.adraw_reader import (
    FLAG_ON_TARGET,
    FLAG_SHOT_EVENT,
    FLAG_SWITCH_FLIP,
    SCENARIO_NAMES,
    AdRawSession,
    AdTelemSample,
    SessionCsvRow,
    load_sessions_dir,
)
from ml.features import (
    DEFAULT_RESAMPLE_HZ,
    MIN_VALID_DT_NS,
    _angular_error_deg,
    _safe_float,
    _wrap_delta_deg,
    compute_angular_speed_profile,
    compute_sparc,
    resample_uniform,
)

OCTANTS: tuple[str, ...] = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
BANDS: tuple[str, ...] = ("micro", "medium", "long")
TRIAL_CSV_COLUMNS: tuple[str, ...] = (
    "trial_idx", "start_ms", "end_ms", "rt_ms", "mt_ms", "dist_deg",
    "octant", "band", "signed_overshoot_ratio", "along_err_deg",
    "cross_err_deg", "click_speed_deg_s", "submovements",
    "path_efficiency", "hit", "streak", "effective_dps", "ttk_ms",
)
_REACTION_SPEED_DEG_S = 15.0
_REACTION_DISP_DEG = 0.15
_PHASE_NAMES = ("rt_ms", "ballistic_ms", "corrective_ms", "confirm_ms")


def _percentile(values: Sequence[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    pos = max(0.0, min(1.0, q)) * (len(ordered) - 1)
    lo = int(math.floor(pos))
    hi = min(len(ordered) - 1, lo + 1)
    return float(ordered[lo] + (pos - lo) * (ordered[hi] - ordered[lo]))


def classify_octant(dyaw: float, dpitch: float) -> str:
    """Classify target displacement (dyaw, dpitch) into one of 8 compass octants."""
    angle = math.degrees(math.atan2(dpitch, dyaw)) % 360.0
    sector = int(((angle + 22.5) % 360.0) // 45.0)
    return ("E", "NE", "N", "NW", "W", "SW", "S", "SE")[sector]


def classify_band(dist_deg: float) -> str:
    """Classify flick angular distance into micro (<5°), medium (5-15°), or long (>15°)."""
    if dist_deg < 5.0:
        return "micro"
    return "medium" if dist_deg <= 15.0 else "long"


def build_context_key(map_id: str, map_hash: str, cm360: float, dpi: float, vfov: float) -> str:
    """Build strict comparison key locking map, sensitivity (0.5cm grid), DPI, and FOV."""
    return f"{map_id}|{map_hash[:8]}|cm={round(cm360 * 2) / 2:.1f}|dpi={round(dpi)}|vfov={round(vfov, 1)}"


def detect_context_breaks(
    rows: Sequence[SessionCsvRow],
    *,
    map_id_fn: Callable[[SessionCsvRow], str] | None = None,
    map_hash_fn: Callable[[SessionCsvRow], str] | None = None,
) -> list[int]:
    """Return row indices where strict context_key changed from the previous session."""
    if len(rows) < 2:
        return []
    breaks: list[int] = []
    prev_key: str | None = None
    for idx, row in enumerate(rows):
        map_id = map_id_fn(row) if map_id_fn else SCENARIO_NAMES.get(row.scenario_idx, f"sc{row.scenario_idx}")
        map_hash = map_hash_fn(row) if map_hash_fn else f"game{row.game_idx:04d}"
        key = build_context_key(map_id, map_hash, row.cm360, row.dpi, row.vfov)
        if prev_key is not None and key != prev_key:
            breaks.append(idx)
        prev_key = key
    return breaks


def _sample_speed_at(samples: Sequence[AdTelemSample], idx: int) -> float:
    """Instantaneous camera angular speed (deg/s) at `idx`, guarding batched dt < 50 us."""
    curr = samples[idx]
    for step_range in (range(idx - 1, -1, -1), range(idx + 1, len(samples))):
        for j in step_range:
            dt_ns = abs(curr.t_ns - samples[j].t_ns)
            if dt_ns >= MIN_VALID_DT_NS:
                dy = _wrap_delta_deg(curr.cam_yaw - samples[j].cam_yaw)
                dp = curr.cam_pitch - samples[j].cam_pitch
                return math.hypot(dy, dp) / (dt_ns * 1e-9)
    return 0.0


def compute_click_while_moving(samples: Sequence[AdTelemSample]) -> dict[str, float | int]:
    """Measure residual camera angular speed (deg/s) at FLAG_SHOT_EVENT samples."""
    speeds = [_sample_speed_at(samples, i) for i, s in enumerate(samples) if s.flags & FLAG_SHOT_EVENT]
    if not speeds:
        return {"count": 0, "mean_deg_s": 0.0, "p90_deg_s": 0.0, "max_deg_s": 0.0}
    return {
        "count": len(speeds),
        "mean_deg_s": _safe_float(statistics.fmean(speeds), 2),
        "p90_deg_s": _safe_float(_percentile(speeds, 0.90), 2),
        "max_deg_s": _safe_float(max(speeds), 2),
    }


def _estimate_target_radius(
    samples: Sequence[AdTelemSample],
    explicit_radius_deg: float | None,
) -> tuple[float, str]:
    if explicit_radius_deg is not None and explicit_radius_deg > 0.0:
        return float(explicit_radius_deg), "explicit"
    on_t_errs = [
        _angular_error_deg(s.cam_yaw, s.cam_pitch, s.tgt_yaw, s.tgt_pitch)
        for s in samples if s.flags & FLAG_ON_TARGET
    ]
    if on_t_errs:
        # Uniform disk of radius R has median radial distance ≈ R / sqrt(2).
        return max(0.25, statistics.median(on_t_errs) * math.sqrt(2.0)), "median_on_target"
    all_errs = [_angular_error_deg(s.cam_yaw, s.cam_pitch, s.tgt_yaw, s.tgt_pitch) for s in samples]
    if all_errs:
        return max(0.25, statistics.median(all_errs) * math.sqrt(2.0)), "median_all_fallback"
    return 0.0, "none"


def _target_velocity_at(samples: Sequence[AdTelemSample], idx: int) -> tuple[float, float]:
    curr = samples[idx]
    for j in range(idx - 1, -1, -1):
        dt_ns = curr.t_ns - samples[j].t_ns
        if dt_ns >= MIN_VALID_DT_NS:
            dt_s = dt_ns * 1e-9
            return (
                _wrap_delta_deg(curr.tgt_yaw - samples[j].tgt_yaw) / dt_s,
                (curr.tgt_pitch - samples[j].tgt_pitch) / dt_s,
            )
    return 0.0, 0.0


def compute_edge_tracking_ratio(
    samples: Sequence[AdTelemSample],
    *,
    target_radius_deg: float | None = None,
) -> dict[str, object]:
    """Fraction of on-target time in outer ring (>0.7R) vs center (<=0.5R), plus exit bias."""
    if not samples:
        return {
            "effective_radius_deg": 0.0, "radius_source": "none", "on_target_samples": 0,
            "center_mass_ratio": 0.0, "outer_ring_ratio": 0.0, "mid_ring_ratio": 0.0,
            "trailing_exits": 0, "leading_exits": 0, "neutral_exits": 0,
        }

    radius, source = _estimate_target_radius(samples, target_radius_deg)
    has_flag = any(s.flags & FLAG_ON_TARGET for s in samples)
    on_mask = [
        bool(s.flags & FLAG_ON_TARGET)
        if has_flag
        else (_angular_error_deg(s.cam_yaw, s.cam_pitch, s.tgt_yaw, s.tgt_pitch) <= radius)
        for s in samples
    ]

    center = mid = outer = total_on = 0
    trailing_exits = leading_exits = neutral_exits = 0
    for i, s in enumerate(samples):
        if on_mask[i]:
            total_on += 1
            err = _angular_error_deg(s.cam_yaw, s.cam_pitch, s.tgt_yaw, s.tgt_pitch)
            if radius > 0.0:
                if err <= 0.5 * radius:
                    center += 1
                elif err > 0.7 * radius:
                    outer += 1
                else:
                    mid += 1
        if i > 0 and on_mask[i - 1] and not on_mask[i]:
            tv_y, tv_p = _target_velocity_at(samples, i)
            tv_norm = math.hypot(tv_y, tv_p)
            along = ((_wrap_delta_deg(s.cam_yaw - s.tgt_yaw) * tv_y + (s.cam_pitch - s.tgt_pitch) * tv_p) / tv_norm) if tv_norm >= 1.0 else 0.0
            if along < -1e-6:
                trailing_exits += 1
            elif along > 1e-6:
                leading_exits += 1
            else:
                neutral_exits += 1

    denom = max(1, total_on)
    return {
        "effective_radius_deg": _safe_float(radius, 4), "radius_source": source, "on_target_samples": total_on,
        "center_mass_ratio": _safe_float(center / denom, 4) if total_on else 0.0,
        "outer_ring_ratio": _safe_float(outer / denom, 4) if total_on else 0.0,
        "mid_ring_ratio": _safe_float(mid / denom, 4) if total_on else 0.0,
        "trailing_exits": trailing_exits, "leading_exits": leading_exits, "neutral_exits": neutral_exits,
    }


def _count_submovements(speeds: Sequence[float]) -> int:
    if len(speeds) < 3:
        return 1 if speeds else 0
    peak = max(speeds)
    if peak < _REACTION_SPEED_DEG_S:
        return 0
    smooth = (
        [speeds[0]]
        + [(speeds[i - 1] + speeds[i] + speeds[i + 1]) / 3.0 for i in range(1, len(speeds) - 1)]
        + [speeds[-1]]
    )
    min_h = max(_REACTION_SPEED_DEG_S, 0.15 * peak)
    peaks, last_peak, trough = 0, 0.0, float("inf")
    for i in range(1, len(smooth) - 1):
        val = smooth[i]
        trough = min(trough, val)
        if val >= smooth[i - 1] and val > smooth[i + 1] and val >= min_h:
            if peaks == 0 or (val - trough) >= 0.10 * peak or (last_peak - trough) >= 0.10 * peak:
                peaks, last_peak, trough = peaks + 1, val, val
    return max(1, peaks)


def _decompose_trial_phases(
    segment: Sequence[AdTelemSample],
    target_yaw: float,
    target_pitch: float,
    radius_deg: float,
) -> tuple[float, float, float, float]:
    """Split a discrete trial into (rt_ms, ballistic_ms, corrective_ms, confirm_ms)."""
    if len(segment) < 2:
        return 0.0, 0.0, 0.0, 0.0
    t0, t_end = segment[0].t_ns, segment[-1].t_ns
    total_ms = max(0.0, (t_end - t0) * 1e-6)
    if total_ms <= 0.0:
        return 0.0, 0.0, 0.0, 0.0

    rt_idx = 0
    start_s = segment[0]
    for i in range(1, len(segment)):
        disp = math.hypot(
            _wrap_delta_deg(segment[i].cam_yaw - start_s.cam_yaw),
            segment[i].cam_pitch - start_s.cam_pitch,
        )
        if disp >= _REACTION_DISP_DEG or _sample_speed_at(segment, i) >= _REACTION_SPEED_DEG_S:
            rt_idx = i
            break
    rt_ms = max(0.0, (segment[rt_idx].t_ns - t0) * 1e-6)

    enter_idx = len(segment) - 1
    if radius_deg > 0.0:
        for i in range(len(segment) - 1, rt_idx - 1, -1):
            if _angular_error_deg(segment[i].cam_yaw, segment[i].cam_pitch, target_yaw, target_pitch) <= radius_deg:
                enter_idx = i
            else:
                break
    confirm_ms = max(0.0, (t_end - segment[enter_idx].t_ns) * 1e-6)

    active_ms = max(0.0, total_ms - rt_ms - confirm_ms)
    if enter_idx <= rt_idx or active_ms <= 0.0:
        return rt_ms, active_ms, 0.0, confirm_ms

    speeds_local = [_sample_speed_at(segment, i) for i in range(rt_idx, enter_idx + 1)]
    peak_offset = max(range(len(speeds_local)), key=lambda k: speeds_local[k])
    peak_spd = speeds_local[peak_offset]
    ballistic_end_idx = enter_idx
    if peak_spd > 0.0:
        for offset in range(peak_offset + 1, len(speeds_local)):
            if speeds_local[offset] <= 0.25 * peak_spd:
                ballistic_end_idx = rt_idx + offset
                break
    ballistic_ms = max(0.0, min(active_ms, (segment[ballistic_end_idx].t_ns - segment[rt_idx].t_ns) * 1e-6))
    return rt_ms, ballistic_ms, max(0.0, active_ms - ballistic_ms), confirm_ms


def _extract_trials_with_internal(
    session: AdRawSession,
    target_radius_deg: float | None = None,
) -> tuple[list[dict[str, object]], list[tuple[float, float, float, float, float]]]:
    samples = session.samples
    if len(samples) < 2:
        return [], []

    radius, _ = _estimate_target_radius(samples, target_radius_deg)
    t0_ns = samples[0].t_ns
    trials: list[dict[str, object]] = []
    phases: list[tuple[float, float, float, float, float]] = []
    seg_start = streak = trial_idx = 0

    for i in range(1, len(samples)):
        flags = samples[i].flags
        if flags & FLAG_SWITCH_FLIP:
            seg_start = i
            continue
        if not (flags & FLAG_SHOT_EVENT):
            continue

        start_s, end_s = samples[seg_start], samples[i]
        segment = samples[seg_start : i + 1]
        dyaw = _wrap_delta_deg(end_s.tgt_yaw - start_s.cam_yaw)
        dpitch = end_s.tgt_pitch - start_s.cam_pitch
        dist_deg = math.hypot(dyaw, dpitch)
        if dist_deg < 0.05:
            seg_start = i
            continue

        ux, uy = dyaw / dist_deg, dpitch / dist_deg
        err_y = _wrap_delta_deg(end_s.cam_yaw - end_s.tgt_yaw)
        err_p = end_s.cam_pitch - end_s.tgt_pitch
        along_err = err_y * ux + err_p * uy
        cross_err = -err_y * uy + err_p * ux

        path_len = 0.0
        for a, b in zip(segment, segment[1:]):
            path_len += math.hypot(_wrap_delta_deg(b.cam_yaw - a.cam_yaw), b.cam_pitch - a.cam_pitch)

        times_s, seg_speeds = compute_angular_speed_profile(segment)
        submov = _count_submovements(seg_speeds)
        sparc = compute_sparc(resample_uniform(times_s, seg_speeds, rate_hz=DEFAULT_RESAMPLE_HZ), sample_rate_hz=DEFAULT_RESAMPLE_HZ)
        rt_ms, bal_ms, cor_ms, conf_ms = _decompose_trial_phases(segment, end_s.tgt_yaw, end_s.tgt_pitch, radius)
        total_ms = max(0.0, (end_s.t_ns - start_s.t_ns) * 1e-6)
        hit = bool(flags & FLAG_ON_TARGET)
        streak = streak + 1 if hit else 0

        trials.append({
            "trial_idx": trial_idx, "start_ms": _safe_float((start_s.t_ns - t0_ns) * 1e-6, 2),
            "end_ms": _safe_float((end_s.t_ns - t0_ns) * 1e-6, 2), "rt_ms": _safe_float(rt_ms, 2),
            "mt_ms": _safe_float(max(0.0, total_ms - rt_ms), 2), "dist_deg": _safe_float(dist_deg, 3),
            "octant": classify_octant(dyaw, dpitch), "band": classify_band(dist_deg),
            "signed_overshoot_ratio": _safe_float(along_err / dist_deg, 4),
            "along_err_deg": _safe_float(along_err, 4), "cross_err_deg": _safe_float(cross_err, 4),
            "click_speed_deg_s": _safe_float(_sample_speed_at(samples, i), 2), "submovements": submov,
            "path_efficiency": _safe_float(path_len / dist_deg, 4), "hit": hit, "streak": streak,
            "effective_dps": _safe_float((100_000.0 / total_ms) if (hit and total_ms > 0.0) else 0.0, 2),
            "ttk_ms": _safe_float(total_ms, 2),
        })
        phases.append((rt_ms, bal_ms, cor_ms, conf_ms, sparc))
        trial_idx += 1
        seg_start = i

    return trials, phases


def extract_trials(session: AdRawSession, *, target_radius_deg: float | None = None) -> list[dict[str, object]]:
    """Extract per-trial raw records for discrete shot sessions."""
    trials, _ = _extract_trials_with_internal(session, target_radius_deg=target_radius_deg)
    return trials


def compute_polar_grid(
    trials: Sequence[dict[str, object]],
    sparcs: Sequence[float] | None = None,
) -> dict[str, dict[str, dict[str, float | int]]]:
    """Aggregate trials into an 8 octants x 3 distance bands polar grid."""
    buckets: dict[tuple[str, str], list[tuple[dict[str, object], float]]] = {(o, b): [] for o in OCTANTS for b in BANDS}
    for idx, tr in enumerate(trials):
        key = (str(tr["octant"]), str(tr["band"]))
        if key in buckets:
            buckets[key].append((tr, sparcs[idx] if (sparcs is not None and idx < len(sparcs)) else 0.0))

    empty_cell: dict[str, float | int] = {
        "n": 0, "accuracy_pct": 0.0, "mean_rt_ms": 0.0, "mean_mt_ms": 0.0,
        "mean_signed_overshoot_ratio": 0.0, "overshoot_rate": 0.0, "undershoot_rate": 0.0,
        "mean_submovements": 0.0, "path_efficiency": 0.0, "mean_sparc": 0.0,
    }
    grid: dict[str, dict[str, dict[str, float | int]]] = {}
    for octant in OCTANTS:
        grid[octant] = {}
        for band in BANDS:
            items = buckets[(octant, band)]
            n = len(items)
            if not n:
                grid[octant][band] = dict(empty_cell)
                continue
            rows = [it[0] for it in items]
            grid[octant][band] = {
                "n": n,
                "accuracy_pct": _safe_float(100.0 * sum(1 for r in rows if r["hit"]) / n, 2),
                "mean_rt_ms": _safe_float(statistics.fmean(float(r["rt_ms"]) for r in rows), 2),
                "mean_mt_ms": _safe_float(statistics.fmean(float(r["mt_ms"]) for r in rows), 2),
                "mean_signed_overshoot_ratio": _safe_float(statistics.fmean(float(r["signed_overshoot_ratio"]) for r in rows), 4),
                "overshoot_rate": _safe_float(sum(1 for r in rows if float(r["signed_overshoot_ratio"]) > 0.05) / n, 4),
                "undershoot_rate": _safe_float(sum(1 for r in rows if float(r["signed_overshoot_ratio"]) < -0.05) / n, 4),
                "mean_submovements": _safe_float(statistics.fmean(float(r["submovements"]) for r in rows), 2),
                "path_efficiency": _safe_float(statistics.fmean(float(r["path_efficiency"]) for r in rows), 4),
                "mean_sparc": _safe_float(statistics.fmean(it[1] for it in items), 4),
            }
    return grid


def compute_error_heatmap(
    trials: Sequence[dict[str, object]],
    *,
    bins: int = 7,
    range_deg: float | None = None,
) -> dict[str, object]:
    """Compute a 2D histogram of signed (along_err_deg, cross_err_deg) shot errors."""
    if bins < 3:
        raise ValueError(f"bins must be >= 3, got {bins}")
    alongs = [float(t["along_err_deg"]) for t in trials]
    crosses = [float(t["cross_err_deg"]) for t in trials]
    if not alongs:
        return {"bins": bins, "range_deg": range_deg or 2.0, "edges_deg": [],
                "counts": [[0] * bins for _ in range(bins)], "mean_along_deg": 0.0,
                "std_along_deg": 0.0, "mean_cross_deg": 0.0, "std_cross_deg": 0.0}
    span = float(range_deg) if (range_deg and range_deg > 0.0) else max(
        1.0, math.ceil(max(max(abs(v) for v in alongs), max(abs(v) for v in crosses), 0.5) * 2.0) / 2.0
    )
    step = (2.0 * span) / bins
    counts = [[0] * bins for _ in range(bins)]
    for ax, cy in zip(alongs, crosses):
        counts[min(bins - 1, max(0, int((cy + span) / step)))][min(bins - 1, max(0, int((ax + span) / step)))] += 1
    return {
        "bins": bins, "range_deg": _safe_float(span, 3),
        "edges_deg": [round(-span + i * step, 4) for i in range(bins + 1)], "counts": counts,
        "mean_along_deg": _safe_float(statistics.fmean(alongs), 4),
        "std_along_deg": _safe_float(statistics.pstdev(alongs), 4),
        "mean_cross_deg": _safe_float(statistics.fmean(crosses), 4),
        "std_cross_deg": _safe_float(statistics.pstdev(crosses), 4),
    }


def compute_projected_score(
    phase_tuples: Sequence[tuple[float, float, float, float, float]],
    *,
    duration_s: float = 60.0,
) -> dict[str, object]:
    """Decompose pace ceiling into RT/ballistic/corrective/confirm & estimate gain at p25."""
    _ = duration_s
    if not phase_tuples:
        zeros = {k: 0.0 for k in _PHASE_NAMES}
        return {"trial_count": 0, "phases_mean_ms": dict(zeros), "phases_p25_ms": dict(zeros),
                "dominant_bottleneck": "none", "potential_saving_ms": 0.0, "current_kpm": 0.0,
                "projected_kpm": 0.0, "kpm_gain": 0.0, "estimated_score_gain_pct": 0.0}
    cols = [[p[idx] for p in phase_tuples] for idx in range(4)]
    means = {name: statistics.fmean(col) for name, col in zip(_PHASE_NAMES, cols)}
    p25s = {name: _percentile(col, 0.25) for name, col in zip(_PHASE_NAMES, cols)}
    savings = {name: max(0.0, means[name] - p25s[name]) for name in _PHASE_NAMES}
    dominant = max(_PHASE_NAMES, key=lambda k: savings[k])
    total_mean = sum(means.values())
    cur_kpm = (60_000.0 / total_mean) if total_mean > 0.0 else 0.0
    proj_kpm = 60_000.0 / max(1.0, total_mean - savings[dominant])
    gain_pct = ((proj_kpm - cur_kpm) / cur_kpm * 100.0) if cur_kpm > 0.0 else 0.0
    return {
        "trial_count": len(phase_tuples),
        "phases_mean_ms": {k: _safe_float(v, 2) for k, v in means.items()},
        "phases_p25_ms": {k: _safe_float(v, 2) for k, v in p25s.items()},
        "dominant_bottleneck": dominant, "potential_saving_ms": _safe_float(savings[dominant], 2),
        "current_kpm": _safe_float(cur_kpm, 2), "projected_kpm": _safe_float(proj_kpm, 2),
        "kpm_gain": _safe_float(proj_kpm - cur_kpm, 2), "estimated_score_gain_pct": _safe_float(gain_pct, 2),
    }


def export_trials_csv(trials: Sequence[dict[str, object]], path: str | Path) -> Path:
    """Write trial records to an RFC 4180 CSV file."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=TRIAL_CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(trials)
    return out_path


def analyze_sessions_dir(
    sessions_dir: str | Path,
    *,
    bins: int = 7,
    target_radius_deg: float | None = None,
) -> dict[str, object]:
    """Run full Phase 6 RESULTS+ analysis across a sessions directory."""
    paired = load_sessions_dir(sessions_dir)
    rows = [r for r, _ in paired]
    context_keys = [
        build_context_key(SCENARIO_NAMES.get(r.scenario_idx, f"sc{r.scenario_idx}"), f"game{r.game_idx:04d}", r.cm360, r.dpi, r.vfov)
        for r in rows
    ]
    all_trials: list[dict[str, object]] = []
    all_phases: list[tuple[float, float, float, float, float]] = []
    per_session: list[dict[str, object]] = []
    for row, sess in paired:
        if sess is None:
            continue
        trials, phases = _extract_trials_with_internal(sess, target_radius_deg=target_radius_deg)
        all_trials.extend(trials)
        all_phases.extend(phases)
        per_session.append({
            "file": row.file, "scenario_idx": row.scenario_idx,
            "scenario_name": SCENARIO_NAMES.get(row.scenario_idx, f"sc{row.scenario_idx}"),
            "trial_count": len(trials), "click_while_moving": compute_click_while_moving(sess.samples),
            "edge_tracking_ratio": compute_edge_tracking_ratio(sess.samples, target_radius_deg=target_radius_deg),
            "projected_score": compute_projected_score(phases, duration_s=float(row.duration_s or 60)),
        })
    return {
        "session_count": len(rows), "total_trials": len(all_trials),
        "context_keys": context_keys, "context_break_indices": detect_context_breaks(rows),
        "polar_grid": compute_polar_grid(all_trials, sparcs=[p[4] for p in all_phases]),
        "error_heatmap": compute_error_heatmap(all_trials, bins=bins),
        "projected_score": compute_projected_score(all_phases),
        "sessions": per_session, "trials": all_trials,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="adrenalina Phase 6 RESULTS+ technical analyzer.")
    parser.add_argument("--sessions", default="data/sessions", help="Directory with sessions.csv and .adraw files.")
    parser.add_argument("--export-trials-csv", default="", help="Optional output path for per-trial RFC 4180 CSV.")
    parser.add_argument("--bins", type=int, default=7, help="Heatmap grid bins (default: 7).")
    parser.add_argument("--json", action="store_true", help="Emit full JSON report.")
    args = parser.parse_args(argv)

    report = analyze_sessions_dir(args.sessions, bins=args.bins)
    if args.export_trials_csv:
        export_trials_csv(report["trials"], args.export_trials_csv)
    if args.json:
        out = {k: v for k, v in report.items() if k != "trials"}
        out["exported_trials_csv"] = args.export_trials_csv or None
        print(json.dumps(out, indent=2))
        return 0
    proj, hm = report["projected_score"], report["error_heatmap"]
    print(f"RESULTS+ | sessions={report['session_count']} trials={report['total_trials']} context_breaks={report['context_break_indices']}")
    print(f"  Heatmap({hm['bins']}x{hm['bins']}): mean=({hm['mean_along_deg']:+.3f}, {hm['mean_cross_deg']:+.3f}) deg")
    print(f"  Pace Ceiling: bottleneck={proj['dominant_bottleneck']} kpm={proj['current_kpm']:.1f} -> {proj['projected_kpm']:.1f} (+{proj['kpm_gain']:.1f})")
    if args.export_trials_csv:
        print(f"  Exported trials CSV: {args.export_trials_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
