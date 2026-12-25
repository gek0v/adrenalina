"""Unit tests for Phase 8 sensitivity finder analytics (P0/P1/P2)."""

from __future__ import annotations

import io
import json
import math
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from ml.adraw_reader import (
    ADRAW_MAGIC,
    ADRAW_VERSION,
    CSV_COLUMNS,
    FLAG_ON_TARGET,
    FLAG_SHOT_EVENT,
    AdRawHeader,
    AdRawSession,
    AdTelemSample,
    SessionCsvRow,
)
from ml.sens_finder import (
    AB_BANDS,
    LOCAL_AB_BANDS,
    MIN_DISTINCT_DAYS,
    MIN_PASSIVE_RUNS,
    analyze_passive_window,
    calibrate_true_dpi,
    evaluate_ab_sweep,
    generate_ab_block_order,
    gp_suggest_next_cm360,
    main,
    mdm_multiplier,
    sprt_evaluate,
    suggest_training_sens,
    thompson_select_band,
    vfov_to_hfov_deg,
)


def _make_row(
    day: str,
    idx: int,
    *,
    acc: float = 90.0,
    cm360: float = 40.0,
    scenario_idx: int = 0,
    score: int = 1000,
) -> SessionCsvRow:
    return SessionCsvRow(
        timestamp=f"{day} 12:{idx % 60:02d}:00",
        file=f"run_{day}_{idx}.adraw",
        scenario_idx=scenario_idx,
        game_idx=0,
        dpi=800.0,
        sens=0.4,
        cm360=cm360,
        vfov=70.53,
        duration_s=60,
        score=score,
        hits=10,
        misses=1,
        acc_or_tot=acc,
        rmse_or_over=0.0,
        avg_ttk_ms=500.0,
        kpm=10.0,
        samples=40,
        overflows=0,
    )


def _make_overshoot_session(
    overshoot_ratio: float = 0.25,
    fatigue: bool = False,
    cm360: float = 40.0,
) -> AdRawSession:
    samples: list[AdTelemSample] = []
    t_ns = 1_000_000
    dt = 10_000_000
    for k in range(12):
        tgt = 10.0 * (k + 1)
        start = 10.0 * k
        err = 3.0 if (fatigue and k >= 8) else 0.0
        on_flag = 0 if (fatigue and k >= 8) else FLAG_ON_TARGET
        samples.append(AdTelemSample(t_ns, 0, 0, start, 0.0, tgt, 0.0, on_flag))
        t_ns += dt
        samples.append(AdTelemSample(t_ns, 5, 0, start + 5.0, err, tgt, 0.0, on_flag))
        t_ns += dt
        shot_pos = tgt + 10.0 * overshoot_ratio
        samples.append(AdTelemSample(t_ns, 5, 0, shot_pos, err, tgt, 0.0, FLAG_SHOT_EVENT | on_flag))
        t_ns += dt

    hdr = AdRawHeader(
        magic=ADRAW_MAGIC,
        version=ADRAW_VERSION,
        count=len(samples),
        overflows=0,
        scenario_idx=0,
        game_idx=0,
        dpi=800.0,
        sens=0.4,
        cm_per_360=cm360,
        vfov_deg=70.53,
        duration_s=60,
        score=0,
        hits=0,
        misses=0,
        acc_or_tot_pct=0.0,
    )
    return AdRawSession(path=Path("s.adraw"), header=hdr, samples=samples)


def _make_tracking_lag_session(lag_deg: float = -1.2, cm360: float = 34.0) -> AdRawSession:
    """Create a moving target where camera consistently lags (negative) or leads (positive)."""
    samples: list[AdTelemSample] = []
    t_ns = 1_000_000
    dt = 10_000_000
    for k in range(40):
        tgt = 1.0 * k  # moving +100 deg/s in yaw
        cam = tgt + lag_deg
        samples.append(AdTelemSample(t_ns, 2, 0, cam, 0.0, tgt, 0.0, FLAG_ON_TARGET))
        t_ns += dt

    hdr = AdRawHeader(
        magic=ADRAW_MAGIC,
        version=ADRAW_VERSION,
        count=len(samples),
        overflows=0,
        scenario_idx=1,
        game_idx=0,
        dpi=1600.0,
        sens=0.24,
        cm_per_360=cm360,
        vfov_deg=70.53,
        duration_s=60,
        score=0,
        hits=0,
        misses=0,
        acc_or_tot_pct=90.0,
    )
    return AdRawSession(path=Path("trk.adraw"), header=hdr, samples=samples)


class TestSensFinder(unittest.TestCase):
    def test_calibrate_true_dpi(self) -> None:
        res = calibrate_true_dpi(3149.6063, 10.0, nominal_dpi=800.0)
        self.assertAlmostEqual(float(res["dpi_real"]), 800.0, places=1)
        self.assertAlmostEqual(float(res["error_pct"]), 0.0, places=2)
        self.assertAlmostEqual(float(res["correction_factor"]), 1.0, places=4)
        with self.assertRaises(ValueError):
            calibrate_true_dpi(0.0, 10.0)
        with self.assertRaises(ValueError):
            calibrate_true_dpi(800.0, -5.0)

    def test_mdm_hfov_parity(self) -> None:
        # 16:9, VFOV 70.53 -> 35.0 deg: exact HFOV parity from deep research spec.
        base_hfov = vfov_to_hfov_deg(70.53, aspect_ratio=16.0 / 9.0)
        zoom_hfov = vfov_to_hfov_deg(35.0, aspect_ratio=16.0 / 9.0)
        self.assertAlmostEqual(mdm_multiplier(base_hfov, zoom_hfov, coeff_p=1.0), 0.5684, places=3)
        self.assertAlmostEqual(mdm_multiplier(base_hfov, zoom_hfov, coeff_p=0.0), 0.4459, places=3)
        self.assertAlmostEqual(mdm_multiplier(base_hfov, base_hfov, coeff_p=1.0), 1.0, places=6)
        with self.assertRaises(ValueError):
            vfov_to_hfov_deg(0.0)
        with self.assertRaises(ValueError):
            mdm_multiplier(0.0, 35.0)

    def test_passive_window_defaults_and_guardrails(self) -> None:
        self.assertEqual(MIN_PASSIVE_RUNS, 18)
        self.assertEqual(MIN_DISTINCT_DAYS, 3)

        # < 18 runs -> insufficient_data
        few = [(_make_row(f"2026-12-2{i % 3}", i), _make_overshoot_session()) for i in range(10)]
        r_few = analyze_passive_window(few)
        self.assertEqual(r_few["status"], "insufficient_data")
        self.assertFalse(r_few["allow_permanent_change"])

        # >= 18 runs across only 2 days -> single_day_blocked
        two_days = [(_make_row("2026-12-24" if i < 9 else "2026-12-25", i), _make_overshoot_session()) for i in range(18)]
        r_two = analyze_passive_window(two_days)
        self.assertEqual(r_two["status"], "single_day_blocked")
        self.assertFalse(r_two["allow_permanent_change"])

        # >= 18 runs across 3 days with fatigue -> fatigue_confounded
        days = ["2026-12-23", "2026-12-24", "2026-12-25"]
        fatigued = [(_make_row(days[i % 3], i), _make_overshoot_session(0.25, fatigue=True)) for i in range(18)]
        r_fat = analyze_passive_window(fatigued)
        self.assertEqual(r_fat["status"], "fatigue_confounded")
        self.assertEqual(r_fat["recommended_action"], "hold_fatigue")
        self.assertFalse(r_fat["allow_permanent_change"])

        # >= 18 runs across 3 days, clean chronic overshoot -> allowed with 95% CI > 0.
        clean = [(_make_row(days[i % 3], i), _make_overshoot_session(0.25, fatigue=False)) for i in range(18)]
        r_ok = analyze_passive_window(clean)
        self.assertEqual(r_ok["status"], "ready")
        self.assertTrue(r_ok["allow_permanent_change"])
        self.assertEqual(r_ok["recommended_action"], "consider_slower_sens")
        self.assertGreater(float(r_ok["signed_bias_ci_low"]), 0.0)

    def test_passive_window_context_isolation_and_tracking_branch(self) -> None:
        # 20.4 cm and 34.0 cm sessions must NEVER be mixed.
        days = ["2026-12-23", "2026-12-24", "2026-12-25"]
        mixed = [(_make_row(days[i % 3], i, cm360=20.4), _make_overshoot_session(0.25, cm360=20.4)) for i in range(10)]
        mixed += [(_make_row(days[i % 3], i + 10, cm360=34.0), _make_tracking_lag_session(-1.2, cm360=34.0)) for i in range(18)]
        res = analyze_passive_window(mixed)
        self.assertEqual(res["context_key"], "cm360:34.00")
        self.assertEqual(res["filtered_out_runs"], 10)
        self.assertEqual(res["run_count"], 18)
        self.assertEqual(res["status"], "ready")
        self.assertTrue(res["allow_permanent_change"])
        self.assertEqual(res["recommended_action"], "consider_faster_sens")
        self.assertLess(float(res["tracking_lag_bias_deg"]), -0.5)

        # Positive lead -> consider_slower_sens.
        lead = [(_make_row(days[i % 3], i, cm360=34.0), _make_tracking_lag_session(1.2, cm360=34.0)) for i in range(18)]
        r_lead = analyze_passive_window(lead)
        self.assertEqual(r_lead["recommended_action"], "consider_slower_sens")
        self.assertGreater(float(r_lead["tracking_lag_bias_deg"]), 0.5)

    def test_ab_block_order_no_boundary_repeats(self) -> None:
        for seed in range(25):
            order = generate_ab_block_order(seed=seed, blocks=6)
            self.assertEqual(len(order), 18)
            for i in range(0, len(order), len(AB_BANDS)):
                self.assertEqual(set(order[i : i + len(AB_BANDS)]), set(AB_BANDS))
            for i in range(1, len(order)):
                self.assertNotEqual(order[i], order[i - 1], f"Consecutive repeat at {i} for seed={seed}: {order}")

    def test_ab_sweep_unilateral_fatigue_washout_cluster_and_pad(self) -> None:
        # Warming up (negative fatigue_delta / rmse_q4 < rmse_q1) MUST incur 0 penalty.
        warmup_vs_fatigue = {
            "base": [
                {"tot_pct": 80, "sparc": -1.5, "fatigue_delta": 0.0, "rmse_q1": 1.0, "rmse_q4": 1.0, "tot_q1": 80, "tot_q4": 80, "block_id": "b1", "day": "d1"},
                {"tot_pct": 80, "sparc": -1.5, "fatigue_delta": 0.0, "rmse_q1": 1.0, "rmse_q4": 1.0, "tot_q1": 80, "tot_q4": 80, "block_id": "b2", "day": "d2"},
            ],
            "fast_+12%": [
                {"tot_pct": 80, "sparc": -1.5, "fatigue_delta": -5.0, "rmse_q1": 1.5, "rmse_q4": 0.5, "tot_q1": 75, "tot_q4": 85, "block_id": "b1", "day": "d1"},
                {"tot_pct": 80, "sparc": -1.5, "fatigue_delta": -4.0, "rmse_q1": 1.4, "rmse_q4": 0.6, "tot_q1": 76, "tot_q4": 84, "block_id": "b2", "day": "d2"},
                {"tot_pct": 10, "sparc": -9.0, "is_washout": True, "block_id": "b2", "day": "d2"},
            ],
            "slow_-12%": [
                {"tot_pct": 80, "sparc": -1.5, "fatigue_delta": 3.0, "rmse_q1": 1.0, "rmse_q4": 2.5, "tot_q1": 85, "tot_q4": 70, "block_id": "b1", "day": "d1"},
                {"tot_pct": 80, "sparc": -1.5, "fatigue_delta": 3.0, "rmse_q1": 1.0, "rmse_q4": 2.5, "tot_q1": 85, "tot_q4": 70, "block_id": "b2", "day": "d2"},
            ],
        }
        res = evaluate_ab_sweep(warmup_vs_fatigue)
        self.assertEqual(res["washout_dropped"], 1)
        self.assertTrue(res["block_centered"])
        # Warmup band must score >= base and strictly beat fatigued slow_-12%.
        bands = res["bands"]
        self.assertGreaterEqual(float(bands["fast_+12%"]["mean"]), float(bands["base"]["mean"]))
        self.assertGreater(float(bands["base"]["mean"]), float(bands["slow_-12%"]["mean"]))
        self.assertIsNotNone(bands["fast_+12%"]["se_cluster"])

        # Physical pad constraint blocks slow snail sens > 1.8 * pad_width_cm.
        snail = {
            "base": [
                {"tot_pct": 70, "sparc": -1.5, "block_id": "b1", "day": "d1"},
                {"tot_pct": 70, "sparc": -1.5, "block_id": "b2", "day": "d2"},
            ],
            "snail": [
                {"tot_pct": 95, "sparc": -1.0, "block_id": "b1", "day": "d1"},
                {"tot_pct": 95, "sparc": -1.0, "block_id": "b2", "day": "d2"},
            ],
        }
        r_pad = evaluate_ab_sweep(snail, pad_width_cm=30.0, band_cm360={"base": 35.0, "snail": 60.0})
        self.assertEqual(r_pad["pad_max_cm360"], 54.0)
        self.assertIn("snail", r_pad["blocked_by_pad"])
        self.assertEqual(r_pad["selected_band"], "base")
        self.assertFalse(r_pad["changed_from_base"])

    def test_p2_thompson_sprt_and_gp_ucb(self) -> None:
        # Thompson Sampling deterministic with seed and picks clear winner.
        means = {b: (0.25 if b == "+8%" else 0.0) for b in LOCAL_AB_BANDS}
        vars_ = {b: 0.0001 for b in LOCAL_AB_BANDS}
        t1 = thompson_select_band(means, vars_, seed=7)
        t2 = thompson_select_band(means, vars_, seed=7)
        self.assertEqual(t1, t2)
        self.assertEqual(t1["selected_band"], "+8%")

        # SPRT exact bounds A = ln((1-beta)/alpha), B = ln(beta/(1-alpha)).
        s_win = sprt_evaluate([0.05] * 6, mde=0.03, sigma_d=0.04, alpha=0.05, beta=0.20)
        self.assertAlmostEqual(float(s_win["bound_a"]), math.log(0.80 / 0.05), places=5)
        self.assertAlmostEqual(float(s_win["bound_b"]), math.log(0.20 / 0.95), places=5)
        self.assertEqual(s_win["decision"], "winner")

        s_no = sprt_evaluate([-0.02] * 6, mde=0.03, sigma_d=0.04, alpha=0.05, beta=0.20)
        self.assertEqual(s_no["decision"], "no_effect")

        s_cont = sprt_evaluate([0.02], mde=0.03, sigma_d=0.04, alpha=0.05, beta=0.20)
        self.assertEqual(s_cont["decision"], "continue")

        # GP-UCB respects pad_width_cm limit (1.8 * 25 = 45 cm max).
        obs = [(22.0, 0.4), (34.0, 0.9), (34.0, 0.88), (44.0, 0.7)]
        gp = gp_suggest_next_cm360(obs, low_cm=18.0, high_cm=65.0, pad_width_cm=25.0, kappa=1.4)
        self.assertEqual(gp["pad_max_cm360"], 45.0)
        self.assertGreaterEqual(float(gp["suggested_cm360"]), 18.0)
        self.assertLessEqual(float(gp["suggested_cm360"]), 45.0)

        gp_empty = gp_suggest_next_cm360([], pad_width_cm=25.0)
        self.assertLessEqual(float(gp_empty["suggested_cm360"]), 45.0)

    def test_suggest_training_sens(self) -> None:
        over = suggest_training_sens(40.0, overshoot_rate=0.65, undershoot_rate=0.10)
        self.assertTrue(over["recommended"])
        self.assertTrue(over["revert_required"])
        self.assertEqual(over["direction"], "faster_sens")
        self.assertLess(float(over["training_cm360"]), 40.0)

        under = suggest_training_sens(40.0, overshoot_rate=0.10, undershoot_rate=0.70)
        self.assertTrue(under["recommended"])
        self.assertEqual(under["direction"], "slower_sens")
        self.assertGreater(float(under["training_cm360"]), 40.0)

    def test_cli_json_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "sessions.csv"
            lines = [",".join(CSV_COLUMNS)]
            lines.append("2026-12-25 10:00:00,missing.adraw,0,0,1600,0.24,34.02,70.53,60,20000,100,5,95.0,0.0,290.0,100.0,0,0")
            csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["--sessions", tmp, "--pad-cm", "45", "--json"])
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            for key in ("action", "recommended_cm360", "pad_max_cm360", "confidence", "reason", "passive", "next_band_suggestion", "gp_suggestion"):
                self.assertIn(key, data)
            self.assertEqual(data["pad_max_cm360"], 81.0)


if __name__ == "__main__":
    unittest.main()
