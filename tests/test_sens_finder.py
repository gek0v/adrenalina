"""Unit tests for Phase 8 sensitivity finder analytics in `ml/sens_finder.py`."""

from __future__ import annotations

import math
import unittest
from pathlib import Path

from ml.adraw_reader import (
    ADRAW_MAGIC,
    ADRAW_VERSION,
    FLAG_ON_TARGET,
    FLAG_SHOT_EVENT,
    AdRawHeader,
    AdRawSession,
    AdTelemSample,
    SessionCsvRow,
)
from ml.sens_finder import (
    AB_BANDS,
    analyze_passive_window,
    calibrate_true_dpi,
    evaluate_ab_sweep,
    generate_ab_block_order,
    mdm_multiplier,
    suggest_training_sens,
)


def _make_row(day: str, idx: int, *, acc: float = 90.0, cm360: float = 40.0) -> SessionCsvRow:
    return SessionCsvRow(
        timestamp=f"{day} 12:0{idx % 10}:00",
        file=f"run_{day}_{idx}.adraw",
        scenario_idx=0,
        game_idx=0,
        dpi=800.0,
        sens=0.4,
        cm360=cm360,
        vfov=70.53,
        duration_s=60,
        score=1000,
        hits=10,
        misses=1,
        acc_or_tot=acc,
        rmse_or_over=0.0,
        avg_ttk_ms=500.0,
        kpm=10.0,
        samples=40,
        overflows=0,
    )


def _make_overshoot_session(overshoot_ratio: float = 0.25, fatigue: bool = False) -> AdRawSession:
    samples: list[AdTelemSample] = []
    t_ns = 1_000_000
    dt = 10_000_000
    for k in range(12):
        tgt = 10.0 * (k + 1)
        start = 10.0 * k
        # 3 samples approaching target + overshoot.
        err = 3.0 if (fatigue and k >= 8) else 0.0
        samples.append(AdTelemSample(t_ns, 0, 0, start, 0.0, tgt, 0.0, FLAG_ON_TARGET if not (fatigue and k >= 8) else 0))
        t_ns += dt
        samples.append(AdTelemSample(t_ns, 5, 0, start + 5.0, err, tgt, 0.0, FLAG_ON_TARGET if not (fatigue and k >= 8) else 0))
        t_ns += dt
        shot_pos = tgt + 10.0 * overshoot_ratio
        samples.append(AdTelemSample(t_ns, 5, 0, shot_pos, err, tgt, 0.0, FLAG_SHOT_EVENT | (FLAG_ON_TARGET if not (fatigue and k >= 8) else 0)))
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
        cm_per_360=40.0,
        vfov_deg=70.53,
        duration_s=60,
        score=0,
        hits=0,
        misses=0,
        acc_or_tot_pct=0.0,
    )
    return AdRawSession(path=Path("s.adraw"), header=hdr, samples=samples)


class TestSensFinder(unittest.TestCase):
    def test_calibrate_true_dpi(self) -> None:
        # Exactly 10 cm = 10 / 2.54 inches; 3149.6063 counts -> 800 DPI.
        res = calibrate_true_dpi(3149.6063, 10.0, nominal_dpi=800.0)
        self.assertAlmostEqual(float(res["dpi_real"]), 800.0, places=1)
        self.assertAlmostEqual(float(res["error_pct"]), 0.0, places=2)
        self.assertAlmostEqual(float(res["correction_factor"]), 1.0, places=4)

        with self.assertRaises(ValueError):
            calibrate_true_dpi(0.0, 10.0)
        with self.assertRaises(ValueError):
            calibrate_true_dpi(800.0, -5.0)

    def test_mdm_multiplier(self) -> None:
        base_fov = 70.53
        zoom_fov = 35.0
        # 0% MDM (focal length matching) = tan(z/2) / tan(b/2)
        expected_0 = math.tan(math.radians(zoom_fov) / 2.0) / math.tan(math.radians(base_fov) / 2.0)
        self.assertAlmostEqual(mdm_multiplier(base_fov, zoom_fov, coeff_p=0.0), expected_0, places=6)
        # 100% MDM (coeff_p = 1.0)
        expected_1 = math.atan(math.tan(math.radians(zoom_fov) / 2.0)) / math.atan(math.tan(math.radians(base_fov) / 2.0))
        self.assertAlmostEqual(mdm_multiplier(base_fov, zoom_fov, coeff_p=1.0), expected_1, places=6)
        self.assertAlmostEqual(mdm_multiplier(base_fov, base_fov, coeff_p=0.0), 1.0, places=6)

        with self.assertRaises(ValueError):
            mdm_multiplier(0.0, 35.0)

    def test_passive_window_anti_placebo_and_fatigue_guardrails(self) -> None:
        # < 6 runs -> insufficient_data
        few = [(_make_row("2026-12-24", i), _make_overshoot_session()) for i in range(4)]
        r_few = analyze_passive_window(few)
        self.assertEqual(r_few["status"], "insufficient_data")
        self.assertFalse(r_few["allow_permanent_change"])

        # >= 6 runs on single calendar day -> single_day_blocked
        one_day = [(_make_row("2026-12-25", i), _make_overshoot_session()) for i in range(7)]
        r_day = analyze_passive_window(one_day)
        self.assertEqual(r_day["status"], "single_day_blocked")
        self.assertFalse(r_day["allow_permanent_change"])

        # >= 6 runs across >= 2 days, dominated by fatigue -> blocked!
        fatigued = [
            (_make_row("2026-12-24" if i < 3 else "2026-12-25", i), _make_overshoot_session(0.25, fatigue=True))
            for i in range(6)
        ]
        r_fat = analyze_passive_window(fatigued)
        self.assertEqual(r_fat["status"], "fatigue_confounded")
        self.assertEqual(r_fat["recommended_action"], "hold_fatigue")
        self.assertFalse(r_fat["allow_permanent_change"])

        # >= 6 runs across >= 2 days, no fatigue, chronic overshoot -> allowed!
        clean = [
            (_make_row("2026-12-24" if i < 3 else "2026-12-25", i), _make_overshoot_session(0.25, fatigue=False))
            for i in range(6)
        ]
        r_ok = analyze_passive_window(clean)
        self.assertEqual(r_ok["status"], "ready")
        self.assertTrue(r_ok["allow_permanent_change"])
        self.assertEqual(r_ok["recommended_action"], "consider_slower_sens")

    def test_ab_sweep_order_and_evaluator(self) -> None:
        order1 = generate_ab_block_order(seed=42, blocks=3)
        order2 = generate_ab_block_order(seed=42, blocks=3)
        self.assertEqual(order1, order2)
        self.assertEqual(len(order1), 9)
        for i in range(0, 9, 3):
            self.assertEqual(set(order1[i : i + 3]), set(AB_BANDS))

        # Noisy / overlapping -> stays on base.
        noisy = {
            "slow_-12%": [
                {"tot_pct": 60, "sparc": -1.5, "ldlj": -5.0, "overshoot_rate": 0.2, "fatigue_delta": 0.1},
                {"tot_pct": 70, "sparc": -1.6, "ldlj": -5.2, "overshoot_rate": 0.3, "fatigue_delta": 0.2},
            ],
            "base": [
                {"tot_pct": 65, "sparc": -1.5, "ldlj": -5.0, "overshoot_rate": 0.2, "fatigue_delta": 0.1},
                {"tot_pct": 66, "sparc": -1.5, "ldlj": -5.1, "overshoot_rate": 0.2, "fatigue_delta": 0.1},
            ],
            "fast_+12%": [
                {"tot_pct": 62, "sparc": -1.7, "ldlj": -5.3, "overshoot_rate": 0.35, "fatigue_delta": 0.2},
                {"tot_pct": 68, "sparc": -1.5, "ldlj": -5.1, "overshoot_rate": 0.25, "fatigue_delta": 0.1},
            ],
        }
        r_noisy = evaluate_ab_sweep(noisy)
        self.assertEqual(r_noisy["selected_band"], "base")
        self.assertFalse(r_noisy["changed_from_base"])

        # Clear winner beyond CI margin -> selects fast_+12%.
        clear = {
            "slow_-12%": [{"tot_pct": 50 + i * 0.5, "sparc": -2.0, "overshoot_rate": 0.4} for i in range(5)],
            "base": [{"tot_pct": 60 + i * 0.5, "sparc": -1.7, "overshoot_rate": 0.3} for i in range(5)],
            "fast_+12%": [{"tot_pct": 85 + i * 0.5, "sparc": -1.2, "overshoot_rate": 0.1} for i in range(5)],
        }
        r_clear = evaluate_ab_sweep(clear)
        self.assertEqual(r_clear["selected_band"], "fast_+12%")
        self.assertTrue(r_clear["changed_from_base"])

    def test_suggest_training_sens(self) -> None:
        over = suggest_training_sens(40.0, overshoot_rate=0.65, undershoot_rate=0.10)
        self.assertTrue(over["recommended"])
        self.assertTrue(over["revert_required"])
        self.assertEqual(over["direction"], "faster_sens")
        self.assertLess(float(over["training_cm360"]), 40.0)
        self.assertGreaterEqual(int(over["rounds"]), 5)
        self.assertLessEqual(int(over["rounds"]), 10)

        under = suggest_training_sens(40.0, overshoot_rate=0.10, undershoot_rate=0.70)
        self.assertTrue(under["recommended"])
        self.assertTrue(under["revert_required"])
        self.assertEqual(under["direction"], "slower_sens")
        self.assertGreater(float(under["training_cm360"]), 40.0)

        bal = suggest_training_sens(40.0, overshoot_rate=0.25, undershoot_rate=0.20)
        self.assertFalse(bal["recommended"])
        self.assertFalse(bal["revert_required"])
        self.assertEqual(float(bal["training_cm360"]), 40.0)


if __name__ == "__main__":
    unittest.main()
