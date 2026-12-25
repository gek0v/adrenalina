# Changelog

All notable changes to **adrenalina** are documented in this file.
This project follows a phase-based milestone roadmap documented in [docs/research/00-overview-and-roadmap.md](docs/research/00-overview-and-roadmap.md).

## [Unreleased]

### Added
- **Brand identity & pixel-art asset kit:** Shaded cyan target sphere pierced by a coral-red adrenaline syringe (`assets/icon.svg`, `assets/logo-emblem.svg`, `assets/logo-*.png`, `assets/icon-badge-*.png`, `assets/adrenalina.ico`, `assets/banner.png`) and [BRAND.md](BRAND.md).
- **Open-source community governance:** `LICENSE` (MIT), `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, GitHub issue/PR templates, and bilingual `README.md` / `README.es.md`.
- **Windowed screenshots & animated preview:** Real captures in `assets/screenshots/` and `assets/preview.gif`.
- **Aimlabs+ & KovaaK's gap analysis:** Roadmap extended through Phases 6–9 in [docs/research/08-aimlabs-plus-and-kovaaks-gap-analysis.md](docs/research/08-aimlabs-plus-and-kovaaks-gap-analysis.md).

## [0.1.0] — Phase 5 (2026-12-25)

### Added
- **`HISTORY` tab:** Filterable session history (`ALL`, `1w6ts`, `SMOOTH`, `REACT`, `PATTS`), KPI cards (`RUNS`, `BEST`, `AVERAGE`, `LAST VS PREV`), 12-run score bar chart, and recent-match table.
- **Procedural electronic music BPM selector:** Selectable `120–200 BPM` loop alongside deeper hit/kill `waveOut` PCM sound effects.
- **Declarative `.admap` v1 scenario format:** Plain UTF-8 `key=value` maps under `maps/` with [docs/MAP_FORMAT.md](docs/MAP_FORMAT.md), `scripts/validate_maps.py`, and `--validate-map` CLI support.
- **Polish & UX:** `3-2-1` countdown, hidden targets pre-start, crosshair shown only during active play, Alt-Tab hang fix, and automatic camera unlock on round finish.

## Phase 4 — Audio, SPARC/LDLJ & ML Coach Tier 1–2

### Added
- Lock-free `waveOut` PCM audio (`ffi/win32_audio.c`, `ffi/win32_music.c`).
- Advanced smoothness metrics (`SPARC`, `LDLJ`, submovements) in Blood (`src/kinematics_adv.blood`).
- Pure Python stdlib offline ML pipeline (`ml/adraw_reader.py`, `ml/features.py`, `ml/coach_ml.py`) with Glicko-2-lite ratings and UCB1 contextual bandit recommendations.
- Sub-50 µs batched `dt` spike guard in `ml/features.py`.

## Phase 3 — Core Scenarios & Binary Telemetry

### Added
- Four canonical scenarios: `1w6ts` (Static Clicking), `Smoothbot` (Smooth Tracking), `Reactive Strafes` (Reactive Tracking), and `PatTS` (Target Switching).
- `SCENARIOS` tab, difficulty selector (`EASY` / `MED` / `HARD`), and Level 0 deterministic coach tips.
- Zero-allocation binary `.adraw` v1 (`ADR1`) telemetry recorder (`ffi/win32_telemetry.c`) + `sessions.csv` summary log.

## Phase 2 — Native Win32/D3D11 Host & Static Clicking

### Added
- Thin C shim (`ffi/win32_host.c`, `ffi/d3d11_render.c`, `ffi/win32_pacing.c`) using `GetRawInputBuffer`, `QPC`, D3D11 flip-model swapchain (`ALLOW_TEARING`), borderless fullscreen, and pre-input low-latency FPS capper.
- Interactive in-game settings menu (`SENS & FOV`, `VISUALS`, `SYSTEM`) with pixel-snapped `8x8` bitmap font (`ffi/ui_font.h`).

## Phase 1 & Phase 0 — Foundation & Research

### Added
- Exact cross-game `cm/360`, MDM, and DPI calibration math (`src/sensitivity.blood`).
- Core flick/tracking kinematics (`src/kinematics.blood`).
- Deep research briefs `00`–`07` under `docs/research/` and `pstack` static verification scaffold.
