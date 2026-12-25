"""Phase 7: Deterministic `.admap` micro-drill generator & pure-Blood `coach_state.txt` export."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

# Support running directly via `python ml/map_generator.py` from repo root.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.adraw_reader import SCENARIO_NAMES, SCENARIO_PILLARS, AdRawSession, SessionCsvRow
from ml.coach_ml import PILLARS_ORDERED, PillarRating, normalize_session_score
from scripts import validate_maps

MAP_HEADER = "# adrenalina map v1"

DEFECT_TEMPLATES: dict[str, dict[str, Any]] = {
    "overshoot_long": {
        "id": "drill_overshoot_long",
        "name": "Overshoot Stop Drill",
        "pillar": "CLICKING",
        "kind": "static",
        "description": "Wide wall crisp stop flicks.",
        "duration_s": 60,
        "target_count": 5,
        "target_radius": 0.42,
        "target_collision": 1,
        "wall_w": 24.0,
        "wall_h": 10.0,
        "speed_min": 0.0,
        "speed_max": 0.0,
        "switch_min_s": 0.0,
        "switch_max_s": 0.0,
        "dps": 0.0,
        "biomech_why": (
            "Large-amplitude flicks overload wrist deceleration timing. "
            "Pause cleanly on target before firing to rebuild stopping force."
        ),
        "remeasure_metric": "overshoot_rate",
    },
    "micro_precision": {
        "id": "drill_micro_precision",
        "name": "Micro Precision Cluster",
        "pillar": "CLICKING",
        "kind": "static",
        "description": "Tight cluster micro-corrections.",
        "duration_s": 60,
        "target_count": 6,
        "target_radius": 0.28,
        "target_collision": 1,
        "wall_w": 12.5,
        "wall_h": 6.5,
        "speed_min": 0.0,
        "speed_max": 0.0,
        "switch_min_s": 0.0,
        "switch_max_s": 0.0,
        "dps": 0.0,
        "biomech_why": (
            "Small targets isolate fingertip fine-motor adjustments from arm travel. "
            "Relax grip tension so tiny corrections stop without double-bouncing."
        ),
        "remeasure_metric": "mean_shot_error_deg",
    },
    "smooth_jitter": {
        "id": "drill_smooth_jitter",
        "name": "Smooth Arc Glide",
        "pillar": "TRACKING",
        "kind": "tracking",
        "description": "Long arcs low-reversal glide.",
        "duration_s": 75,
        "target_count": 1,
        "target_radius": 0.56,
        "target_collision": 1,
        "wall_w": 26.0,
        "wall_h": 10.0,
        "speed_min": 2.8,
        "speed_max": 4.8,
        "switch_min_s": 2.0,
        "switch_max_s": 3.8,
        "dps": 0.0,
        "biomech_why": (
            "High-frequency tremor stems from excessive wrist co-contraction. "
            "Use continuous forearm glide to raise SPARC closer to zero."
        ),
        "remeasure_metric": "sparc",
    },
    "reactive_latency": {
        "id": "drill_reactive_latency",
        "name": "Reactive Flip Read",
        "pillar": "REACTIVITY",
        "kind": "tracking",
        "description": "Big target fast flip response.",
        "duration_s": 60,
        "target_count": 1,
        "target_radius": 0.60,
        "target_collision": 1,
        "wall_w": 20.0,
        "wall_h": 9.5,
        "speed_min": 5.8,
        "speed_max": 8.4,
        "switch_min_s": 0.22,
        "switch_max_s": 0.48,
        "dps": 0.0,
        "biomech_why": (
            "Generous radius separates visual flip reaction from pixel hunting. "
            "Wait for confirmed reversal before committing to avoid panic flicks."
        ),
        "remeasure_metric": "reactive_latency_ms",
    },
    "switch_speed": {
        "id": "drill_switch_speed",
        "name": "Switch Cluster Tempo",
        "pillar": "SWITCHING",
        "kind": "switch",
        "description": "Fast cluster target transitions.",
        "duration_s": 60,
        "target_count": 5,
        "target_radius": 0.62,
        "target_collision": 0,
        "wall_w": 18.0,
        "wall_h": 9.0,
        "speed_min": 2.2,
        "speed_max": 4.0,
        "switch_min_s": 0.9,
        "switch_max_s": 2.0,
        "dps": 135.0,
        "biomech_why": (
            "Tight overlapping clusters demand rapid flick-to-track handoffs. "
            "Snap cleanly to target center so full DPS applies immediately."
        ),
        "remeasure_metric": "kpm",
    },
    "weak_octant": {
        "id": "drill_weak_octant",
        "name": "Weak Octant Cleanup",
        "pillar": "CLICKING",
        "kind": "static",
        "description": "Balanced arcs for weak angles.",
        "duration_s": 60,
        "target_count": 8,
        "target_radius": 0.38,
        "target_collision": 1,
        "wall_w": 20.0,
        "wall_h": 11.0,
        "speed_min": 0.0,
        "speed_max": 0.0,
        "switch_min_s": 0.0,
        "switch_max_s": 0.0,
        "dps": 0.0,
        "biomech_why": (
            "Asymmetric wrist flexion/extension creates weak diagonal octants. "
            "High target density forces balanced directional flicks across the plane."
        ),
        "remeasure_metric": "mean_shot_error_deg",
    },
}

MAP_KEYS_ORDERED: tuple[str, ...] = validate_maps.REQUIRED_KEYS

COACH_STATE_KEYS: tuple[str, ...] = (
    "version",
    "next_scenario_idx",
    "next_scenario_name",
    "pillar",
    "focus",
    "confidence",
    "rating_static",
    "rd_static",
    "rating_smooth",
    "rd_smooth",
    "rating_reactive",
    "rd_reactive",
    "rating_switching",
    "rd_switching",
    "peak",
    "avg",
    "versatility",
    "cold_start_done",
    "cold_start_total",
    "defect",
    "drill_file",
    "rationale",
    "biomech_why",
    "remeasure",
    "sens_status",
    "train_sens_cm",
    "train_sens_note",
)


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _sanitize_kv_value(val: object, max_len: int = 180) -> str:
    text = str(val if val is not None else "").replace("\r", " ").replace("\n", " ")
    text = " ".join(text.split())
    text = text.replace("=", ":")
    if len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return text


def _build_spec_for_variant(defect: str, variant: int) -> dict[str, Any]:
    if defect not in DEFECT_TEMPLATES:
        valid = ", ".join(sorted(DEFECT_TEMPLATES))
        raise ValueError(f"Unknown defect {defect!r}; expected one of: {valid}")
    base = DEFECT_TEMPLATES[defect]
    v = max(0, int(variant))

    spec: dict[str, Any] = {k: base[k] for k in MAP_KEYS_ORDERED}
    if v > 0:
        suffix = f"_v{v}"
        base_id = str(base["id"])[: 40 - len(suffix)]
        spec["id"] = f"{base_id}{suffix}"
        base_name = str(base["name"])
        tag = f" v{v}"
        spec["name"] = f"{base_name[: 32 - len(tag)]}{tag}"

        # Mild deterministic difficulty scaling across variants, always inside spec bounds.
        step = min(v, 5)
        if spec["kind"] == "static":
            spec["target_radius"] = round(_clamp(spec["target_radius"] - 0.02 * step, 0.18, 1.40), 2)
            spec["wall_w"] = round(_clamp(spec["wall_w"] + 0.8 * step, 8.0, 40.0), 1)
        elif spec["kind"] == "tracking":
            if defect == "reactive_latency":
                spec["target_radius"] = round(_clamp(spec["target_radius"] - 0.015 * step, 0.52, 1.40), 2)
                spec["switch_min_s"] = round(_clamp(spec["switch_min_s"] + 0.0, 0.22, 0.45), 2)
                spec["switch_max_s"] = round(_clamp(spec["switch_max_s"] - 0.02 * step, 0.30, 0.48), 2)
                if spec["switch_max_s"] < spec["switch_min_s"]:
                    spec["switch_max_s"] = spec["switch_min_s"]
            else:
                spec["speed_min"] = round(_clamp(spec["speed_min"] + 0.2 * step, 0.5, 12.0), 2)
                spec["speed_max"] = round(_clamp(spec["speed_max"] + 0.3 * step, spec["speed_min"], 14.0), 2)
        elif spec["kind"] == "switch":
            spec["dps"] = round(_clamp(spec["dps"] + 8.0 * step, 60.0, 220.0), 1)
            spec["target_radius"] = round(_clamp(spec["target_radius"] - 0.02 * step, 0.30, 1.40), 2)

    # Guarantee description <= 34 chars and numeric formatting stability.
    desc = str(spec["description"]).strip()
    if len(desc) > 34:
        desc = desc[:34].rstrip()
    spec["description"] = desc
    return spec


def format_admap(spec: Mapping[str, Any]) -> str:
    """Serialize a MapSpec dict into canonical `# adrenalina map v1` UTF-8 text."""
    lines = [MAP_HEADER]
    for key in MAP_KEYS_ORDERED:
        val = spec[key]
        if isinstance(val, float):
            text = f"{val:.2f}".rstrip("0").rstrip(".")
            if "." not in text:
                text += ".0"
        else:
            text = str(val)
        lines.append(f"{key}={text}")
    return "\n".join(lines) + "\n"


def generate_micro_drill(
    defect: str,
    out_dir: str | Path = "maps/generated",
    variant: int = 0,
) -> dict[str, Any]:
    """Generate and validate a deterministic `.admap` micro-drill for `defect`."""
    spec = _build_spec_for_variant(defect, variant)
    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{spec['id']}.admap"
    out_path.write_text(format_admap(spec), encoding="utf-8")

    _kv, errors = validate_maps.validate_file(out_path)
    if errors:
        raise ValueError(f"Generated invalid .admap {out_path}: {'; '.join(errors)}")

    return {
        "defect": defect,
        "variant": int(variant),
        "id": spec["id"],
        "name": spec["name"],
        "pillar": spec["pillar"],
        "kind": spec["kind"],
        "path": out_path.as_posix(),
        "duration_s": int(spec["duration_s"]),
        "validated": True,
        "spec": spec,
    }


def build_micro_cycle(
    rec: Mapping[str, Any],
    defect: str | None,
    drill_info: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a pedagogical micro-cycle plan (diagnosis, why, duration, drill, remeasure)."""
    pillar = str(rec.get("pillar", "static"))
    focus = str(rec.get("drill_focus", "calibration"))
    scenario = str(rec.get("scenario_name", SCENARIO_NAMES.get(0, "1w6ts")))

    if defect and defect in DEFECT_TEMPLATES:
        tpl = DEFECT_TEMPLATES[defect]
        dur = int(_clamp(int(tpl["duration_s"]), 60, 90))
        return {
            "diagnosis": f"{defect} on {scenario} ({pillar}, focus={focus})",
            "biomech_why": str(tpl["biomech_why"]),
            "drill_duration_s": dur,
            "drill_path": str(drill_info["path"]) if drill_info else "",
            "remeasure_metric": str(tpl["remeasure_metric"]),
        }

    return {
        "diagnosis": f"No acute defect flagged on {scenario} ({pillar}, focus={focus})",
        "biomech_why": (
            "Continue balanced benchmark reps across all four pillars while "
            "keeping sensitivity and vFOV locked."
        ),
        "drill_duration_s": 60,
        "drill_path": "",
        "remeasure_metric": "score" if pillar in ("static", "switching") else "time_on_target_pct",
    }


def cold_start_status(ratings: Mapping[str, Any]) -> dict[str, Any]:
    """Track 4-pillar cold-start calibration completion (approx. 4-5 minutes total)."""
    completed: list[str] = []
    remaining: list[str] = []
    for pillar in PILLARS_ORDERED:
        entry = ratings.get(pillar)
        played = 0
        if isinstance(entry, PillarRating):
            played = entry.games_played
        elif isinstance(entry, Mapping):
            played = int(entry.get("games_played", 0) or 0)
        if played > 0:
            completed.append(pillar)
        else:
            remaining.append(pillar)

    done = len(completed)
    total = len(PILLARS_ORDERED)
    return {
        "done": done,
        "total": total,
        "completed_pillars": completed,
        "remaining_pillars": remaining,
        "estimated_minutes_left": max(0, len(remaining)),
        "ready": done >= total,
    }


def _is_generated_row(row: SessionCsvRow) -> bool:
    name = row.file.lower()
    return "drill_" in name or "generated" in name


def compute_progression_axes(
    paired: Sequence[tuple[SessionCsvRow, AdRawSession | None]],
) -> dict[str, Any]:
    """Compute agnostic `evxl`-style axes separating benchmark runs from generated drills."""
    benchmark_scores: dict[str, list[float]] = {p: [] for p in PILLARS_ORDERED}
    benchmark_count = 0
    generated_count = 0

    for row, _session in paired:
        if _is_generated_row(row) or row.scenario_idx not in SCENARIO_PILLARS:
            generated_count += 1
            continue
        pillar = SCENARIO_PILLARS[row.scenario_idx]
        score_100 = 100.0 * normalize_session_score(row)
        benchmark_scores[pillar].append(score_100)
        benchmark_count += 1

    per_pillar_peak: dict[str, float] = {}
    per_pillar_avg: dict[str, float] = {}
    peaks: list[float] = []
    avgs: list[float] = []
    covered = 0

    for pillar in PILLARS_ORDERED:
        vals = benchmark_scores[pillar]
        if vals:
            p_peak = max(vals)
            p_avg = sum(vals) / len(vals)
            per_pillar_peak[pillar] = round(p_peak, 2)
            per_pillar_avg[pillar] = round(p_avg, 2)
            peaks.append(p_peak)
            avgs.append(p_avg)
            covered += 1
        else:
            per_pillar_peak[pillar] = 0.0
            per_pillar_avg[pillar] = 0.0

    peak = round(sum(peaks) / len(peaks), 2) if peaks else 0.0
    avg = round(sum(avgs) / len(avgs), 2) if avgs else 0.0

    if covered == 0:
        versatility = 0.0
    else:
        coverage_factor = covered / float(len(PILLARS_ORDERED))
        mean_p = sum(peaks) / len(peaks)
        if mean_p > 1e-6:
            spread = max(peaks) - min(peaks)
            balance = _clamp(1.0 - spread / 100.0, 0.0, 1.0)
        else:
            balance = 0.0
        versatility = round(100.0 * coverage_factor * (0.5 + 0.5 * balance), 2)

    holdout_ready = bool(covered == len(PILLARS_ORDERED) or benchmark_count >= 8)
    return {
        "peak": peak,
        "avg": avg,
        "versatility": versatility,
        "holdout_ready": holdout_ready,
        "pillars_covered": covered,
        "benchmark_count": benchmark_count,
        "generated_count": generated_count,
        "per_pillar_peak": per_pillar_peak,
        "per_pillar_avg": per_pillar_avg,
    }


def _extract_rating_pair(ratings: Mapping[str, Any], pillar: str) -> tuple[float, float]:
    entry = ratings.get(pillar)
    if isinstance(entry, PillarRating):
        return (entry.rating, entry.rd)
    if isinstance(entry, Mapping):
        return (float(entry.get("rating", 1500.0)), float(entry.get("rd", 350.0)))
    return (1500.0, 350.0)


def write_coach_state(report: Mapping[str, Any], path: str | Path) -> Path:
    """Export compact UTF-8 `key=value` file parsed directly by pure Blood (`src/coach_ui.blood`)."""
    rec = report.get("recommendation") if isinstance(report.get("recommendation"), Mapping) else report
    ratings = rec.get("pillar_ratings", {}) if isinstance(rec, Mapping) else {}
    prog = report.get("progression", {}) if isinstance(report.get("progression"), Mapping) else {}
    cold = report.get("cold_start", {}) if isinstance(report.get("cold_start"), Mapping) else {}
    cycle = report.get("micro_cycle", {}) if isinstance(report.get("micro_cycle"), Mapping) else {}
    sens = report.get("sens_finder", {}) if isinstance(report.get("sens_finder"), Mapping) else {}

    r_static, rd_static = _extract_rating_pair(ratings, "static")
    r_smooth, rd_smooth = _extract_rating_pair(ratings, "smooth")
    r_reactive, rd_reactive = _extract_rating_pair(ratings, "reactive")
    r_switching, rd_switching = _extract_rating_pair(ratings, "switching")

    drill_file = str(cycle.get("drill_path", "") or report.get("drill_file", ""))
    defect = str(report.get("defect", "") or "none")
    sens_status = str(sens.get("status", "hold") or "hold")
    train_sens_cm = sens.get("train_sens_cm", sens.get("recommended_cm360", ""))
    train_sens_note = str(sens.get("note", sens.get("rationale", "Keep current cm/360 locked.")))

    values: dict[str, str] = {
        "version": "1",
        "next_scenario_idx": str(rec.get("scenario_idx", 0)),
        "next_scenario_name": _sanitize_kv_value(rec.get("scenario_name", "1w6ts"), 32),
        "pillar": _sanitize_kv_value(rec.get("pillar", "static"), 24),
        "focus": _sanitize_kv_value(rec.get("drill_focus", "calibration"), 32),
        "confidence": f"{float(rec.get('confidence', 0.1)):.3f}",
        "rating_static": f"{r_static:.1f}",
        "rd_static": f"{rd_static:.1f}",
        "rating_smooth": f"{r_smooth:.1f}",
        "rd_smooth": f"{rd_smooth:.1f}",
        "rating_reactive": f"{r_reactive:.1f}",
        "rd_reactive": f"{rd_reactive:.1f}",
        "rating_switching": f"{r_switching:.1f}",
        "rd_switching": f"{rd_switching:.1f}",
        "peak": f"{float(prog.get('peak', 0.0)):.2f}",
        "avg": f"{float(prog.get('avg', 0.0)):.2f}",
        "versatility": f"{float(prog.get('versatility', 0.0)):.2f}",
        "cold_start_done": str(int(cold.get("done", 0))),
        "cold_start_total": str(int(cold.get("total", 4))),
        "defect": _sanitize_kv_value(defect, 40),
        "drill_file": _sanitize_kv_value(drill_file, 160),
        "rationale": _sanitize_kv_value(rec.get("rationale", ""), 200),
        "biomech_why": _sanitize_kv_value(cycle.get("biomech_why", ""), 200),
        "remeasure": _sanitize_kv_value(cycle.get("remeasure_metric", "score"), 40),
        "sens_status": _sanitize_kv_value(sens_status, 32),
        "train_sens_cm": _sanitize_kv_value(train_sens_cm if train_sens_cm != "" else "0.0", 24),
        "train_sens_note": _sanitize_kv_value(train_sens_note, 180),
    }

    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{key}={values[key]}" for key in COACH_STATE_KEYS]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a validated .admap micro-drill.")
    parser.add_argument("--defect", required=True, choices=sorted(DEFECT_TEMPLATES))
    parser.add_argument("--out-dir", default="maps/generated")
    parser.add_argument("--variant", type=int, default=0)
    args = parser.parse_args(argv)
    info = generate_micro_drill(args.defect, out_dir=args.out_dir, variant=args.variant)
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
