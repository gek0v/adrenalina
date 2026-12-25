"""Unit tests for scripts/validate_maps.py (.admap v1/v2 contract)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import validate_maps as vm  # noqa: E402


def _write_map(tmpdir: Path, name: str, text: str) -> Path:
    path = tmpdir / name
    path.write_text(text, encoding="utf-8")
    return path


BASE_V1 = """# adrenalina map v1
id=test_v1
name=Test V1
pillar=CLICKING
kind=static
description=Valid v1 test scenario.
duration_s=60
target_count=6
target_radius=0.40
target_collision=1
wall_w=18.0
wall_h=9.5
speed_min=0.0
speed_max=0.0
switch_min_s=0.0
switch_max_s=0.0
dps=0.0
"""

BASE_V2 = """# adrenalina map v2
id=test_v2
name=Test V2
pillar=DYNAMIC
kind=dynamic_click
description=Valid v2 test scenario.
duration_s=60
target_count=4
target_radius=0.45
target_collision=0
wall_w=22.0
wall_h=12.0
speed_min=2.5
speed_max=4.5
switch_min_s=0.8
switch_max_s=1.6
dps=0.0
motion=parabolic
fire_mode=one_tap
hp_mode=one_tap
hfov_deg=110.0
ttl_ms=650
regen_per_s=25.0
scoring=sqrt_acc
gravity_min=14.0
gravity_max=28.0
micro=1
"""


class ValidateMapsTests(unittest.TestCase):
    def test_valid_v1_backward_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = _write_map(Path(td), "v1.admap", BASE_V1)
            kv, errs = vm.validate_file(p)
            self.assertEqual(errs, [])
            self.assertEqual(kv["id"], "test_v1")
            self.assertEqual(vm.detect_version(p), "v1")

    def test_valid_v2_all_optional_keys(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = _write_map(Path(td), "v2.admap", BASE_V2)
            kv, errs = vm.validate_file(p)
            self.assertEqual(errs, [])
            self.assertEqual(kv["motion"], "parabolic")
            self.assertEqual(vm.detect_version(p), "v2")

    def test_invalid_header_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = _write_map(
                Path(td),
                "bad.admap",
                BASE_V1.replace("# adrenalina map v1", "# adrenalina map v3"),
            )
            _, errs = vm.validate_file(p)
            self.assertTrue(any("first non-empty line" in e for e in errs))

    def test_unknown_key_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = _write_map(Path(td), "unk.admap", BASE_V2 + "bogus_key=123\n")
            _, errs = vm.validate_file(p)
            self.assertTrue(any("unknown key 'bogus_key'" in e for e in errs))

    def test_duplicate_key_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = _write_map(Path(td), "dup.admap", BASE_V1 + "duration_s=60\n")
            _, errs = vm.validate_file(p)
            self.assertTrue(any("duplicate key 'duration_s'" in e for e in errs))

    def test_missing_required_key_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            text = "\n".join(ln for ln in BASE_V1.splitlines() if not ln.startswith("dps="))
            p = _write_map(Path(td), "miss.admap", text + "\n")
            _, errs = vm.validate_file(p)
            self.assertTrue(any("missing required key(s): dps" in e for e in errs))

    def test_new_pillars_and_kinds_accepted(self) -> None:
        for pillar in vm.VALID_PILLARS:
            for kind in vm.VALID_KINDS:
                text = (
                    BASE_V2.replace("pillar=DYNAMIC", f"pillar={pillar}")
                    .replace("kind=dynamic_click", f"kind={kind}")
                )
                with tempfile.TemporaryDirectory() as td:
                    p = _write_map(Path(td), "combo.admap", text)
                    _, errs = vm.validate_file(p)
                    self.assertEqual(errs, [], f"{pillar}/{kind} failed: {errs}")

    def test_invalid_v2_enums_rejected(self) -> None:
        cases = [
            ("motion=parabolic", "motion=zigzag", "invalid 'motion'"),
            ("fire_mode=one_tap", "fire_mode=burst", "invalid 'fire_mode'"),
            ("hp_mode=one_tap", "hp_mode=armor", "invalid 'hp_mode'"),
            ("scoring=sqrt_acc", "scoring=combo", "invalid 'scoring'"),
            ("pillar=DYNAMIC", "pillar=SNIPING", "invalid 'pillar'"),
            ("kind=dynamic_click", "kind=duel", "invalid 'kind'"),
        ]
        for old, new, expected in cases:
            with self.subTest(new=new), tempfile.TemporaryDirectory() as td:
                p = _write_map(Path(td), "enum.admap", BASE_V2.replace(old, new))
                _, errs = vm.validate_file(p)
                self.assertTrue(
                    any(expected in e for e in errs),
                    f"expected {expected!r} in {errs}",
                )

    def test_invalid_v2_ranges_and_types_rejected(self) -> None:
        cases = [
            ("hfov_deg=110.0", "hfov_deg=59.9", "out of range"),
            ("hfov_deg=110.0", "hfov_deg=140.1", "out of range"),
            ("ttl_ms=650", "ttl_ms=10001", "out of range"),
            ("ttl_ms=650", "ttl_ms=12.5", "expected integer"),
            ("regen_per_s=25.0", "regen_per_s=-1.0", "out of range"),
            ("regen_per_s=25.0", "regen_per_s=501.0", "out of range"),
            ("gravity_min=14.0", "gravity_min=-0.1", "out of range"),
            ("gravity_max=28.0", "gravity_max=80.1", "out of range"),
            ("micro=1", "micro=2", "out of range"),
            ("micro=1", "micro=1.0", "expected integer"),
        ]
        for old, new, expected in cases:
            with self.subTest(new=new), tempfile.TemporaryDirectory() as td:
                p = _write_map(Path(td), "rng.admap", BASE_V2.replace(old, new))
                _, errs = vm.validate_file(p)
                self.assertTrue(
                    any(expected in e for e in errs),
                    f"expected {expected!r} in {errs}",
                )

    def test_cross_field_gravity_and_speed_order(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad_g = BASE_V2.replace("gravity_min=14.0", "gravity_min=30.0")
            p = _write_map(Path(td), "g.admap", bad_g)
            _, errs = vm.validate_file(p)
            self.assertTrue(any("'gravity_max' (28.0) < 'gravity_min' (30.0)" in e for e in errs))

            bad_s = BASE_V2.replace("speed_min=2.5", "speed_min=6.0")
            p2 = _write_map(Path(td), "s.admap", bad_s)
            _, errs2 = vm.validate_file(p2)
            self.assertTrue(any("'speed_max' (4.5) < 'speed_min' (6.0)" in e for e in errs2))

            bad_sw = BASE_V2.replace("switch_min_s=0.8", "switch_min_s=2.0")
            p3 = _write_map(Path(td), "sw.admap", bad_sw)
            _, errs3 = vm.validate_file(p3)
            self.assertTrue(any("'switch_max_s' (1.6) < 'switch_min_s' (2.0)" in e for e in errs3))

    def test_name_and_description_length_limits(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = _write_map(
                Path(td),
                "len.admap",
                BASE_V1.replace("name=Test V1", f"name={'A' * 33}").replace(
                    "description=Valid v1 test scenario.",
                    f"description={'B' * 35}",
                ),
            )
            _, errs = vm.validate_file(p)
            self.assertTrue(any("'name' length 33 > 32" in e for e in errs))
            self.assertTrue(any("'description' length 35 > 34" in e for e in errs))

    def test_repo_maps_directory_valid(self) -> None:
        rc = vm.main([])
        self.assertEqual(rc, 0)
        maps = sorted((ROOT / "maps").glob("*.admap"))
        self.assertGreaterEqual(len(maps), 21)


if __name__ == "__main__":
    unittest.main()
