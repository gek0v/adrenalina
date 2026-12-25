<p align="center">
  <img src="assets/banner.png" alt="adrenalina — Windows FPS Aim Trainer in Blood 0.0.22" width="100%" />
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-42f0a0?style=flat-square" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-38d6ff?style=flat-square" alt="Windows 10/11" />
  <img src="https://img.shields.io/badge/lang-Blood%200.0.22-ff6b5c?style=flat-square" alt="Blood 0.0.22" />
  <img src="https://img.shields.io/badge/ML-Python%20stdlib-ffbd38?style=flat-square" alt="Python stdlib ML" />
  <img src="https://img.shields.io/badge/status-Phase%205%20%28v0.1.0%29-c27aff?style=flat-square" alt="Phase 5 v0.1.0" />
</p>

<p align="center">
  <strong>English</strong> · <a href="README.es.md">Español</a> · <a href="BRAND.md">Brand Kit</a> · <a href="docs/MAP_FORMAT.md">.admap Spec</a> · <a href="CONTRIBUTING.md">Contributing</a>
</p>

---

**adrenalina** is an open-source, **local-first Windows FPS aim trainer** written from scratch in **[Blood](https://github.com/blood-lang/blood) `0.0.22`** with a thin Win32 / D3D11 C shim.

No garbage collector. No browser bloat. No accounts, no cloud telemetry, no ads, and no kernel drivers. Just raw `1000–8000 Hz` mouse telemetry timestamped with `QPC`, crisp pixel-art UI, exact cross-game `cm/360` conversion, kinematic defect diagnosis (`SPARC` / `LDLJ`), and an offline adaptive ML coach.

<p align="center">
  <img src="assets/demo.gif" alt="adrenalina live smooth autopilot gameplay" width="760" />
  <br />
  <sub>Full 1280×720 60 FPS tour: <a href="assets/demo.mp4">assets/demo.mp4</a> · Recorded natively with <code>adrenalina.exe --demo-mute</code></sub>
</p>

---

## Why adrenalina?

- **Raw, low-latency engine:** Native D3D11 flip-model swapchain (`ALLOW_TEARING`), pre-input low-latency FPS capper, borderless fullscreen, and batched Win32 `GetRawInputBuffer` with monotonic `QueryPerformanceCounter` timestamps.
- **Exact sensitivity & FOV math:** Universal formula `cm/360 = 914.4 / (DPI * sens * yaw)` across **Valorant, CS2, Apex Legends, Overwatch 2, Call of Duty, Rainbow Six Siege, and Fortnite**, plus HFOV/VFOV conversion and Monitor Distance Matching (`MDM`).
- **Four canonical training pillars:** `1w6ts` (Static Clicking), `Smoothbot` (Smooth Tracking), `Reactive Strafes` (Reactive Tracking), and `PatTS` (Target Switching) with `EASY` / `MED` / `HARD` difficulty presets.
- **Scientific kinematics & `.adraw` telemetry:** Zero-allocation binary recorder (`ADR1`, 10 MB ring/buffer + `sessions.csv`) capturing raw counts, camera angles, target angles, and button flags, paired with **SPARC**, **LDLJ**, overshoot/undershoot, tracking RMSE/lag bias, and Q4-vs-Q1 fatigue drift.
- **Offline adaptive ML coach (`ml/`):** Pure Python 3 standard library pipeline combining per-pillar **Glicko-2-lite** ratings and a **UCB1 contextual bandit** — zero mandatory third-party packages and zero network calls.
- **Declarative `.admap` community scenarios:** Plain UTF-8 `key=value` maps under `maps/`, validated offline with `scripts/validate_maps.py` or `--validate-map`.
- **Crisp procedural audio & pixel-art UI:** Lock-free `waveOut` PCM hit/kill SFX, toggleable electronic music loop (`120–200 BPM`), and a pixel-snapped `8x8` bitmap font UI with customizable themes, target colors, UI accents, and crosshairs.

---

## Screenshots

| Scenarios | Sensitivity & FOV |
| :---: | :---: |
| ![Scenarios tab](assets/screenshots/02-scenarios.png) | ![Sensitivity and FOV tab](assets/screenshots/03-sens-fov.png) |

| Visuals & Crosshair | Session History |
| :---: | :---: |
| ![Visuals tab](assets/screenshots/04-visuals.png) | ![History tab](assets/screenshots/05-history.png) |

---

## Quickstart

### Prerequisites
- **Windows 10/11** (64-bit) with a Direct3D 11-capable GPU
- **[Blood `0.0.22`](https://github.com/blood-lang/blood)** CLI (`blood`) on `PATH`
- **Python 3.12+** (stdlib only — no `pip install` required)

### Build & Run

```powershell
# Clone the repository
git clone https://github.com/gek0v/adrenalina.git
cd adrenalina

# Enable repository pre-commit checks
git config core.hooksPath .githooks

# Run the full verification gate (static checks + tests + build)
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope full

# Launch adrenalina
.\build\adrenalina.exe
```

### CLI Flags

| Flag | Description |
| --- | --- |
| *(none)* | Launch straight into the active scenario (`READY` screen) |
| `--menu` | Open on the `SENS & FOV` tab |
| `--tab-visuals` | Open on the `VISUALS` tab |
| `--tab-debug` | Open on the `SYSTEM` diagnostics tab |
| `--tab-scenarios` | Open on the `SCENARIOS` tab |
| `--tab-history` | Open on the `HISTORY` tab |
| `--validate-map <path>` | Validate a declarative `.admap` v1 file from the CLI |
| `--demo` / `--demo-mute` | Run native smooth minimum-jerk autopilot showcase across all 4 scenarios |
| `--cli` | Print sensitivity/kinematics smoke-check banner to stdout |

### Controls

| Key / Input | Action |
| --- | --- |
| `Space` / `LMB` | Start round (`3-2-1` countdown) / shoot or hold to track |
| `ESC` | Open / close settings menu |
| `R` | Restart active round |
| `F1` | Toggle FPS / frametime / polling-rate HUD overlay |
| `F2` | Save config (`adrenalina_config.cfg`) |
| `F3` | Cycle active scenario |
| `F11` | Toggle borderless fullscreen |

---

## Offline ML Coach (`ml/`)

Analyze your locally recorded sessions (`.adraw` + `sessions.csv` in `data/sessions/`) without touching the frame loop:

```powershell
# Human-readable recommendation
python ml/coach_ml.py --sessions data/sessions

# Structured JSON output
python ml/coach_ml.py --sessions data/sessions --json

# Run ML pipeline unit tests
python -m unittest discover -s tests -p "test_ml_pipeline.py" -v
```

See [ml/README.md](ml/README.md) for the exact binary `.adraw` v1 (`ADR1`) specification.

---

## Custom Scenarios (`.admap`)

Community scenarios are plain UTF-8 `key=value` files stored under `maps/`. Starter maps include `1w6ts_micro.admap`, `smooth_wide.admap`, `reactive_fast.admap`, and `patts_cluster.admap`.

```powershell
python scripts/validate_maps.py maps/1w6ts_micro.admap
.\build\adrenalina.exe --validate-map maps/1w6ts_micro.admap
```

Read the full specification and angular-size formulas in [docs/MAP_FORMAT.md](docs/MAP_FORMAT.md).

---

## Architecture

```mermaid
flowchart LR
    M["Mouse 1k-8kHz"] --> RAW["Win32 Shim (GetRawInputBuffer + QPC)"]
    RAW --> SIM["Blood 0.0.22 Core + D3D11 Flip-Model"]
    MAPS["maps/*.admap + validate_maps.py"] --> SIM
    SENS["cm/360 + FOV + MDM"] --> SIM
    SIM --> LOG[".adraw (ADR1) + sessions.csv"]
    LOG --> FEAT["ml/features.py (SPARC, LDLJ, Lag, Fatigue)"]
    FEAT --> COACH["ml/coach_ml.py (Glicko-2-lite + UCB1)"]
```

| Directory | Purpose |
| --- | --- |
| `src/` | Pure Blood core: `sensitivity`, `kinematics`, `kinematics_adv`, scenarios, config, history, UI |
| `ffi/` | Thin Win32 C shim: `win32_host.c`, `win32_pacing.c`, `d3d11_render.c`, `win32_audio.c`, `win32_music.c`, `win32_telemetry.c` |
| `ml/` | Pure Python stdlib telemetry reader, kinematic feature extractor, and Tier 1–2 coach |
| `maps/` | Declarative `.admap` v1 scenarios |
| `docs/` | Map specification and deep research briefs (`00`–`08`) |
| `assets/` | Pixel-art brand kit, SVG/PNG/ICO icons, banner, screenshots, and preview GIF |
| `scripts/` | `static_verify.py`, `validate_maps.py`, and `verify.ps1` |
| `tests/` | Python unit test suite |

---

## Roadmap

- **Phases 0–5 (Done):** Math core, Win32/D3D11 flip-model engine, 4 canonical scenarios, `.adraw` v1 telemetry, `waveOut` PCM audio + BPM loop, `SPARC`/`LDLJ`, offline ML Tier 1–2 coach, `HISTORY` tab, and `.admap` v1 format.
- **Phase 6 (`RESULTS+` & Raw Data View):** 8-octant × 3-distance breakdown, 2D error heatmap, edge-tracking ratio, *click-while-moving*, effective DPS/TTK, strict `context_key` comparisons, and per-trial CSV export.
- **Phase 7 (In-App Coach & `.admap` Generator):** Native `COACH` panel, 4–5 min cold-start calibration, and deterministic micro-drill generation targeting detected weaknesses.
- **Phase 8 (Empirical Sensitivity Finder & Progression):** Physical DPI calibrator, passive rolling-window + optional A/B sweep, temporary training sensitivity, MDM ADS scaling, and `RD`-gated agnostic progression (`Peak` / `Avg` / `Versatility`).
- **Phase 9 (Sequential ML & Ghost Replay):** Compact `1D-CNN` / `TCN` / `GRU` models exported to quantized local ONNX plus 2D/3D trajectory replay.

See [docs/research/00-overview-and-roadmap.md](docs/research/00-overview-and-roadmap.md) and [docs/research/08-aimlabs-plus-and-kovaaks-gap-analysis.md](docs/research/08-aimlabs-plus-and-kovaaks-gap-analysis.md) for full details.

---

## Documentation & Community

- [BRAND.md](BRAND.md) — Pixel-art logo, color palette, typography, and asset guide
- [CONTRIBUTING.md](CONTRIBUTING.md) — Development workflow, verification gates, and `.admap` submission rules
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — Contributor Covenant v2.1
- [SECURITY.md](SECURITY.md) — Local-first security principles and vulnerability reporting
- [CHANGELOG.md](CHANGELOG.md) — Milestone history
- [agents/decisions.tsv](agents/decisions.tsv) — Architectural decision log
- Research briefs (`00`–`08`, Spanish): [00 Overview](docs/research/00-overview-and-roadmap.md) · [01 Engine](docs/research/01-platform-and-engine.md) · [02 Telemetry & ML](docs/research/02-telemetry-and-ml.md) · [03 Sensitivity](docs/research/03-sensitivity-and-cm360.md) · [04 Blood Windows](docs/research/04-blood-windows-architecture.md) · [05a Clicking/Tracking](docs/research/05a-canonical-aim-scenarios-clicking-tracking.md) · [05b Switching/Movement](docs/research/05b-canonical-aim-scenarios-switching-movement.md) · [06 Communities](docs/research/06-aim-communities-and-routines.md) · [07 Science](docs/research/07-aim-theory-and-science.md) · [08 Gap Analysis](docs/research/08-aimlabs-plus-and-kovaaks-gap-analysis.md)

---

## License

Released under the **[MIT License](LICENSE)** — free to use, modify, study, and share with the world.
