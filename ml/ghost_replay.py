"""Phase 9: PB Ghost Replay trajectory exporter & trajectory comparison stats."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any, Sequence

# Support running directly via `python ml/ghost_replay.py` from repo root.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.adraw_reader import (
    FLAG_SHOT_EVENT,
    SCENARIO_NAMES,
    AdRawSession,
    SessionCsvRow,
    load_sessions_dir,
)
from ml.features import _wrap_delta_deg

GHOST_COLUMNS: tuple[str, ...] = (
    "t_ms",
    "cam_yaw",
    "cam_pitch",
    "tgt_yaw",
    "tgt_pitch",
    "flags",
)
DEFAULT_MAX_ROWS = 1024


def downsample_session_rows(
    session: AdRawSession,
    max_rows: int = DEFAULT_MAX_ROWS,
) -> list[dict[str, float | int]]:
    """Uniformly downsample `.adraw` samples to `<= max_rows` ghost CSV rows."""
    samples = session.samples
    if not samples or max_rows <= 0:
        return []

    n = len(samples)
    if n <= max_rows:
        indices = list(range(n))
    elif max_rows == 1:
        indices = [0]
    else:
        indices = [round(i * (n - 1) / float(max_rows - 1)) for i in range(max_rows)]

    t0_ns = samples[0].t_ns
    rows: list[dict[str, float | int]] = []
    for idx in indices:
        s = samples[idx]
        t_ms = max(0.0, (s.t_ns - t0_ns) * 1e-6)
        rows.append(
            {
                "t_ms": round(t_ms, 2),
                "cam_yaw": round(s.cam_yaw, 4),
                "cam_pitch": round(s.cam_pitch, 4),
                "tgt_yaw": round(s.tgt_yaw, 4),
                "tgt_pitch": round(s.tgt_pitch, 4),
                "flags": int(s.flags),
            }
        )
    return rows


def _write_ghost_csv(path: Path, rows: Sequence[dict[str, float | int]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=GHOST_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return path


def load_ghost_csv(path: str | Path) -> list[dict[str, float | int]]:
    """Load a previously exported `ghost_pb_*.csv` file."""
    csv_path = Path(path)
    if not csv_path.exists():
        return []
    out: list[dict[str, float | int]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            if not raw:
                continue
            out.append(
                {
                    "t_ms": float(raw["t_ms"]),
                    "cam_yaw": float(raw["cam_yaw"]),
                    "cam_pitch": float(raw["cam_pitch"]),
                    "tgt_yaw": float(raw["tgt_yaw"]),
                    "tgt_pitch": float(raw["tgt_pitch"]),
                    "flags": int(raw["flags"]),
                }
            )
    return out


def _pb_sort_key(item: tuple[SessionCsvRow, AdRawSession]) -> tuple[int, float, int]:
    row, sess = item
    return (int(row.score), float(row.acc_or_tot), len(sess.samples))


def export_pb_ghosts(
    sessions_dir: str | Path,
    out_dir: str | Path = "data/sessions",
    *,
    max_rows: int = DEFAULT_MAX_ROWS,
) -> dict[str, Any]:
    """Export best PB trajectory CSV per scenario (`ghost_pb_0..3.csv` + `ghost_pb.csv`)."""
    paired = load_sessions_dir(sessions_dir, require_adraw=False)
    by_scenario: dict[int, list[tuple[SessionCsvRow, AdRawSession]]] = {}
    for row, sess in paired:
        if sess is None or not sess.samples:
            continue
        by_scenario.setdefault(row.scenario_idx, []).append((row, sess))

    target_dir = Path(out_dir)
    exported: dict[str, Any] = {}
    best_overall: tuple[int, SessionCsvRow, list[dict[str, float | int]]] | None = None

    for idx in sorted(by_scenario):
        row, sess = max(by_scenario[idx], key=_pb_sort_key)
        ghost_rows = downsample_session_rows(sess, max_rows=max_rows)
        out_path = target_dir / f"ghost_pb_{idx}.csv"
        _write_ghost_csv(out_path, ghost_rows)
        exported[str(idx)] = {
            "scenario_idx": idx,
            "scenario_name": SCENARIO_NAMES.get(idx, f"unknown_{idx}"),
            "source_file": sess.path.name,
            "score": int(row.score),
            "rows": len(ghost_rows),
            "path": out_path.as_posix(),
        }
        if idx == 0 or (best_overall is None and idx != 0):
            best_overall = (idx, row, ghost_rows)
        elif best_overall is not None and best_overall[0] != 0 and row.score > best_overall[1].score:
            best_overall = (idx, row, ghost_rows)

    default_path = ""
    if best_overall is not None:
        g_path = target_dir / "ghost_pb.csv"
        _write_ghost_csv(g_path, best_overall[2])
        default_path = g_path.as_posix()

    return {
        "count": len(exported),
        "default_ghost": default_path,
        "ghosts": exported,
    }


def _interp_ghost_pose(
    ghost_rows: Sequence[dict[str, float | int]],
    t_ms: float,
    idx_hint: int,
) -> tuple[float, float, float, float, int]:
    last = len(ghost_rows) - 1
    idx = idx_hint
    while idx < last - 1 and float(ghost_rows[idx + 1]["t_ms"]) < t_ms:
        idx += 1
    r0 = ghost_rows[idx]
    r1 = ghost_rows[min(idx + 1, last)]
    t0 = float(r0["t_ms"])
    t1 = float(r1["t_ms"])
    if t1 <= t0:
        return (
            float(r0["cam_yaw"]),
            float(r0["cam_pitch"]),
            float(r0["tgt_yaw"]),
            float(r0["tgt_pitch"]),
            idx,
        )
    alpha = max(0.0, min(1.0, (t_ms - t0) / (t1 - t0)))
    cam_y = float(r0["cam_yaw"]) + alpha * _wrap_delta_deg(float(r1["cam_yaw"]) - float(r0["cam_yaw"]))
    cam_p = float(r0["cam_pitch"]) + alpha * (float(r1["cam_pitch"]) - float(r0["cam_pitch"]))
    tgt_y = float(r0["tgt_yaw"]) + alpha * _wrap_delta_deg(float(r1["tgt_yaw"]) - float(r0["tgt_yaw"]))
    tgt_p = float(r0["tgt_pitch"]) + alpha * (float(r1["tgt_pitch"]) - float(r0["tgt_pitch"]))
    return cam_y, cam_p, tgt_y, tgt_p, idx


def _estimate_overshoot_rate_from_rows(rows: Sequence[dict[str, float | int]]) -> float:
    if len(rows) < 3:
        return 0.0
    events = 0
    overshoots = 0
    prev_err = _wrap_delta_deg(float(rows[0]["cam_yaw"]) - float(rows[0]["tgt_yaw"]))
    for r in rows[1:]:
        err = _wrap_delta_deg(float(r["cam_yaw"]) - float(r["tgt_yaw"]))
        if int(r["flags"]) & FLAG_SHOT_EVENT:
            events += 1
            if abs(prev_err) > 0.4 and err * prev_err < 0.0:
                overshoots += 1
        elif abs(prev_err) > 0.8 and err * prev_err < 0.0:
            events += 1
            overshoots += 1
        prev_err = err
    return (overshoots / float(events)) if events > 0 else 0.0


def compare_against_ghost(
    run_session: AdRawSession,
    ghost_rows: Sequence[dict[str, float | int]],
) -> dict[str, float | int]:
    """Compare a run's angular trajectory & lag/lead timing against a PB ghost."""
    if not run_session.samples or not ghost_rows:
        return {
            "rows_compared": 0,
            "mean_angular_dev_deg": 0.0,
            "max_angular_dev_deg": 0.0,
            "max_lag_ms": 0.0,
            "max_lead_ms": 0.0,
            "overshoot_delta": 0.0,
        }

    run_rows = downsample_session_rows(run_session, max_rows=max(len(ghost_rows), 256))
    devs: list[float] = []
    max_lag_ms = 0.0
    max_lead_ms = 0.0
    idx_hint = 0

    for i, r in enumerate(run_rows):
        t_ms = float(r["t_ms"])
        g_cy, g_cp, g_ty, g_tp, idx_hint = _interp_ghost_pose(ghost_rows, t_ms, idx_hint)
        dy = _wrap_delta_deg(float(r["cam_yaw"]) - g_cy)
        dp = float(r["cam_pitch"]) - g_cp
        devs.append(math.hypot(dy, dp))

        if i > 0:
            dt_ms = t_ms - float(run_rows[i - 1]["t_ms"])
            if dt_ms > 0.0:
                vy = _wrap_delta_deg(float(r["tgt_yaw"]) - float(run_rows[i - 1]["tgt_yaw"])) / dt_ms
                vp = (float(r["tgt_pitch"]) - float(run_rows[i - 1]["tgt_pitch"])) / dt_ms
                vnorm = math.hypot(vy, vp)
                if vnorm >= 0.002:  # >= 2 deg/s
                    proj_err = dy * (vy / vnorm) + dp * (vp / vnorm)
                    est_ms = max(-600.0, min(600.0, proj_err / vnorm))
                    if est_ms < 0.0:
                        max_lag_ms = max(max_lag_ms, abs(est_ms))
                    else:
                        max_lead_ms = max(max_lead_ms, est_ms)

    run_over = _estimate_overshoot_rate_from_rows(run_rows)
    ghost_over = _estimate_overshoot_rate_from_rows(ghost_rows)
    mean_dev = sum(devs) / len(devs) if devs else 0.0
    max_dev = max(devs) if devs else 0.0
    return {
        "rows_compared": len(devs),
        "mean_angular_dev_deg": round(mean_dev, 4),
        "max_angular_dev_deg": round(max_dev, 4),
        "max_lag_ms": round(max_lag_ms, 2),
        "max_lead_ms": round(max_lead_ms, 2),
        "overshoot_delta": round(run_over - ghost_over, 4),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export PB ghost replay CSVs from .adraw history.")
    parser.add_argument("--sessions", default="data/sessions")
    parser.add_argument("--out", default="data/sessions")
    parser.add_argument("--max-rows", type=int, default=DEFAULT_MAX_ROWS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    res = export_pb_ghosts(args.sessions, out_dir=args.out, max_rows=args.max_rows)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"GHOSTS EXPORTED: {res['count']} scenario(s), default={res['default_ghost']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
