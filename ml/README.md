# adrenalina Offline ML Pipeline (`ml/`)

Pure Python 3 stdlib pipeline (zero mandatory third-party dependencies) for reading raw `.adraw` telemetry, extracting kinematic features, and generating Tier 1–2 adaptive drill recommendations.

## Modules

- `ml/adraw_reader.py` — Binary `.adraw` v1 reader/writer (`ADR1`) and `sessions.csv` parser/pairing helpers.
- `ml/features.py` — Kinematic and smoothness feature extractor (`SPARC`, `log dimensionless jerk`, signed overshoot/undershoot ratio, tracking ToT/RMSE/lag bias, reactive latency, Q4-vs-Q1 fatigue drift).
- `ml/coach_ml.py` — Tier 1–2 local curriculum engine combining per-pillar **Glicko-2-lite** ratings with a **UCB1 contextual bandit** and defect-driven drill focus.

## Binary `.adraw` v1 Layout (Little-Endian)

Verified against `_Static_assert` in `ffi/win32_telemetry.c`.

### Header (`64` bytes — `<4sIIIii4fiiiifI`)

| Offset | Field | Type | Notes |
| ---: | :--- | :--- | :--- |
| 0 | `magic` | `char[4]` | `b"ADR1"` |
| 4 | `version` | `u32` | `1` |
| 8 | `count` | `u32` | Number of samples following header |
| 12 | `overflows` | `u32` | Dropped sample counter |
| 16 | `scenario_idx` | `i32` | `0=1w6ts`, `1=Smoothbot`, `2=Reactive`, `3=PatTS` |
| 20 | `game_idx` | `i32` | Game preset index |
| 24 | `dpi` | `f32` | Configured DPI |
| 28 | `sens` | `f32` | In-game sensitivity |
| 32 | `cm_per_360` | `f32` | `914.4 / (DPI * sens * yaw)` |
| 36 | `vfov_deg` | `f32` | Vertical FOV (deg) |
| 40 | `duration_s` | `i32` | Scenario duration |
| 44 | `score` | `i32` | Final score |
| 48 | `hits` | `i32` | Hits |
| 52 | `misses` | `i32` | Misses |
| 56 | `acc_or_tot_pct` | `f32` | Accuracy % or Time-on-Target % |
| 60 | `reserved` | `u32` | Reserved (`0`) |

### Sample (`40` bytes — `<Qii4fI4x`)

| Offset | Field | Type | Notes |
| ---: | :--- | :--- | :--- |
| 0 | `t_ns` | `u64` | Monotonic QPC timestamp (ns) |
| 8 | `dx`, `dy` | `i32[2]` | Raw mouse delta counts |
| 16 | `cam_yaw`, `cam_pitch` | `f32[2]` | Camera angles (deg) |
| 24 | `tgt_yaw`, `tgt_pitch` | `f32[2]` | Target angles (deg) |
| 32 | `flags` | `u32` | `bit0=LMB`, `bit1=shot/kill`, `bit2=on_target`, `bit3=switch/flip` |
| 36 | `_pad` | `4 bytes` | Struct tail padding |

## Extracted Features (`ml/features.py`)

- Angular speed profile (`deg/s`) with safe `dt <= 0` skipping and uniform resampling (`250 Hz` default).
- **SPARC** (Balasubramanian et al., 2015, pure-Python radix-2 FFT, `fc=10 Hz`, `amp_th=0.05`).
- **Log dimensionless jerk (LDLJ)** from uniform speed profile.
- **Flick metrics** (`bit1`/`bit3` segmented): signed error ratio, peak overshoot ratio, overshoot/undershoot rates, path efficiency.
- **Tracking metrics**: time-on-target %, angular RMSE (deg), signed lag bias (deg along target velocity), reactive switch latency (ms).
- **Fatigue trend**: Q4 vs Q1 drift for RMSE, speed, and ToT %.

## CLI Usage

```powershell
# Human-readable recommendation (handles missing/empty data/sessions cleanly)
python ml/coach_ml.py --sessions data/sessions

# Structured JSON output
python ml/coach_ml.py --sessions data/sessions --json

# Run unit test suite
python -m unittest discover -s tests -p "test_ml_pipeline.py" -v
```

## Upgrade Path & Tier 3–4 Roadmap

- **Optional acceleration:** Swap `ml/adraw_reader.py` / `ml/features.py` internals to NumPy/Polars once session history grows beyond tens of thousands of rounds, keeping the same public dataclasses and JSON schema.
- **Tier 3 (Sequence models):** Train compact `1D-CNN` / `TCN` models in PyTorch over raw `[dx, dy, dt, err_yaw, err_pitch, tgt_vel, flags]` windows for micro-pattern clustering and early fatigue detection.
- **Tier 4 (Local deployment):** Export trained models to **ONNX** for zero-network, between-round local inference (no runtime ML dependency inside the hot rendering/input loop).
