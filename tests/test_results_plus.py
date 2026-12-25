"""Unit tests for Phase 6 analytics in `ml/results_plus.py`."""

from __future__ import annotations

import csv
import math
import tempfile
import unittest
from pathlib import Path

from ml.adraw_reader import (
    ADRAW_MAGIC,
    ADRAW_VERSION,
    FLAG_LMB_DOWN,
    FLAG_ON_TARGET,
    FLAG_SHOT_EVENT,
    AdRawHeader,
    AdRawSession,
    AdTelemSample,
    SessionCsvRow,
)
from ml.results_plus import (
    BANDS,
    OCTANTS,
    TRIAL_CSV_COLUMNS,
    analyze_sessions_dir,
    build_context_key,
    classify_band,
    classify_octant,
    compute_click_while_moving,
    compute_edge_tracking_ratio,
    compute_error_heatmap,
    compute_polar_grid,
    compute_projected_score,
    detect_context_breaks,
    export_trials_csv,
    extract_trials,
)


def _make_header(scenario_idx: int = 0, count: int = 0) -> AdRawHeader:
    return AdRawHeader(
        magic=ADRAW_MAGIC,
        version=ADRAW_VERSION,
        count=count,
        overflows=0,
        scenario_idx=scenario_idx,
        game_idx=0,
        dpi=800.0,
        sens=0.4,
        cm_per_360=40.821,
        vfov_deg=70.53,
        duration_s=60,
        score=0,
        hits=0,
        misses=0,
        acc_or_tot_pct=0.0,
    )


def _make_csv_row(
    idx: int,
    *,
    scenario_idx: int = 0,
    cm360: float = 40.821,
    dpi: float = 800.0,
    vfov: float = 70.53,
) -> SessionCsvRow:
    return SessionCsvRow(
        timestamp=f"2026-12-25 02:0{idx}:00",
        file=f"run_{idx}.adraw",
        scenario_idx=scenario_idx,
        game_idx=0,
        dpi=dpi,
        sens=0.4,
        cm360=cm360,
        vfov=vfov,
        duration_s=60,
        score=1000,
        hits=10,
        misses=1,
        acc_or_tot=90.9,
        rmse_or_over=0.0,
        avg_ttk_ms=500.0,
        kpm=10.0,
        samples=100,
        overflows=0,
    )


def _build_flick_session(
    trials_spec: list[tuple[float, float, float, bool]],
) -> AdRawSession:
    """Create synthetic discrete flick trials: (tgt_yaw, tgt_pitch, overshoot_deg, hit)."""
    samples: list[AdTelemSample] = []
    t_ns = 1_000_000_000
    cam_yaw = 0.0
    cam_pitch = 0.0
    dt_ns = 5_000_000  # 200 Hz

    for tgt_yaw, tgt_pitch, over_deg, hit in trials_spec:
        start_y, start_p = cam_yaw, cam_pitch
        dist = math.hypot(tgt_yaw - start_y, tgt_pitch - start_p)
        ux = (tgt_yaw - start_y) / max(1e-6, dist)
        uy = (tgt_pitch - start_p) / max(1e-6, dist)

        # Reaction delay (10 samples stationary).
        for _ in range(10):
            samples.append(AdTelemSample(t_ns, 0, 0, cam_yaw, cam_pitch, tgt_yaw, tgt_pitch, 0))
            t_ns += dt_ns

        # Ballistic flick + overshoot/undershoot settle (30 samples).
        steps = 30
        for s_idx in range(1, steps + 1):
            frac = s_idx / steps
            eased = 0.5 - 0.5 * math.cos(math.pi * frac)
            bump = math.sin(math.pi * frac) * over_deg
            cy = start_y + (tgt_yaw - start_y) * eased + ux * bump
            cp = start_p + (tgt_pitch - start_p) * eased + uy * bump
            samples.append(AdTelemSample(t_ns, 1, 0, cy, cp, tgt_yaw, tgt_pitch, 0))
            t_ns += dt_ns

        # Confirm dwell (8 samples) near target + offset.
        final_y = tgt_yaw + ux * over_deg * (0.2 if hit else 1.0)
        final_p = tgt_pitch + uy * over_deg * (0.2 if hit else 1.0)
        for _ in range(8):
            samples.append(AdTelemSample(t_ns, 0, 0, final_y, final_p, tgt_yaw, tgt_pitch, 0))
            t_ns += dt_ns

        shot_flags = FLAG_LMB_DOWN | FLAG_SHOT_EVENT | (FLAG_ON_TARGET if hit else 0)
        samples.append(AdTelemSample(t_ns, 0, 0, final_y, final_p, tgt_yaw, tgt_pitch, shot_flags))
        t_ns += dt_ns
        cam_yaw, cam_pitch = final_y, final_p

    return AdRawSession(path=Path("synthetic.adraw"), header=_make_header(0, len(samples)), samples=samples)


class TestResultsPlus(unittest.TestCase):
    def test_octant_and_band_classification(self) -> None:
        self.assertEqual(classify_octant(10.0, 0.0), "E")
        self.assertEqual(classify_octant(10.0, 10.0), "NE")
        self.assertEqual(classify_octant(0.0, 10.0), "N")
        self.assertEqual(classify_octant(-10.0, 10.0), "NW")
        self.assertEqual(classify_octant(-10.0, 0.0), "W")
        self.assertEqual(classify_octant(-10.0, -10.0), "SW")
        self.assertEqual(classify_octant(0.0, -10.0), "S")
        self.assertEqual(classify_octant(10.0, -10.0), "SE")

        self.assertEqual(classify_band(2.0), "micro")
        self.assertEqual(classify_band(5.0), "medium")
        self.assertEqual(classify_band(15.0), "medium")
        self.assertEqual(classify_band(15.1), "long")

    def test_context_key_and_breaks(self) -> None:
        key = build_context_key("1w6ts", "abcdef123456", 40.82, 800.0, 70.53)
        self.assertEqual(key, "1w6ts|abcdef12|cm=41.0|dpi=800|vfov=70.5")
        rows = [
            _make_csv_row(0, cm360=40.82),
            _make_csv_row(1, cm360=40.91),  # rounds to 41.0 -> same context
            _make_csv_row(2, cm360=35.0),   # break
            _make_csv_row(3, cm360=35.0, scenario_idx=1),  # break
        ]
        self.assertEqual(detect_context_breaks(rows), [2, 3])

    def test_extract_trials_grid_heatmap_and_projected_score(self) -> None:
        sess = _build_flick_session(
            [
                (3.0, 0.0, 0.4, True),    # micro E overshoot hit
                (13.0, 0.0, -1.0, False), # medium E undershoot miss
                (13.0, 20.0, 0.8, True),  # long N overshoot hit
                (0.0, 10.0, 0.0, True),   # long SW exact hit
            ]
        )
        trials = extract_trials(sess, target_radius_deg=1.0)
        self.assertEqual(len(trials), 4)
        expected_keys = set(TRIAL_CSV_COLUMNS)
        for tr in trials:
            self.assertEqual(set(tr.keys()), expected_keys)
        self.assertEqual([t["streak"] for t in trials], [1, 0, 1, 2])
        self.assertGreater(float(trials[0]["effective_dps"]), 0.0)
        self.assertEqual(float(trials[1]["effective_dps"]), 0.0)

        grid = compute_polar_grid(trials)
        self.assertEqual(set(grid.keys()), set(OCTANTS))
        self.assertEqual(set(grid["E"].keys()), set(BANDS))
        self.assertEqual(grid["E"]["micro"]["n"], 1)
        self.assertEqual(grid["E"]["medium"]["n"], 1)
        self.assertEqual(grid["E"]["medium"]["accuracy_pct"], 0.0)

        hm = compute_error_heatmap(trials, bins=5)
        self.assertEqual(len(hm["counts"]), 5)
        self.assertEqual(sum(sum(row) for row in hm["counts"]), 4)

        # Projected score via phase tuples.
        phases = [
            (200.0, 120.0, 80.0, 100.0, -1.5),
            (180.0, 110.0, 60.0, 90.0, -1.4),
            (190.0, 115.0, 40.0, 60.0, -1.6),
            (210.0, 125.0, 90.0, 130.0, -1.7),
        ]
        proj = compute_projected_score(phases)
        self.assertIn(proj["dominant_bottleneck"], ("rt_ms", "ballistic_ms", "corrective_ms", "confirm_ms"))
        self.assertGreater(float(proj["projected_kpm"]), float(proj["current_kpm"]))

    def test_click_while_moving_guards_batched_dt(self) -> None:
        t0 = 10_000_000
        samples = [
            AdTelemSample(t0, 0, 0, 0.0, 0.0, 1.0, 0.0, 0),
            # 10 ms later, moved 1.0 deg -> 100 deg/s
            AdTelemSample(t0 + 10_000_000, 10, 0, 1.0, 0.0, 1.0, 0.0, 0),
            # Duplicate timestamp (dt == 0) with shot event must walk back safely.
            AdTelemSample(t0 + 10_000_000, 0, 0, 1.0, 0.0, 1.0, 0.0, FLAG_SHOT_EVENT),
        ]
        res = compute_click_while_moving(samples)
        self.assertEqual(res["count"], 1)
        self.assertAlmostEqual(float(res["mean_deg_s"]), 100.0, places=1)

    def test_edge_tracking_ratio_and_exits(self) -> None:
        # Target moves +yaw at 20 deg/s. Radius explicit = 1.0 deg.
        t0 = 1_000_000
        dt = 50_000_000  # 50 ms
        samples = [
            AdTelemSample(t0 + 0 * dt, 0, 0, 0.2, 0.0, 0.0, 0.0, FLAG_ON_TARGET),  # center (0.2 <= 0.5)
            AdTelemSample(t0 + 1 * dt, 0, 0, 1.8, 0.0, 1.0, 0.0, FLAG_ON_TARGET),  # outer (0.8 > 0.7)
            AdTelemSample(t0 + 2 * dt, 0, 0, 0.5, 0.0, 2.0, 0.0, 0),               # trailing exit (cam < tgt)
            AdTelemSample(t0 + 3 * dt, 0, 0, 3.3, 0.0, 3.0, 0.0, FLAG_ON_TARGET),  # center (0.3 <= 0.5)
            AdTelemSample(t0 + 4 * dt, 0, 0, 5.5, 0.0, 4.0, 0.0, 0),               # leading exit (cam > tgt)
        ]
        res = compute_edge_tracking_ratio(samples, target_radius_deg=1.0)
        self.assertEqual(res["radius_source"], "explicit")
        self.assertEqual(res["on_target_samples"], 3)
        self.assertAlmostEqual(float(res["center_mass_ratio"]), 2.0 / 3.0, places=3)
        self.assertAlmostEqual(float(res["outer_ring_ratio"]), 1.0 / 3.0, places=3)
        self.assertEqual(res["trailing_exits"], 1)
        self.assertEqual(res["leading_exits"], 1)

    def test_export_trials_csv(self) -> None:
        sess = _build_flick_session([(6.0, 0.0, 0.2, True)])
        trials = extract_trials(sess, target_radius_deg=1.0)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "trials.csv"
            export_trials_csv(trials, out)
            with out.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                self.assertEqual(tuple(reader.fieldnames or ()), TRIAL_CSV_COLUMNS)
                rows = list(reader)
            self.assertEqual(len(rows), 1)

    def test_smoke_on_real_sessions_dir_if_present(self) -> None:
        real_dir = Path("data/sessions")
        if not (real_dir / "sessions.csv").exists():
            self.skipTest("No real data/sessions directory available.")
        report = analyze_sessions_dir(real_dir)
        self.assertGreater(int(report["session_count"]), 0)
        self.assertGreater(int(report["total_trials"]), 0)


if __name__ == "__main__":
    unittest.main()
