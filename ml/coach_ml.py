"""Tier 1-2 local adaptive curriculum coach (Glicko-2-lite + UCB1 contextual bandit)."""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Sequence

# Support running directly via `python ml/coach_ml.py` from repo root.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.adraw_reader import (
    SCENARIO_NAMES,
    SCENARIO_PILLARS,
    AdRawSession,
    SessionCsvRow,
    load_sessions_dir,
)
from ml.features import extract_session_features

GLICKO2_SCALE = 173.7178
DEFAULT_RATING = 1500.0
DEFAULT_RD = 350.0
MIN_RD = 45.0
DEFAULT_VOLATILITY = 0.06
TAU = 0.5
UCB_EXPLORATION_WEIGHT = 1.25

PILLAR_TO_SCENARIO: dict[str, int] = {pillar: idx for idx, pillar in SCENARIO_PILLARS.items()}
PILLARS_ORDERED: tuple[str, ...] = ("static", "smooth", "reactive", "switching")

# Adaptive baseline targets: (kpm_target, kpm_scale, acc_or_tot_target, acc_scale, rmse_target, rmse_scale).
PILLAR_BENCHMARKS: dict[str, tuple[float, float, float, float, float, float]] = {
    "static": (75.0, 25.0, 88.0, 10.0, 0.0, 1.0),
    "smooth": (0.0, 1.0, 60.0, 20.0, 3.0, 1.5),
    "reactive": (0.0, 1.0, 45.0, 20.0, 5.0, 2.5),
    "switching": (55.0, 20.0, 75.0, 15.0, 0.0, 1.0),
}


@dataclass
class PillarRating:
    pillar: str
    scenario_idx: int
    rating: float = DEFAULT_RATING
    rd: float = DEFAULT_RD
    volatility: float = DEFAULT_VOLATILITY
    games_played: int = 0
    last_timestamp: str = ""
    recent_scores: list[float] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "scenario_idx": self.scenario_idx,
            "scenario_name": SCENARIO_NAMES.get(self.scenario_idx, self.pillar),
            "rating": round(self.rating, 1),
            "rd": round(self.rd, 1),
            "volatility": round(self.volatility, 4),
            "games_played": self.games_played,
        }


def _sigmoid(x: float) -> float:
    if x >= 0.0:
        z = math.exp(-min(x, 40.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(x, -40.0))
    return z / (1.0 + z)


def _parse_timestamp(ts: str) -> datetime | None:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(ts.strip(), fmt)
        except ValueError:
            continue
    return None


def normalize_session_score(row: SessionCsvRow) -> float:
    """Map a CSV summary row onto [0, 1] relative to its pillar and difficulty benchmark."""
    pillar = SCENARIO_PILLARS.get(row.scenario_idx, "static")
    kpm_t, kpm_s, acc_t, acc_s, rmse_t, rmse_s = PILLAR_BENCHMARKS[pillar]
    diff = getattr(row, "difficulty", 1)
    # Fair difficulty scaling so HARD smaller targets / faster speeds never penalize MED ratings.
    diff_kpm_mult = 1.15 if diff == 0 else (0.82 if diff == 2 else 1.0)
    diff_tot_shift = 8.0 if diff == 0 else (-10.0 if diff == 2 else 0.0)
    kpm_t = kpm_t * diff_kpm_mult
    acc_t = acc_t + diff_tot_shift
    if pillar in ("static", "switching"):
        z_kpm = (row.kpm - kpm_t) / kpm_s
        z_acc = (row.acc_or_tot - acc_t) / acc_s
        z = 0.65 * z_kpm + 0.35 * z_acc
    else:
        z_tot = (row.acc_or_tot - acc_t) / acc_s
        z_rmse = (rmse_t - row.rmse_or_over) / rmse_s if row.rmse_or_over > 0.0 else z_tot
        z = 0.6 * z_tot + 0.4 * z_rmse
    return _sigmoid(z)


def _glicko_g(phi: float) -> float:
    return 1.0 / math.sqrt(1.0 + (3.0 * phi * phi) / (math.pi * math.pi))


def _glicko_e(mu: float, mu_opp: float, phi_opp: float) -> float:
    return _sigmoid(_glicko_g(phi_opp) * (mu - mu_opp))


def update_pillar_glicko2(
    state: PillarRating,
    score: float,
    *,
    timestamp: str = "",
    opponent_rating: float = DEFAULT_RATING,
    opponent_rd: float = 85.0,
) -> PillarRating:
    """Apply a single Glicko-2-lite update against an adaptive benchmark opponent."""
    clamped_score = max(0.0, min(1.0, score))
    mu = (state.rating - DEFAULT_RATING) / GLICKO2_SCALE
    phi = state.rd / GLICKO2_SCALE
    sigma = state.volatility

    # Increase rating deviation gently across idle days.
    if state.last_timestamp and timestamp:
        dt_prev = _parse_timestamp(state.last_timestamp)
        dt_curr = _parse_timestamp(timestamp)
        if dt_prev and dt_curr:
            idle_days = max(0.0, (dt_curr - dt_prev).total_seconds() / 86400.0)
            if idle_days > 0.0:
                phi = min(
                    DEFAULT_RD / GLICKO2_SCALE,
                    math.sqrt(phi * phi + (sigma * sigma) * min(idle_days, 30.0)),
                )

    mu_opp = (opponent_rating - DEFAULT_RATING) / GLICKO2_SCALE
    phi_opp = opponent_rd / GLICKO2_SCALE
    g_val = _glicko_g(phi_opp)
    e_val = _glicko_e(mu, mu_opp, phi_opp)

    denom = g_val * g_val * e_val * (1.0 - e_val)
    v = 1.0 / max(denom, 1e-6)
    delta = v * g_val * (clamped_score - e_val)

    # Damped volatility adjustment (lightweight Glicko-2 step).
    surprise = abs(delta) / math.sqrt(max(phi * phi + v, 1e-6))
    new_sigma = sigma * math.exp(max(-0.25, min(0.25, (surprise - 1.0) * (TAU * 0.25))))
    new_sigma = max(0.03, min(0.15, new_sigma))

    phi_star = math.sqrt(phi * phi + new_sigma * new_sigma)
    new_phi = 1.0 / math.sqrt((1.0 / (phi_star * phi_star)) + (1.0 / v))
    new_mu = mu + (new_phi * new_phi) * g_val * (clamped_score - e_val)

    new_rating = max(800.0, min(2400.0, DEFAULT_RATING + GLICKO2_SCALE * new_mu))
    new_rd = max(MIN_RD, min(DEFAULT_RD, GLICKO2_SCALE * new_phi))
    recent = (state.recent_scores + [clamped_score])[-5:]
    return PillarRating(
        pillar=state.pillar,
        scenario_idx=state.scenario_idx,
        rating=new_rating,
        rd=new_rd,
        volatility=new_sigma,
        games_played=state.games_played + 1,
        last_timestamp=timestamp or state.last_timestamp,
        recent_scores=recent,
    )


def build_pillar_ratings(
    paired: Sequence[tuple[SessionCsvRow, AdRawSession | None]],
) -> dict[str, PillarRating]:
    """Replay session history chronologically to compute per-pillar Glicko-2-lite ratings."""
    ratings = {
        pillar: PillarRating(pillar=pillar, scenario_idx=PILLAR_TO_SCENARIO[pillar])
        for pillar in PILLARS_ORDERED
    }
    ordered = sorted(paired, key=lambda item: item[0].timestamp)
    for row, _ in ordered:
        pillar = SCENARIO_PILLARS.get(row.scenario_idx)
        if pillar is None:
            continue
        score = normalize_session_score(row)
        ratings[pillar] = update_pillar_glicko2(
            ratings[pillar],
            score,
            timestamp=row.timestamp,
        )
    return ratings


def _select_drill_focus(
    pillar: str,
    latest_features: dict[str, object] | None,
    latest_row: SessionCsvRow | None,
) -> tuple[str, str]:
    if latest_features:
        fatigue = latest_features.get("fatigue")
        if isinstance(fatigue, dict) and fatigue.get("fatigue_detected"):
            return (
                "fatigue_recovery",
                "Q4 performance drifted below Q1; take a short break or run low-strain accuracy reps.",
            )
        flick = latest_features.get("flick")
        tracking = latest_features.get("tracking")
        sparc = float(latest_features.get("sparc", 0.0))  # type: ignore[arg-type]

        if pillar == "static" and isinstance(flick, dict):
            over_rate = float(flick.get("overshoot_rate", 0.0))
            if over_rate > 0.45:
                return ("precision", f"High overshoot rate ({over_rate:.0%}); emphasize clean stopping.")
            return ("speed", "Overshoot controlled; push acquisition tempo while keeping accuracy.")

        if pillar == "smooth" and isinstance(tracking, dict):
            lag = float(tracking.get("signed_lag_bias_deg", 0.0))
            if sparc < -2.6:
                return ("smoothness", f"Jitter detected (SPARC={sparc:.2f}); relax grip and match velocity.")
            if lag < -1.0:
                return ("reactivity", f"Trailing target by {abs(lag):.2f} deg; tighten tracking lead.")
            return ("precision", "Smooth tracking profile; focus on center-mass dwell.")

        if pillar == "reactive" and isinstance(tracking, dict):
            latency = tracking.get("reactive_latency_ms")
            lag = float(tracking.get("signed_lag_bias_deg", 0.0))
            if (isinstance(latency, (int, float)) and latency > 230.0) or lag < -1.5:
                return ("reactivity", "Slow direction-change recovery; focus on visual flip reading.")
            return ("smoothness", "Good flip response; reduce micro-correction jitter after switches.")

        if pillar == "switching" and isinstance(flick, dict):
            over_rate = float(flick.get("overshoot_rate", 0.0))
            if over_rate > 0.45:
                return ("precision", f"Switching overshoot ({over_rate:.0%}); decelerate cleanly onto target.")
            return ("switching_speed", "Clean landings; chain transitions faster between targets.")

    if latest_row:
        if pillar == "static":
            return ("precision", "Low accuracy vs target.") if latest_row.acc_or_tot < 82.0 else (
                "speed",
                "Solid accuracy; push KPM higher.",
            )
        if pillar == "smooth":
            return ("smoothness", "Raise time-on-target with steady velocity matching.")
        if pillar == "reactive":
            return ("reactivity", "Prioritize immediate direction reversal without panic flicks.")
        if pillar == "switching":
            return ("precision", "Stabilize landing accuracy before accelerating.") if latest_row.acc_or_tot < 70.0 else (
                "switching_speed",
                "Push target-to-target transition pace.",
            )

    return ("calibration", "Establish baseline metrics across all 4 pillars.")


def _sensitivity_fov_notes(
    latest_row: SessionCsvRow | None,
    latest_features: dict[str, object] | None,
) -> list[str]:
    notes: list[str] = []
    if latest_row is None:
        notes.append("Keep current cm/360 and FOV locked during baseline calibration.")
        return notes

    cm360 = latest_row.cm360
    vfov = latest_row.vfov
    over_rate = 0.0
    if latest_features and isinstance(latest_features.get("flick"), dict):
        over_rate = float(latest_features["flick"].get("overshoot_rate", 0.0))  # type: ignore[union-attr]

    if 0.0 < cm360 < 20.0 and over_rate > 0.4:
        notes.append(
            f"Fast sens ({cm360:.1f} cm/360) paired with elevated overshoot; consider testing 10-15% slower after baseline stabilizes (read-only advice)."
        )
    elif cm360 > 65.0 and latest_row.scenario_idx in (1, 2):
        notes.append(
            f"Slow sens ({cm360:.1f} cm/360) on tracking; confirm full-arm desk clearance for wide sweeps."
        )
    else:
        notes.append(
            f"Current config ({cm360:.1f} cm/360, vFOV {vfov:.1f} deg) sits in a normal training band; avoid changing mid-block."
        )
    return notes


def recommend_next_drill(sessions_dir: str | Path) -> dict[str, object]:
    """Generate a Tier 1-2 adaptive drill recommendation from local session history."""
    paired = load_sessions_dir(sessions_dir, require_adraw=False)
    ratings = build_pillar_ratings(paired)
    total_sessions = len(paired)

    if total_sessions == 0:
        return {
            "scenario_idx": 0,
            "scenario_name": SCENARIO_NAMES[0],
            "pillar": "static",
            "drill_focus": "calibration",
            "confidence": 0.1,
            "pillar_ratings": {k: v.to_dict() for k, v in ratings.items()},
            "rationale": (
                "No session history found. Start baseline calibration with 1w6ts (static), "
                "followed by Smoothbot, Reactive, and PatTS."
            ),
            "sensitivity_fov_notes": _sensitivity_fov_notes(None, None),
            "total_sessions": 0,
            "features_used": 0,
        }

    ordered = sorted(paired, key=lambda item: item[0].timestamp)
    features_by_pillar: dict[str, dict[str, object]] = {}
    row_by_pillar: dict[str, SessionCsvRow] = {}
    features_used = 0
    for row, raw_session in ordered:
        pillar = SCENARIO_PILLARS.get(row.scenario_idx)
        if pillar is None:
            continue
        row_by_pillar[pillar] = row
        if raw_session is not None and len(raw_session.samples) >= 2:
            features_by_pillar[pillar] = extract_session_features(raw_session)
            features_used += 1

    # Detect recent repetition streak for contextual-interference penalty.
    last_pillar = SCENARIO_PILLARS.get(ordered[-1][0].scenario_idx)
    streak = 0
    for row, _ in reversed(ordered):
        if SCENARIO_PILLARS.get(row.scenario_idx) == last_pillar:
            streak += 1
        else:
            break

    max_rating = max(p.rating for p in ratings.values())
    best_pillar = PILLARS_ORDERED[0]
    best_score = -1e9
    ucb_scores: dict[str, float] = {}

    for pillar in PILLARS_ORDERED:
        state = ratings[pillar]
        weakness = (max_rating - state.rating) / 200.0
        uncertainty = (state.rd / DEFAULT_RD) * math.sqrt(
            math.log(total_sessions + 2.0) / (state.games_played + 1.0)
        )
        repeat_penalty = 0.35 if (pillar == last_pillar and streak >= 3) else 0.0
        priority = weakness + UCB_EXPLORATION_WEIGHT * uncertainty - repeat_penalty
        ucb_scores[pillar] = round(priority, 3)
        if priority > best_score:
            best_score = priority
            best_pillar = pillar

    chosen = ratings[best_pillar]
    latest_row = row_by_pillar.get(best_pillar) or ordered[-1][0]
    latest_feats = features_by_pillar.get(best_pillar)
    focus, focus_note = _select_drill_focus(best_pillar, latest_feats, row_by_pillar.get(best_pillar))

    confidence = round(max(0.15, min(0.95, 1.0 - (chosen.rd - MIN_RD) / DEFAULT_RD)), 3)
    rationale = (
        f"Selected {SCENARIO_NAMES[chosen.scenario_idx]} ({best_pillar}): "
        f"rating={chosen.rating:.0f} (RD={chosen.rd:.0f}, played={chosen.games_played}), "
        f"UCB priority={ucb_scores[best_pillar]:.2f}. {focus_note}"
    )

    return {
        "scenario_idx": chosen.scenario_idx,
        "scenario_name": SCENARIO_NAMES[chosen.scenario_idx],
        "pillar": best_pillar,
        "drill_focus": focus,
        "confidence": confidence,
        "pillar_ratings": {k: v.to_dict() for k, v in ratings.items()},
        "ucb_priorities": ucb_scores,
        "rationale": rationale,
        "sensitivity_fov_notes": _sensitivity_fov_notes(latest_row, latest_feats),
        "total_sessions": total_sessions,
        "features_used": features_used,
    }


def _format_human(rec: dict[str, object]) -> str:
    lines = [
        f"Next Drill : {rec['scenario_name']} (idx={rec['scenario_idx']}, pillar={rec['pillar']})",
        f"Focus      : {rec['drill_focus']} (confidence={rec['confidence']})",
        f"Sessions   : {rec['total_sessions']} (raw .adraw analyzed={rec['features_used']})",
        f"Rationale  : {rec['rationale']}",
        "Ratings    :",
    ]
    ratings = rec["pillar_ratings"]
    if isinstance(ratings, dict):
        for pillar, info in ratings.items():
            if isinstance(info, dict):
                lines.append(
                    f"  - {pillar:<10} {info['rating']:6.1f}  RD={info['rd']:5.1f}  n={info['games_played']}"
                )
    notes = rec.get("sensitivity_fov_notes")
    if isinstance(notes, list) and notes:
        lines.append("Notes      :")
        for note in notes:
            lines.append(f"  - {note}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="adrenalina offline ML curriculum coach (Tier 1-2 Glicko-2-lite + UCB1)."
    )
    parser.add_argument(
        "--sessions",
        default="data/sessions",
        help="Path to directory containing sessions.csv and .adraw files.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON instead of human-readable text.",
    )
    args = parser.parse_args(argv)
    rec = recommend_next_drill(args.sessions)
    if args.json:
        print(json.dumps(rec, indent=2))
    else:
        print(_format_human(rec))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
