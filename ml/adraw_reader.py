"""Pure-stdlib reader/writer for adrenalina `.adraw` binary telemetry and `sessions.csv`."""

from __future__ import annotations

import csv
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

ADRAW_MAGIC = b"ADR1"
ADRAW_VERSION = 1

# Confirmed by _Static_assert in ffi/win32_telemetry.c:
# AdRawHeader == 64 bytes, AdTelemSample == 40 bytes (little-endian).
HEADER_STRUCT = struct.Struct("<4sIIIii4fiiiifI")
SAMPLE_STRUCT = struct.Struct("<Qii4fI4x")

if HEADER_STRUCT.size != 64:
    raise RuntimeError(f"Expected 64-byte AdRawHeader struct, got {HEADER_STRUCT.size}")
if SAMPLE_STRUCT.size != 40:
    raise RuntimeError(f"Expected 40-byte AdTelemSample struct, got {SAMPLE_STRUCT.size}")

FLAG_LMB_DOWN = 1 << 0
FLAG_SHOT_EVENT = 1 << 1
FLAG_ON_TARGET = 1 << 2
FLAG_SWITCH_FLIP = 1 << 3

SCENARIO_NAMES: dict[int, str] = {
    0: "1w6ts",
    1: "Smoothbot",
    2: "Reactive",
    3: "PatTS",
}

SCENARIO_PILLARS: dict[int, str] = {
    0: "static",
    1: "smooth",
    2: "reactive",
    3: "switching",
}

CSV_COLUMNS: tuple[str, ...] = (
    "timestamp",
    "file",
    "scenario_idx",
    "game_idx",
    "dpi",
    "sens",
    "cm360",
    "vfov",
    "duration_s",
    "score",
    "hits",
    "misses",
    "acc_or_tot",
    "rmse_or_over",
    "avg_ttk_ms",
    "kpm",
    "samples",
    "overflows",
)


@dataclass(frozen=True)
class AdRawHeader:
    magic: bytes
    version: int
    count: int
    overflows: int
    scenario_idx: int
    game_idx: int
    dpi: float
    sens: float
    cm_per_360: float
    vfov_deg: float
    duration_s: int
    score: int
    hits: int
    misses: int
    acc_or_tot_pct: float
    reserved: int = 0


@dataclass(frozen=True)
class AdTelemSample:
    t_ns: int
    dx: int
    dy: int
    cam_yaw: float
    cam_pitch: float
    tgt_yaw: float
    tgt_pitch: float
    flags: int

    @property
    def lmb_down(self) -> bool:
        return bool(self.flags & FLAG_LMB_DOWN)

    @property
    def shot_event(self) -> bool:
        return bool(self.flags & FLAG_SHOT_EVENT)

    @property
    def on_target(self) -> bool:
        return bool(self.flags & FLAG_ON_TARGET)

    @property
    def switch_flip(self) -> bool:
        return bool(self.flags & FLAG_SWITCH_FLIP)


@dataclass(frozen=True)
class SessionCsvRow:
    timestamp: str
    file: str
    scenario_idx: int
    game_idx: int
    dpi: float
    sens: float
    cm360: float
    vfov: float
    duration_s: int
    score: int
    hits: int
    misses: int
    acc_or_tot: float
    rmse_or_over: float
    avg_ttk_ms: float
    kpm: float
    samples: int
    overflows: int
    difficulty: int = 1
    map_id: str = ""
    scoring: str = ""


@dataclass(frozen=True)
class AdRawSession:
    path: Path
    header: AdRawHeader
    samples: list[AdTelemSample]
    csv_row: SessionCsvRow | None = None


def read_adraw(path: str | Path) -> AdRawSession:
    """Read and strictly validate an `.adraw` v1 binary telemetry file."""
    file_path = Path(path)
    data = file_path.read_bytes()
    if len(data) < HEADER_STRUCT.size:
        raise ValueError(
            f"Truncated .adraw header in {file_path}: {len(data)} < {HEADER_STRUCT.size} bytes"
        )

    header = AdRawHeader(*HEADER_STRUCT.unpack_from(data, 0))
    if header.magic != ADRAW_MAGIC:
        raise ValueError(f"Invalid .adraw magic in {file_path}: {header.magic!r} != {ADRAW_MAGIC!r}")
    if header.version != ADRAW_VERSION:
        raise ValueError(
            f"Unsupported .adraw version in {file_path}: {header.version} != {ADRAW_VERSION}"
        )

    payload_size = len(data) - HEADER_STRUCT.size
    expected_size = header.count * SAMPLE_STRUCT.size
    if payload_size < expected_size:
        raise ValueError(
            f"Truncated .adraw payload in {file_path}: expected {expected_size} bytes "
            f"for {header.count} samples, got {payload_size}"
        )
    if payload_size != expected_size:
        raise ValueError(
            f"Unexpected trailing bytes in {file_path}: expected {expected_size} bytes "
            f"for {header.count} samples, got {payload_size}"
        )

    samples = [
        AdTelemSample(*row)
        for row in SAMPLE_STRUCT.iter_unpack(memoryview(data)[HEADER_STRUCT.size :])
    ]
    return AdRawSession(path=file_path, header=header, samples=samples)


def write_adraw(
    path: str | Path,
    header: AdRawHeader,
    samples: Sequence[AdTelemSample],
) -> Path:
    """Write an `.adraw` v1 binary telemetry file (sets count to len(samples))."""
    if header.magic != ADRAW_MAGIC:
        raise ValueError(f"Header magic must be {ADRAW_MAGIC!r}, got {header.magic!r}")
    if header.version != ADRAW_VERSION:
        raise ValueError(f"Header version must be {ADRAW_VERSION}, got {header.version}")

    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    packed_header = HEADER_STRUCT.pack(
        header.magic,
        header.version,
        len(samples),
        header.overflows,
        header.scenario_idx,
        header.game_idx,
        header.dpi,
        header.sens,
        header.cm_per_360,
        header.vfov_deg,
        header.duration_s,
        header.score,
        header.hits,
        header.misses,
        header.acc_or_tot_pct,
        header.reserved,
    )

    chunks = [packed_header]
    for sample in samples:
        chunks.append(
            SAMPLE_STRUCT.pack(
                sample.t_ns,
                sample.dx,
                sample.dy,
                sample.cam_yaw,
                sample.cam_pitch,
                sample.tgt_yaw,
                sample.tgt_pitch,
                sample.flags,
            )
        )
    out_path.write_bytes(b"".join(chunks))
    return out_path


def _parse_csv_row(raw: dict[str, str]) -> SessionCsvRow:
    return SessionCsvRow(
        timestamp=raw["timestamp"].strip(),
        file=raw["file"].strip(),
        scenario_idx=int(raw["scenario_idx"]),
        game_idx=int(raw["game_idx"]),
        dpi=float(raw["dpi"]),
        sens=float(raw["sens"]),
        cm360=float(raw["cm360"]),
        vfov=float(raw["vfov"]),
        duration_s=int(raw["duration_s"]),
        score=int(raw["score"]),
        hits=int(raw["hits"]),
        misses=int(raw["misses"]),
        acc_or_tot=float(raw["acc_or_tot"]),
        rmse_or_over=float(raw["rmse_or_over"]),
        avg_ttk_ms=float(raw["avg_ttk_ms"]),
        kpm=float(raw["kpm"]),
        samples=int(raw["samples"]),
        overflows=int(raw["overflows"]),
        difficulty=int(raw["difficulty"]) if (raw.get("difficulty") or "").strip() else 1,
        map_id=(raw.get("map_id") or "").strip(),
        scoring=(raw.get("scoring") or "").strip(),
    )


def read_sessions_csv(path: str | Path) -> list[SessionCsvRow]:
    """Parse `sessions.csv`, returning an empty list if the file is absent."""
    csv_path = Path(path)
    if not csv_path.exists():
        return []

    rows: list[SessionCsvRow] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            return []
        missing = [col for col in CSV_COLUMNS if col not in reader.fieldnames]
        if missing:
            raise ValueError(f"Missing columns in {csv_path}: {', '.join(missing)}")
        for raw in reader:
            if not raw or not (raw.get("file") or "").strip():
                continue
            rows.append(_parse_csv_row(raw))
    return rows


def load_sessions_dir(
    sessions_dir: str | Path,
    *,
    require_adraw: bool = False,
) -> list[tuple[SessionCsvRow, AdRawSession | None]]:
    """Pair `sessions.csv` rows with their `.adraw` telemetry files when present."""
    base = Path(sessions_dir)
    rows = read_sessions_csv(base / "sessions.csv")
    paired: list[tuple[SessionCsvRow, AdRawSession | None]] = []
    for row in rows:
        adraw_path = base / Path(row.file).name
        if not adraw_path.exists():
            if require_adraw:
                raise FileNotFoundError(f"Missing .adraw file referenced by CSV: {adraw_path}")
            paired.append((row, None))
            continue
        raw_session = read_adraw(adraw_path)
        paired.append(
            (
                row,
                AdRawSession(
                    path=raw_session.path,
                    header=raw_session.header,
                    samples=raw_session.samples,
                    csv_row=row,
                ),
            )
        )
    return paired
