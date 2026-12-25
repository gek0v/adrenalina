"""Zero-dependency validator CLI for adrenalina declarative .admap files (v1/v2)."""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path

MAP_HEADER_V1 = "# adrenalina map v1"
MAP_HEADER_V2 = "# adrenalina map v2"
VALID_HEADERS = (MAP_HEADER_V1, MAP_HEADER_V2)

VALID_PILLARS = (
    "CLICKING",
    "DYNAMIC",
    "LINEAR",
    "TRACKING",
    "REACTIVITY",
    "SWITCHING",
    "TACFPS",
)
VALID_KINDS = ("static", "tracking", "switch", "dynamic_click")
VALID_MOTIONS = (
    "static",
    "linear",
    "diagonal",
    "parabolic",
    "strafe_smooth",
    "strafe_instant",
    "arc_3d",
    "peek",
)
VALID_FIRE_MODES = ("one_tap", "auto_hold", "pokeball")
VALID_HP_MODES = ("one_tap", "invincible", "auto_ttk", "auto_regen", "gauntlet")
VALID_SCORINGS = ("raw", "sqrt_acc", "mod_reload", "ticks_pct", "kills_frac")

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")

REQUIRED_KEYS = (
    "id",
    "name",
    "pillar",
    "kind",
    "description",
    "duration_s",
    "target_count",
    "target_radius",
    "target_collision",
    "wall_w",
    "wall_h",
    "speed_min",
    "speed_max",
    "switch_min_s",
    "switch_max_s",
    "dps",
)
OPTIONAL_V2_KEYS = (
    "motion",
    "fire_mode",
    "hp_mode",
    "hfov_deg",
    "ttl_ms",
    "regen_per_s",
    "scoring",
    "gravity_min",
    "gravity_max",
    "micro",
)
REQUIRED_KEY_SET = frozenset(REQUIRED_KEYS)
ALLOWED_KEY_SET = REQUIRED_KEY_SET | frozenset(OPTIONAL_V2_KEYS)

V2_DEFAULTS: dict[str, str] = {
    "motion": "static",
    "fire_mode": "one_tap",
    "hp_mode": "one_tap",
    "hfov_deg": "103.0",
    "ttl_ms": "0",
    "regen_per_s": "0.0",
    "scoring": "raw",
    "gravity_min": "0.0",
    "gravity_max": "0.0",
    "micro": "0",
}


def parse_int(key: str, raw: str, line_no: int) -> tuple[int | None, str | None]:
    try:
        if "." in raw or "e" in raw.lower():
            raise ValueError("not an integer")
        return int(raw), None
    except ValueError:
        return None, f"line {line_no}: '{key}' expected integer, got {raw!r}"


def parse_float(key: str, raw: str, line_no: int) -> tuple[float | None, str | None]:
    try:
        val = float(raw)
    except ValueError:
        return None, f"line {line_no}: '{key}' expected float, got {raw!r}"
    if not math.isfinite(val):
        return None, f"line {line_no}: '{key}' must be finite, got {raw!r}"
    return val, None


def validate_file(path: Path) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    if not path.is_file():
        return {}, [f"file not found: {path}"]
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {}, [f"failed to read UTF-8: {exc}"]

    lines = text.splitlines()
    first_non_empty = next((ln.strip() for ln in lines if ln.strip()), "")
    if first_non_empty not in VALID_HEADERS:
        expected = " or ".join(repr(h) for h in VALID_HEADERS)
        errors.append(
            f"first non-empty line must be {expected}, got {first_non_empty!r}"
        )

    kv: dict[str, str] = {}
    line_nos: dict[str, int] = {}
    for idx, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            errors.append(f"line {idx}: expected 'key=value', got {line!r}")
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key:
            errors.append(f"line {idx}: empty key")
            continue
        if key not in ALLOWED_KEY_SET:
            errors.append(f"line {idx}: unknown key {key!r}")
            continue
        if key in kv:
            errors.append(
                f"line {idx}: duplicate key {key!r} (first on line {line_nos[key]})"
            )
            continue
        kv[key] = val
        line_nos[key] = idx

    missing = [k for k in REQUIRED_KEYS if k not in kv]
    if missing:
        errors.append(f"missing required key(s): {', '.join(missing)}")

    if "id" in kv and not ID_RE.match(kv["id"]):
        errors.append(
            f"line {line_nos['id']}: invalid 'id' {kv['id']!r} "
            "(expected 2..40 chars of [a-z0-9_-], starting with alphanumeric)"
        )
    if "name" in kv:
        if not kv["name"]:
            errors.append(f"line {line_nos['name']}: 'name' must not be empty")
        elif len(kv["name"]) > 32:
            errors.append(
                f"line {line_nos['name']}: 'name' length {len(kv['name'])} > 32"
            )
    if "description" in kv:
        desc = kv["description"]
        if not desc:
            errors.append(
                f"line {line_nos['description']}: 'description' must not be empty"
            )
        elif len(desc) > 34:
            errors.append(
                f"line {line_nos['description']}: 'description' length {len(desc)} > 34 "
                "(cards clip past 34 chars)"
            )

    enum_fields: dict[str, tuple[str, ...]] = {
        "pillar": VALID_PILLARS,
        "kind": VALID_KINDS,
        "motion": VALID_MOTIONS,
        "fire_mode": VALID_FIRE_MODES,
        "hp_mode": VALID_HP_MODES,
        "scoring": VALID_SCORINGS,
    }
    for key, allowed in enum_fields.items():
        if key in kv and kv[key] not in allowed:
            errors.append(
                f"line {line_nos[key]}: invalid '{key}' {kv[key]!r} "
                f"(expected one of {', '.join(allowed)})"
            )

    int_ranges: dict[str, tuple[int, int]] = {
        "duration_s": (10, 300),
        "target_count": (1, 16),
        "target_collision": (0, 1),
        "ttl_ms": (0, 10000),
        "micro": (0, 1),
    }
    for key, (lo, hi) in int_ranges.items():
        if key not in kv:
            continue
        val, err = parse_int(key, kv[key], line_nos[key])
        if err:
            errors.append(err)
        elif val is not None and not (lo <= val <= hi):
            errors.append(
                f"line {line_nos[key]}: '{key}' value {val} out of range [{lo}, {hi}]"
            )

    floats: dict[str, float] = {}
    float_ranges: dict[str, tuple[float, float | None]] = {
        "target_radius": (0.15, 1.50),
        "wall_w": (8.0, 40.0),
        "wall_h": (4.0, 20.0),
        "speed_min": (0.0, None),
        "speed_max": (0.0, None),
        "switch_min_s": (0.0, None),
        "switch_max_s": (0.0, None),
        "dps": (0.0, None),
        "hfov_deg": (60.0, 140.0),
        "regen_per_s": (0.0, 500.0),
        "gravity_min": (0.0, 80.0),
        "gravity_max": (0.0, 80.0),
    }
    for key, (lo, hi) in float_ranges.items():
        if key not in kv:
            continue
        val, err = parse_float(key, kv[key], line_nos[key])
        if err:
            errors.append(err)
            continue
        assert val is not None
        floats[key] = val
        if val < lo or (hi is not None and val > hi):
            bound = f"[{lo}, {hi}]" if hi is not None else f">= {lo}"
            errors.append(
                f"line {line_nos[key]}: '{key}' value {val} out of range {bound}"
            )

    range_pairs = (
        ("speed_min", "speed_max"),
        ("switch_min_s", "switch_max_s"),
        ("gravity_min", "gravity_max"),
    )
    for lo_key, hi_key in range_pairs:
        if lo_key in floats and hi_key in floats and floats[hi_key] < floats[lo_key]:
            errors.append(
                f"line {line_nos[hi_key]}: '{hi_key}' ({floats[hi_key]}) "
                f"< '{lo_key}' ({floats[lo_key]})"
            )

    return kv, errors


def collect_targets(args: list[str], root: Path) -> list[Path]:
    if not args:
        maps_dir = root / "maps"
        return sorted(maps_dir.glob("*.admap")) if maps_dir.is_dir() else []
    targets: list[Path] = []
    for raw in args:
        p = Path(raw)
        if p.is_dir():
            targets.extend(sorted(p.glob("*.admap")))
        else:
            targets.append(p)
    return targets


def detect_version(path: Path) -> str:
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped:
                if stripped == MAP_HEADER_V2:
                    return "v2"
                if stripped == MAP_HEADER_V1:
                    return "v1"
                break
    except (OSError, UnicodeDecodeError):
        pass
    return "?"


def print_summary(rows: list[tuple[Path, dict[str, str], bool]]) -> None:
    header = (
        f"{'ID':<20} {'V':<2} {'PILLAR':<10} {'KIND':<13} {'N':>2} {'RAD':>4} "
        f"{'WALL':>9} {'SPEED':>9} {'DPS':>5} {'DESC':>5}  STATUS"
    )
    print(header)
    print("-" * len(header))
    for path, kv, ok in rows:
        mid = kv.get("id", "?")
        ver = detect_version(path)
        pillar = kv.get("pillar", "?")
        kind = kv.get("kind", "?")
        cnt = kv.get("target_count", "?")
        rad = kv.get("target_radius", "?")
        wall = f"{kv.get('wall_w', '?')}x{kv.get('wall_h', '?')}"
        spd = f"{kv.get('speed_min', '?')}-{kv.get('speed_max', '?')}"
        dps = kv.get("dps", "?")
        dlen = f"{len(kv.get('description', ''))}/34"
        status = "OK" if ok else "FAIL"
        print(
            f"{mid:<20} {ver:<2} {pillar:<10} {kind:<13} {cnt:>2} {rad:>4} "
            f"{wall:>9} {spd:>9} {dps:>5} {dlen:>5}  {status}"
        )


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    root = Path(__file__).resolve().parents[1]
    targets = collect_targets(args, root)
    if not targets:
        print("VALIDATE MAPS FAILED: no .admap files found", file=sys.stderr)
        return 1

    rows: list[tuple[Path, dict[str, str], bool]] = []
    seen_ids: dict[str, Path] = {}
    all_errors: list[tuple[Path, list[str]]] = []

    for path in targets:
        kv, errs = validate_file(path)
        mid = kv.get("id")
        if mid:
            if mid in seen_ids:
                errs.append(f"duplicate id {mid!r} (also in {seen_ids[mid].name})")
            else:
                seen_ids[mid] = path
        rows.append((path, kv, not errs))
        if errs:
            all_errors.append((path, errs))

    print_summary(rows)
    if all_errors:
        print(file=sys.stderr)
        for path, errs in all_errors:
            print(f"ERROR {path}:", file=sys.stderr)
            for err in errs:
                print(f"  - {err}", file=sys.stderr)
        print(
            f"\nVALIDATE MAPS FAILED ({len(all_errors)}/{len(targets)} file(s) invalid)",
            file=sys.stderr,
        )
        return 1

    print(f"\nVALIDATE MAPS OK ({len(targets)} file(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
