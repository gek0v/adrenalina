"""Unit tests for the pure-stdlib adrenalina ML pipeline (`ml/`)."""

from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.adraw_reader import (
    ADRAW_MAGIC,
    ADRAW_VERSION,
    CSV_COLUMNS,
    FLAG_LMB_DOWN,
    FLAG_ON_TARGET,
    FLAG_SHOT_EVENT,
    FLAG_SWITCH_FLIP,
    HEADER_STRUCT,
    SAMPLE_STRUCT,
    AdRawHeader,
    AdRawSession,
    AdTelemSample,
    SessionCsvRow,
    load_sessions_dir,
    read_adraw,
    read_sessions_csv,
    write_adraw,
)
from ml.coach_ml import (
    PillarRating,
    build_pillar_ratings,
    recommend_next_drill,
    update_pillar_glicko2,
)
from ml.features import (
    compute_angular_speed_profile,
    compute_fatigue_trend,
    compute_flick_overshoot_metrics,
    compute_log_dimensionless_jerk,
    compute_sparc,
    compute_tracking_metrics,
    extract_session_features,
    resample_uniform,
)


def _make_header(scenario_idx: int = 0, count: int = 0, cm360: float = 35.0) -> AdRawHeader:
    return AdRawHeader(
        magic=ADRAW_MAGIC,
        version=ADRAW_VERSION,
        count=count,
        overflows=0,
        scenario_idx=scenario_idx,
        game_idx=0,
        dpi=800.0,
        sens=0.45,
        cm_per_360=cm360,
        vfov_deg=70.53,
        duration_s=60,
        score=120,
        hits=60,
        misses=8,
        acc_or_tot_pct=88.2,
        reserved=0,
    )


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _csv_row_dict(
    file_name: str,
    timestamp: str,
    scenario_idx: int,
    *,
    kpm: float = 75.0,
    acc_or_tot: float = 88.0,
    rmse_or_over: float = 2.0,
    cm360: float = 35.0,
    samples: int = 100,
) -> dict[str, object]:
    return {
        "timestamp": timestamp,
        "file": file_name,
        "scenario_idx": scenario_idx,
        "game_idx": 0,
        "dpi": 800.0,
        "sens": 0.45,
        "cm360": cm360,
        "vfov": 70.53,
        "duration_s": 60,
        "score": int(kpm),
        "hits": int(kpm),
        "misses": 5,
        "acc_or_tot": acc_or_tot,
        "rmse_or_over": rmse_or_over,
        "avg_ttk_ms": 650.0,
        "kpm": kpm,
        "samples": samples,
        "overflows": 0,
    }


def _min_jerk_speed(n: int, amplitude: float = 100.0) -> list[float]:
    out: list[float] = []
    for i in range(n):
        u = i / (n - 1)
        out.append(amplitude * (30.0 * (u**2) - 60.0 * (u**3) + 30.0 * (u**4)))
    return out


class TestAdRawReader(unittest.TestCase):
    def test_struct_sizes_match_c_static_asserts(self) -> None:
        self.assertEqual(HEADER_STRUCT.size, 64)
        self.assertEqual(SAMPLE_STRUCT.size, 40)

    def test_round_trip_write_and_read(self) -> None:
        samples = [
            AdTelemSample(1_000_000 * i, i, -i, 10.0 + i * 0.5, -2.0 + i * 0.1, 12.0, 0.0, FLAG_LMB_DOWN if i % 2 else FLAG_ON_TARGET)
            for i in range(8)
        ]
        hdr = _make_header(scenario_idx=1, count=len(samples))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.adraw"
            write_adraw(path, hdr, samples)
            self.assertEqual(path.stat().st_size, 64 + 40 * len(samples))

            session = read_adraw(path)
            self.assertEqual(session.header.magic, ADRAW_MAGIC)
            self.assertEqual(session.header.version, ADRAW_VERSION)
            self.assertEqual(session.header.count, len(samples))
            self.assertEqual(session.header.scenario_idx, 1)
            self.assertAlmostEqual(session.header.cm_per_360, 35.0, places=4)
            self.assertEqual(len(session.samples), len(samples))
            self.assertEqual(session.samples[0].t_ns, 0)
            self.assertEqual(session.samples[3].dx, 3)
            self.assertEqual(session.samples[3].dy, -3)
            self.assertTrue(session.samples[3].lmb_down)
            self.assertTrue(session.samples[2].on_target)

    def test_rejects_bad_magic_and_truncated_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_magic = Path(tmp) / "bad_magic.adraw"
            bad_hdr = _make_header(count=0)
            bad_bytes = bytearray(
                HEADER_STRUCT.pack(
                    b"BAD!", 1, 0, 0, bad_hdr.scenario_idx, 0, 800.0, 0.5, 35.0, 70.0, 60, 0, 0, 0, 0.0, 0
                )
            )
            bad_magic.write_bytes(bad_bytes)
            with self.assertRaisesRegex(ValueError, "magic"):
                read_adraw(bad_magic)

            short_hdr = Path(tmp) / "short.adraw"
            short_hdr.write_bytes(b"ADR1" + b"\x00" * 10)
            with self.assertRaisesRegex(ValueError, "Truncated"):
                read_adraw(short_hdr)

            trunc_payload = Path(tmp) / "trunc_payload.adraw"
            hdr = _make_header(count=2)
            write_adraw(
                trunc_payload,
                hdr,
                [
                    AdTelemSample(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0),
                    AdTelemSample(1000, 1, 1, 1.0, 0.0, 0.0, 0.0, 0),
                ],
            )
            raw = trunc_payload.read_bytes()
            trunc_payload.write_bytes(raw[:-12])
            with self.assertRaisesRegex(ValueError, "Truncated"):
                read_adraw(trunc_payload)

    def test_csv_missing_and_pairing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self.assertEqual(read_sessions_csv(base / "sessions.csv"), [])

            samples = [AdTelemSample(i * 4_000_000, 1, 0, float(i), 0.0, float(i), 0.0, FLAG_ON_TARGET) for i in range(6)]
            write_adraw(base / "s1.adraw", _make_header(scenario_idx=0, count=len(samples)), samples)
            _write_csv(
                base / "sessions.csv",
                [
                    _csv_row_dict("s1.adraw", "2026-12-25 10:00:00", 0, samples=6),
                    _csv_row_dict("missing.adraw", "2026-12-25 10:05:00", 1, samples=10),
                ],
            )

            paired = load_sessions_dir(base, require_adraw=False)
            self.assertEqual(len(paired), 2)
            self.assertIsNotNone(paired[0][1])
            self.assertIsNone(paired[1][1])
            with self.assertRaises(FileNotFoundError):
                load_sessions_dir(base, require_adraw=True)


class TestFeatures(unittest.TestCase):
    def test_sparc_and_jerk_prefer_smooth_over_jittery(self) -> None:
        fs = 250.0
        n = 250  # 1 second movement
        smooth = _min_jerk_speed(n, amplitude=10.0)
        jittery = [
            max(0.0, v + 35.0 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 7.0 * i / fs)))
            if 20 < i < 230
            else v
            for i, v in enumerate(smooth)
        ]

        sparc_smooth = compute_sparc(smooth, sample_rate_hz=fs)
        sparc_jittery = compute_sparc(jittery, sample_rate_hz=fs)
        self.assertGreater(sparc_smooth, sparc_jittery)

        ldlj_smooth = compute_log_dimensionless_jerk(smooth, sample_rate_hz=fs)
        ldlj_jittery = compute_log_dimensionless_jerk(jittery, sample_rate_hz=fs)
        self.assertGreater(ldlj_smooth, ldlj_jittery)

    def test_speed_profile_skips_non_monotonic_dt_and_resamples(self) -> None:
        samples = [
            AdTelemSample(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0),
            AdTelemSample(0, 0, 0, 5.0, 0.0, 0.0, 0.0, 0),  # duplicate t_ns -> skipped
            AdTelemSample(5_000, 1, 0, 1.0, 0.0, 0.0, 0.0, 0),  # 5 us batched burst -> accumulated
            AdTelemSample(10_000_000, 1, 0, 2.0, 0.0, 0.0, 0.0, 0),  # 200 deg/s
            AdTelemSample(20_000_000, 1, 0, 4.0, 0.0, 0.0, 0.0, 0),  # 200 deg/s
        ]
        times, speeds = compute_angular_speed_profile(samples)
        self.assertEqual(len(times), 2)
        self.assertAlmostEqual(speeds[0], 200.0, places=3)
        uniform = resample_uniform(times, speeds, rate_hz=200.0)
        self.assertGreaterEqual(len(uniform), 2)

    def test_tracking_metrics_lag_bias_sign_and_latency(self) -> None:
        dt_ns = 10_000_000  # 10 ms
        lagging = [
            AdTelemSample(i * dt_ns, 1, 0, float(i) * 0.5 - 2.0, 0.0, float(i) * 0.5, 0.0, 0)
            for i in range(40)
        ]
        leading = [
            AdTelemSample(i * dt_ns, 1, 0, float(i) * 0.5 + 1.5, 0.0, float(i) * 0.5, 0.0, FLAG_ON_TARGET)
            for i in range(40)
        ]
        m_lag = compute_tracking_metrics(lagging)
        m_lead = compute_tracking_metrics(leading)
        self.assertLess(m_lag["signed_lag_bias_deg"], 0.0)
        self.assertGreater(m_lead["signed_lag_bias_deg"], 0.0)
        self.assertAlmostEqual(m_lead["time_on_target_pct"], 100.0, places=2)
        self.assertAlmostEqual(m_lead["angular_rmse_deg"], 1.5, places=3)

        # Flip at sample 5 (t=50ms); camera reverses to match +yaw target at sample 15 (100ms latency).
        reactive = []
        for i in range(30):
            tgt_yaw = 10.0 - i * 0.4 if i <= 5 else 8.0 + (i - 5) * 0.6
            cam_yaw = 10.0 - i * 0.4 if i < 15 else 4.0 + (i - 15) * 0.6
            flags = FLAG_SWITCH_FLIP if i == 5 else 0
            reactive.append(AdTelemSample(i * dt_ns, 0, 0, cam_yaw, 0.0, tgt_yaw, 0.0, flags))
        m_react = compute_tracking_metrics(reactive)
        self.assertIsNotNone(m_react["reactive_latency_ms"])
        self.assertAlmostEqual(m_react["reactive_latency_ms"], 100.0, delta=15.0)

    def test_flick_overshoot_and_undershoot_signs(self) -> None:
        dt_ns = 10_000_000
        # Target at +10 deg yaw. Overshoot goes to +13 then shoots at +12.
        over_samples = [
            AdTelemSample(0, 0, 0, 0.0, 0.0, 10.0, 0.0, FLAG_SWITCH_FLIP),
            AdTelemSample(dt_ns, 1, 0, 6.0, 0.0, 10.0, 0.0, 0),
            AdTelemSample(2 * dt_ns, 1, 0, 13.0, 0.0, 10.0, 0.0, 0),
            AdTelemSample(3 * dt_ns, 0, 0, 12.0, 0.0, 10.0, 0.0, FLAG_SHOT_EVENT),
        ]
        # Undershoot stops and shoots at +7 deg.
        under_samples = [
            AdTelemSample(0, 0, 0, 0.0, 0.0, 10.0, 0.0, FLAG_SWITCH_FLIP),
            AdTelemSample(dt_ns, 1, 0, 4.0, 0.0, 10.0, 0.0, 0),
            AdTelemSample(2 * dt_ns, 1, 0, 7.0, 0.0, 10.0, 0.0, FLAG_SHOT_EVENT),
        ]
        over = compute_flick_overshoot_metrics(over_samples)
        under = compute_flick_overshoot_metrics(under_samples)
        self.assertGreater(over["mean_signed_error_ratio"], 0.0)
        self.assertGreater(over["mean_peak_overshoot_ratio"], 0.25)
        self.assertLess(under["mean_signed_error_ratio"], 0.0)

    def test_fatigue_trend_and_extract_session_features_json(self) -> None:
        samples = []
        for i in range(80):
            # First quarter accurate/on target; last quarter large error/off target.
            err = 0.2 if i < 20 else (0.6 if i < 40 else (1.0 if i < 60 else 3.5))
            flags = FLAG_ON_TARGET if i < 40 else 0
            samples.append(AdTelemSample(i * 10_000_000, 1, 0, err, 0.0, 0.0, 0.0, flags))
        trend = compute_fatigue_trend(samples)
        self.assertTrue(trend["fatigue_detected"])
        self.assertGreater(trend["rmse_delta_q4_q1"], 2.0)
        self.assertLess(trend["tot_delta_q4_q1"], -50.0)

        session = AdRawSession(path=Path("dummy.adraw"), header=_make_header(1, len(samples)), samples=samples)
        feats = extract_session_features(session)
        encoded = json.dumps(feats)
        self.assertIn("sparc", encoded)
        self.assertEqual(feats["pillar"], "smooth")


class TestCoachML(unittest.TestCase):
    def test_glicko2_rd_decreases_with_play_and_grows_with_idle(self) -> None:
        state = PillarRating(pillar="static", scenario_idx=0)
        initial_rd = state.rd
        state = update_pillar_glicko2(state, 0.7, timestamp="2026-12-01 10:00:00")
        rd_after_1 = state.rd
        self.assertLess(rd_after_1, initial_rd)
        state = update_pillar_glicko2(state, 0.7, timestamp="2026-12-01 10:05:00")
        self.assertLess(state.rd, rd_after_1)

        # Inactivity over 20 days inflates pre-update uncertainty relative to immediate rematch.
        immediate = update_pillar_glicko2(state, 0.5, timestamp="2026-12-01 10:10:00")
        after_gap = update_pillar_glicko2(state, 0.5, timestamp="2026-12-21 10:10:00")
        self.assertGreater(after_gap.rd, immediate.rd)

    def test_empty_dir_returns_calibration_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rec = recommend_next_drill(Path(tmp) / "nonexistent")
            self.assertEqual(rec["scenario_idx"], 0)
            self.assertEqual(rec["drill_focus"], "calibration")
            self.assertEqual(rec["total_sessions"], 0)

    def test_targets_weakest_pillar_when_balanced(self) -> None:
        rows: list[dict[str, object]] = []
        # Play 3 strong rounds on static, smooth, switching; 3 weak rounds on reactive (idx=2).
        day = 1
        for rep in range(3):
            rows.append(_csv_row_dict(f"a{rep}.adraw", f"2026-12-0{day} 10:00:00", 0, kpm=120.0, acc_or_tot=96.0))
            rows.append(_csv_row_dict(f"b{rep}.adraw", f"2026-12-0{day} 10:05:00", 1, acc_or_tot=88.0, rmse_or_over=1.2))
            rows.append(_csv_row_dict(f"c{rep}.adraw", f"2026-12-0{day} 10:10:00", 2, acc_or_tot=12.0, rmse_or_over=12.0))
            rows.append(_csv_row_dict(f"d{rep}.adraw", f"2026-12-0{day} 10:15:00", 3, kpm=95.0, acc_or_tot=92.0))
            day += 1

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            _write_csv(base / "sessions.csv", rows)
            paired = load_sessions_dir(base)
            ratings = build_pillar_ratings(paired)
            self.assertLess(ratings["reactive"].rating, ratings["static"].rating)
            rec = recommend_next_drill(base)
            self.assertEqual(rec["pillar"], "reactive")
            self.assertEqual(rec["scenario_idx"], 2)

    def test_cli_json_smoke(self) -> None:
        repo_root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(repo_root / "ml" / "coach_ml.py"), "--sessions", tmp, "--json"],
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            payload = json.loads(proc.stdout)
            for key in (
                "scenario_idx",
                "scenario_name",
                "drill_focus",
                "confidence",
                "pillar_ratings",
                "rationale",
            ):
                self.assertIn(key, payload)

    def test_tracking_reactive_latency_fallback_without_flip_flag(self) -> None:
        pts = [
            (0, 0.0, 0.0),
            (50, 1.0, 1.0),
            (100, 2.0, 2.0),
            (150, 3.0, 1.0),
            (250, 3.5, -1.0),
            (320, 2.5, -2.4),
            # Respawn jump (>250 deg/s) should not add a false flip
            (370, 2.0, 20.0),
            (420, 3.0, 20.5),
        ]
        samples = [
            AdTelemSample(t_ns=t * 1_000_000, dx=0, dy=0, cam_yaw=cy, cam_pitch=0.0, tgt_yaw=ty, tgt_pitch=0.0, flags=0)
            for t, cy, ty in pts
        ]
        metrics = compute_tracking_metrics(samples)
        self.assertEqual(metrics["reactive_latency_ms"], 170.0)


if __name__ == "__main__":
    unittest.main()
