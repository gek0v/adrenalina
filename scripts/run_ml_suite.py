"""End-to-end offline ML suite runner for adrenalina Phases 7 & 9."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.adraw_reader import load_sessions_dir
from ml.coach_ml import recommend_next_drill
from ml.ghost_replay import export_pb_ghosts
from ml.map_generator import (
    DEFECT_TEMPLATES,
    build_micro_cycle,
    cold_start_status,
    compute_progression_axes,
    generate_micro_drill,
    write_coach_state,
)
from ml.sequence_model import train_sequence_pipeline


def _try_optional_results_plus(sessions_dir: Path) -> dict[str, Any] | None:
    try:
        from ml import results_plus  # type: ignore[import-not-found]
    except ImportError:
        return None
    fn = getattr(results_plus, "analyze_sessions_dir", None) or getattr(results_plus, "analyze_sessions", None) or getattr(results_plus, "summarize_sessions", None)
    if callable(fn):
        try:
            res = fn(sessions_dir)
            return res if isinstance(res, dict) else {"result": res}
        except Exception as exc:  # pragma: no cover - defensive integration guard
            return {"status": "error", "error": str(exc)}
    return None


def _try_optional_sens_finder(sessions_dir: Path) -> dict[str, Any] | None:
    try:
        from ml import sens_finder  # type: ignore[import-not-found]
    except ImportError:
        return None
    fn = getattr(sens_finder, "analyze_sessions_dir", None) or getattr(sens_finder, "recommend_sensitivity", None) or getattr(sens_finder, "find_sensitivity", None)
    if callable(fn):
        try:
            res = fn(sessions_dir)
            return res if isinstance(res, dict) else {"result": res}
        except Exception as exc:  # pragma: no cover - defensive integration guard
            return {"status": "error", "error": str(exc)}
    return None


def _infer_defect(
    rec: dict[str, Any],
    results_info: dict[str, Any] | None,
) -> str | None:
    if results_info:
        cand = results_info.get("primary_defect") or results_info.get("defect")
        if isinstance(cand, str) and cand in DEFECT_TEMPLATES:
            return cand

    focus = str(rec.get("drill_focus", ""))
    pillar = str(rec.get("pillar", ""))
    rationale = str(rec.get("rationale", "")).lower()

    if focus in ("calibration", "fatigue_recovery"):
        return None
    if focus == "precision":
        if "overshoot" in rationale:
            return "overshoot_long"
        return "micro_precision"
    if focus == "smoothness":
        return "smooth_jitter"
    if focus == "reactivity":
        return "reactive_latency"
    if focus == "switching_speed":
        return "switch_speed"
    if pillar == "static" and "octant" in rationale:
        return "weak_octant"
    return None


def run_suite(
    sessions_dir: str | Path = "data/sessions",
    *,
    maps_out: str | Path = "maps/generated",
    model_out: str | Path = "data/models/seq_v1.json",
) -> dict[str, Any]:
    """Run coach, optional Lane 1 modules, drill generator, ghosts, and sequence model."""
    s_dir = Path(sessions_dir)
    paired = load_sessions_dir(s_dir, require_adraw=False)

    rec = recommend_next_drill(s_dir)
    results_info = _try_optional_results_plus(s_dir)
    sens_info = _try_optional_sens_finder(s_dir)

    defect = _infer_defect(rec, results_info)
    drill_info: dict[str, Any] | None = None
    if defect is not None:
        drill_info = generate_micro_drill(defect, out_dir=maps_out, variant=0)

    cycle = build_micro_cycle(rec, defect, drill_info=drill_info)
    cold = cold_start_status(rec.get("pillar_ratings", {}))  # type: ignore[arg-type]
    progression = compute_progression_axes(paired)

    ghosts = export_pb_ghosts(s_dir, out_dir=s_dir)
    seq_res = train_sequence_pipeline(s_dir, out_json=model_out)

    report: dict[str, Any] = {
        "recommendation": rec,
        "defect": defect or "none",
        "drill": drill_info,
        "micro_cycle": cycle,
        "cold_start": cold,
        "progression": progression,
        "ghosts": ghosts,
        "sequence_model": {
            "status": seq_res.get("status"),
            "sessions_used": seq_res.get("sessions_used"),
            "windows_total": seq_res.get("windows_total"),
            "backend": seq_res.get("backend"),
            "metrics": seq_res.get("metrics"),
            "quantization_stats": (
                seq_res.get("quantization_int8", {}).get("classifier_stats")
                if isinstance(seq_res.get("quantization_int8"), dict)
                else None
            ),
            "onnx_exported": seq_res.get("onnx_exported", False),
            "model_path": Path(model_out).as_posix(),
        },
        "results_plus": results_info,
        "sens_finder": sens_info,
    }

    s_dir.mkdir(parents=True, exist_ok=True)
    state_path = write_coach_state(report, s_dir / "coach_state.txt")
    report_path = s_dir / "coach_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["coach_state_path"] = state_path.as_posix()
    report["coach_report_path"] = report_path.as_posix()
    return report


def _print_summary(report: dict[str, Any]) -> None:
    rec = report["recommendation"]
    cold = report["cold_start"]
    prog = report["progression"]
    ghosts = report["ghosts"]
    seq = report["sequence_model"]
    drill = report.get("drill")

    lines = [
        "=== adrenalina ML Suite Summary ===",
        f"{'Stage':<18} {'Status':<16} Detail",
        "-" * 72,
        f"{'Coach Rec':<18} {'OK':<16} {rec['scenario_name']} ({rec['pillar']}/{rec['drill_focus']}, conf={rec['confidence']})",
        f"{'Cold Start':<18} {str(cold['done']) + '/' + str(cold['total']):<16} remaining={cold['remaining_pillars']}",
        f"{'Progression':<18} {'holdout=' + str(prog['holdout_ready']):<16} peak={prog['peak']} avg={prog['avg']} vers={prog['versatility']}",
        f"{'Micro-Drill':<18} {('GENERATED' if drill else 'NONE'):<16} {drill['path'] if drill else 'defect=' + str(report['defect'])}",
        f"{'PB Ghosts':<18} {str(ghosts['count']) + ' exported':<16} default={ghosts['default_ghost'] or 'none'}",
        f"{'Sequence Model':<18} {str(seq['status']):<16} sess={seq['sessions_used']} win={seq['windows_total']} onnx={seq['onnx_exported']}",
        f"{'results_plus':<18} {('OK' if report['results_plus'] is not None else 'SKIPPED'):<16} optional Lane 1",
        f"{'sens_finder':<18} {('OK' if report['sens_finder'] is not None else 'SKIPPED'):<16} optional Lane 1",
        f"{'State Export':<18} {'OK':<16} {report['coach_state_path']}",
    ]
    print("\n".join(lines))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run adrenalina offline ML suite.")
    parser.add_argument("--sessions", default="data/sessions")
    parser.add_argument("--maps-out", default="maps/generated")
    parser.add_argument("--model-out", default="data/models/seq_v1.json")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = run_suite(args.sessions, maps_out=args.maps_out, model_out=args.model_out)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_summary(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
