"""Unit tests for Phase 7 & 9 Python ML modules (`map_generator`, `sequence_model`, `ghost_replay`, `run_ml_suite`)."""

from __future__ import annotations

import csv
import json
import math
import tempfile
import unittest
from pathlib import Path

from ml.adraw_reader import (
    ADRAW_MAGIC,
    ADRAW_VERSION,
    CSV_COLUMNS,
    FLAG_LMB_DOWN,
    FLAG_ON_TARGET,
    FLAG_SHOT_EVENT,
    AdRawHeader,
    AdRawSession,
    AdTelemSample,
    write_adraw,
)
from ml.ghost_replay import (
    GHOST_COLUMNS,
    compare_against_ghost,
    downsample_session_rows,
    export_pb_ghosts,
    load_ghost_csv,
)
from ml.map_generator import (
    COACH_STATE_KEYS,
    DEFECT_TEMPLATES,
    build_micro_cycle,
    cold_start_status,
    compute_progression_axes,
    generate_micro_drill,
    write_coach_state,
)
from ml.sequence_model import (
    extract_sequence_windows,
    quantize_int8_per_tensor,
    train_sequence_pipeline,
)
from scripts import run_ml_suite, validate_maps


def _make_synthetic_session(
    path: Path,
    *,
    scenario_idx: int = 0,
    score: int = 12000,
    n_samples: int = 240,
    dt_ns: int = 4_000_000,
    jitter: float = 0.0,
    overshoot: bool = False,
    panic: bool = False,
) -> AdRawSession:
    samples: list[AdTelemSample] = []
    t = 1_000_000_000
    for i in range(n_samples):
        phase = i / 20.0
        tgt_y = 6.0 * math.sin(phase)
        tgt_p = 2.0 * math.cos(phase * 0.7)
        err_y = 0.0
        if overshoot:
            err_y = 2.5 * math.sin(i / 6.0)
        elif panic:
            err_y = 3.2 if (i % 10 < 5) else -3.2
        elif jitter > 0.0:
            err_y = jitter * (1.0 if i % 2 == 0 else -1.0)
        cam_y = tgt_y + err_y
        cam_p = tgt_p + (0.2 if jitter > 0.0 and i % 2 == 0 else -0.2 if jitter > 0.0 else 0.0)
        dx = int(round((12 if i % 2 == 0 else -12) if jitter > 0.0 else 3 * math.cos(phase)))
        dy = int(round((8 if i % 2 == 0 else -8) if jitter > 0.0 else 1 * math.sin(phase)))
        flags = FLAG_ON_TARGET if abs(err_y) < 0.8 else 0
        if panic and (i % 6 == 0):
            flags |= FLAG_SHOT_EVENT | FLAG_LMB_DOWN
        elif i % 30 == 15:
            flags |= FLAG_SHOT_EVENT | FLAG_LMB_DOWN
        samples.append(
            AdTelemSample(
                t_ns=t,
                dx=dx,
                dy=dy,
                cam_yaw=cam_y,
                cam_pitch=cam_p,
                tgt_yaw=tgt_y,
                tgt_pitch=tgt_p,
                flags=flags,
            )
        )
        t += dt_ns

    hdr = AdRawHeader(
        magic=ADRAW_MAGIC,
        version=ADRAW_VERSION,
        count=len(samples),
        overflows=0,
        scenario_idx=scenario_idx,
        game_idx=0,
        dpi=800.0,
        sens=0.4,
        cm_per_360=40.821,
        vfov_deg=70.53,
        duration_s=60,
        score=score,
        hits=100,
        misses=5,
        acc_or_tot_pct=95.0,
    )
    write_adraw(path, hdr, samples)
    return AdRawSession(path=path, header=hdr, samples=samples)


def _write_sessions_csv(sessions_dir: Path, rows: list[dict[str, object]]) -> Path:
    csv_path = sessions_dir / "sessions.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return csv_path


class MapGeneratorTests(unittest.TestCase):
    def test_all_defect_templates_validate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            seen_ids: set[str] = set()
            for defect in DEFECT_TEMPLATES:
                info = generate_micro_drill(defect, out_dir=tmp, variant=0)
                self.assertTrue(info["validated"])
                self.assertNotIn(info["id"], seen_ids)
                seen_ids.add(info["id"])
                kv, errs = validate_maps.validate_file(Path(info["path"]))
                self.assertEqual(errs, [], f"Defect {defect} failed validation: {errs}")
                self.assertLessEqual(len(kv["description"]), 34)

                info_v1 = generate_micro_drill(defect, out_dir=tmp, variant=1)
                self.assertNotEqual(info_v1["id"], info["id"])
                _kv1, errs1 = validate_maps.validate_file(Path(info_v1["path"]))
                self.assertEqual(errs1, [], f"Variant 1 of {defect} failed: {errs1}")

    def test_micro_cycle_and_cold_start_and_coach_state(self) -> None:
        ratings_partial = {
            "static": {"rating": 1620.0, "rd": 120.0, "games_played": 3},
            "smooth": {"rating": 1500.0, "rd": 350.0, "games_played": 0},
            "reactive": {"rating": 1480.0, "rd": 240.0, "games_played": 1},
            "switching": {"rating": 1500.0, "rd": 350.0, "games_played": 0},
        }
        cs = cold_start_status(ratings_partial)
        self.assertEqual(cs["done"], 2)
        self.assertEqual(cs["total"], 4)
        self.assertFalse(cs["ready"])
        self.assertEqual(cs["remaining_pillars"], ["smooth", "switching"])

        rec = {
            "scenario_idx": 1,
            "scenario_name": "Smoothbot",
            "pillar": "smooth",
            "drill_focus": "smoothness",
            "confidence": 0.65,
            "pillar_ratings": ratings_partial,
            "rationale": "Line one\nline two=test",
        }
        cycle = build_micro_cycle(rec, "smooth_jitter", {"path": "maps/generated/drill_smooth_jitter.admap"})
        self.assertGreaterEqual(cycle["drill_duration_s"], 60)
        self.assertLessEqual(cycle["drill_duration_s"], 90)
        self.assertEqual(cycle["remeasure_metric"], "sparc")

        with tempfile.TemporaryDirectory() as tmp:
            state_path = write_coach_state(
                {
                    "recommendation": rec,
                    "defect": "smooth_jitter",
                    "micro_cycle": cycle,
                    "cold_start": cs,
                    "progression": {"peak": 78.2, "avg": 61.5, "versatility": 55.0},
                },
                Path(tmp) / "coach_state.txt",
            )
            lines = state_path.read_text(encoding="utf-8").splitlines()
            parsed = dict(line.split("=", 1) for line in lines)
            for key in COACH_STATE_KEYS:
                self.assertIn(key, parsed)
                self.assertNotIn("\n", parsed[key])
            self.assertEqual(parsed["version"], "1")
            self.assertEqual(parsed["cold_start_total"], "4")
            self.assertEqual(parsed["defect"], "smooth_jitter")

    def test_progression_axes_separates_generated(self) -> None:
        from ml.adraw_reader import SessionCsvRow

        bench = SessionCsvRow(
            "2026-12-25 01:00:00", "run_00.adraw", 0, 0, 800, 0.4, 40.8, 70.5,
            60, 15000, 120, 5, 96.0, -0.05, 320.0, 120.0, 1000, 0,
        )
        gen = SessionCsvRow(
            "2026-12-25 01:05:00", "drill_overshoot_00.adraw", 0, 0, 800, 0.4, 40.8, 70.5,
            60, 19000, 150, 2, 99.0, 0.0, 250.0, 150.0, 1000, 0,
        )
        axes = compute_progression_axes([(bench, None), (gen, None)])
        self.assertEqual(axes["benchmark_count"], 1)
        self.assertEqual(axes["generated_count"], 1)
        self.assertGreater(axes["peak"], 0.0)


class SequenceModelTests(unittest.TestCase):
    def test_window_extraction_skips_short_dt_and_labels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sess = _make_synthetic_session(Path(tmp) / "jitter.adraw", n_samples=120, jitter=0.5)
            # Inject duplicate / sub-50us timestamp sample.
            s0 = sess.samples[0]
            bad_sample = AdTelemSample(s0.t_ns + 10_000, 1, 1, 0.0, 0.0, 0.0, 0.0, 0)
            patched = AdRawSession(
                path=sess.path,
                header=sess.header,
                samples=[s0, bad_sample] + sess.samples[1:],
            )
            wins, labels = extract_sequence_windows(patched, window_len=32, stride=16)
            self.assertGreater(len(labels), 0)
            self.assertEqual(wins.shape[1], 32)
            self.assertEqual(wins.shape[2], 8)
            self.assertIn("high_jitter", labels)

    def test_int8_quantization(self) -> None:
        weights = [[0.5, -1.0, 0.25, 0.0], [0.1, -0.75, 0.9, -0.33]]
        res = quantize_int8_per_tensor(weights)
        self.assertLess(res["mae"], 0.01)
        self.assertGreater(res["compression_ratio"], 2.5)
        self.assertEqual(len(res["q_int8"]), 8)

    def test_train_pipeline_insufficient_and_full(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out_json = tmp_dir / "seq_v1.json"
            empty_res = train_sequence_pipeline(tmp_dir, out_json=out_json)
            self.assertEqual(empty_res["status"], "insufficient_data")
            self.assertFalse(empty_res["onnx_exported"])

            s1 = tmp_dir / "run_00.adraw"
            s2 = tmp_dir / "run_01.adraw"
            s3 = tmp_dir / "run_02.adraw"
            _make_synthetic_session(s1, scenario_idx=0, score=12000, overshoot=True)
            _make_synthetic_session(s2, scenario_idx=1, score=8000, jitter=0.6)
            _make_synthetic_session(s3, scenario_idx=2, score=9000, panic=True)
            _write_sessions_csv(
                tmp_dir,
                [
                    {
                        "timestamp": "2026-12-25 01:00:00", "file": s1.name, "scenario_idx": 0,
                        "game_idx": 0, "dpi": 800, "sens": 0.4, "cm360": 40.8, "vfov": 70.5,
                        "duration_s": 60, "score": 12000, "hits": 100, "misses": 5,
                        "acc_or_tot": 95.0, "rmse_or_over": -0.05, "avg_ttk_ms": 350.0,
                        "kpm": 100.0, "samples": 240, "overflows": 0,
                    },
                    {
                        "timestamp": "2026-12-25 01:02:00", "file": s2.name, "scenario_idx": 1,
                        "game_idx": 0, "dpi": 800, "sens": 0.4, "cm360": 40.8, "vfov": 70.5,
                        "duration_s": 60, "score": 8000, "hits": 0, "misses": 0,
                        "acc_or_tot": 62.0, "rmse_or_over": 2.4, "avg_ttk_ms": 0.0,
                        "kpm": 0.0, "samples": 240, "overflows": 0,
                    },
                    {
                        "timestamp": "2026-12-25 01:04:00", "file": s3.name, "scenario_idx": 2,
                        "game_idx": 0, "dpi": 800, "sens": 0.4, "cm360": 40.8, "vfov": 70.5,
                        "duration_s": 60, "score": 9000, "hits": 0, "misses": 0,
                        "acc_or_tot": 50.0, "rmse_or_over": 3.5, "avg_ttk_ms": 0.0,
                        "kpm": 0.0, "samples": 240, "overflows": 0,
                    },
                ],
            )
            res = train_sequence_pipeline(tmp_dir, out_json=out_json, window_len=32, stride=8)
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["sessions_used"], 3)
            self.assertGreater(res["windows_total"], 10)
            self.assertIn("quantization_int8", res)
            self.assertIn("autoencoder", res)
            self.assertFalse(res["onnx_exported"])
            saved = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"], "ok")


class GhostReplayTests(unittest.TestCase):
    def test_downsample_export_and_compare(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            s_low = _make_synthetic_session(tmp_dir / "run_00_low.adraw", scenario_idx=0, score=11000, n_samples=1500)
            s_high = _make_synthetic_session(tmp_dir / "run_00_high.adraw", scenario_idx=0, score=18000, n_samples=1500)
            s_other = _make_synthetic_session(tmp_dir / "run_01.adraw", scenario_idx=1, score=5000, n_samples=400, jitter=0.8)
            _write_sessions_csv(
                tmp_dir,
                [
                    {
                        "timestamp": "2026-12-25 01:00:00", "file": s_low.path.name, "scenario_idx": 0,
                        "game_idx": 0, "dpi": 800, "sens": 0.4, "cm360": 40.8, "vfov": 70.5,
                        "duration_s": 60, "score": 11000, "hits": 90, "misses": 8,
                        "acc_or_tot": 91.0, "rmse_or_over": -0.1, "avg_ttk_ms": 380.0,
                        "kpm": 90.0, "samples": 1500, "overflows": 0,
                    },
                    {
                        "timestamp": "2026-12-25 01:02:00", "file": s_high.path.name, "scenario_idx": 0,
                        "game_idx": 0, "dpi": 800, "sens": 0.4, "cm360": 40.8, "vfov": 70.5,
                        "duration_s": 60, "score": 18000, "hits": 180, "misses": 4,
                        "acc_or_tot": 97.8, "rmse_or_over": -0.02, "avg_ttk_ms": 310.0,
                        "kpm": 180.0, "samples": 1500, "overflows": 0,
                    },
                    {
                        "timestamp": "2026-12-25 01:04:00", "file": s_other.path.name, "scenario_idx": 1,
                        "game_idx": 0, "dpi": 800, "sens": 0.4, "cm360": 40.8, "vfov": 70.5,
                        "duration_s": 60, "score": 5000, "hits": 0, "misses": 0,
                        "acc_or_tot": 55.0, "rmse_or_over": 3.0, "avg_ttk_ms": 0.0,
                        "kpm": 0.0, "samples": 400, "overflows": 0,
                    },
                ],
            )
            ds = downsample_session_rows(s_high, max_rows=1024)
            self.assertEqual(len(ds), 1024)

            manifest = export_pb_ghosts(tmp_dir, out_dir=tmp_dir, max_rows=1024)
            self.assertEqual(manifest["count"], 2)
            self.assertEqual(manifest["ghosts"]["0"]["source_file"], s_high.path.name)
            g0 = Path(manifest["ghosts"]["0"]["path"])
            self.assertTrue((tmp_dir / "ghost_pb.csv").exists())
            with g0.open("r", encoding="utf-8") as handle:
                header = handle.readline().strip().split(",")
            self.assertEqual(tuple(header), GHOST_COLUMNS)

            rows0 = load_ghost_csv(g0)
            self.assertLessEqual(len(rows0), 1024)
            self_cmp = compare_against_ghost(s_high, rows0)
            self.assertLess(self_cmp["mean_angular_dev_deg"], 0.1)
            diff_cmp = compare_against_ghost(s_other, rows0)
            self.assertGreater(diff_cmp["mean_angular_dev_deg"], 0.4)


class RunMlSuiteTests(unittest.TestCase):
    def test_end_to_end_suite_in_tempdir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            s_dir = tmp_dir / "sessions"
            m_dir = tmp_dir / "maps_gen"
            model_out = tmp_dir / "models" / "seq_v1.json"
            s_dir.mkdir(parents=True)
            s1 = _make_synthetic_session(s_dir / "run_00.adraw", scenario_idx=0, score=14000, overshoot=True)
            s2 = _make_synthetic_session(s_dir / "run_01.adraw", scenario_idx=1, score=6000, jitter=0.5)
            _write_sessions_csv(
                s_dir,
                [
                    {
                        "timestamp": "2026-12-25 01:00:00", "file": s1.path.name, "scenario_idx": 0,
                        "game_idx": 0, "dpi": 800, "sens": 0.4, "cm360": 40.8, "vfov": 70.5,
                        "duration_s": 60, "score": 14000, "hits": 120, "misses": 15,
                        "acc_or_tot": 88.9, "rmse_or_over": -0.1, "avg_ttk_ms": 340.0,
                        "kpm": 120.0, "samples": 240, "overflows": 0,
                    },
                    {
                        "timestamp": "2026-12-25 01:02:00", "file": s2.path.name, "scenario_idx": 1,
                        "game_idx": 0, "dpi": 800, "sens": 0.4, "cm360": 40.8, "vfov": 70.5,
                        "duration_s": 60, "score": 6000, "hits": 0, "misses": 0,
                        "acc_or_tot": 50.0, "rmse_or_over": 3.2, "avg_ttk_ms": 0.0,
                        "kpm": 0.0, "samples": 240, "overflows": 0,
                    },
                ],
            )
            report = run_ml_suite.run_suite(s_dir, maps_out=m_dir, model_out=model_out)
            self.assertTrue((s_dir / "coach_state.txt").exists())
            self.assertTrue((s_dir / "coach_report.json").exists())
            self.assertTrue((s_dir / "ghost_pb.csv").exists())
            self.assertTrue(model_out.exists())
            self.assertEqual(report["sequence_model"]["status"], "ok")


if __name__ == "__main__":
    unittest.main()
