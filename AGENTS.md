# AGENTS.md — aim-coach-ml

Short router for this repository (`pstack`). Keep this file `<= 60` lines and `<= 4,500` bytes.

## Project Scope
- Local-first FPS aim trainer with high-frequency raw mouse telemetry, kinematic defect diagnosis, adaptive ML curriculum, and exact `cm/360` cross-game sensitivity conversion.
- Current phase: **Pre-build Deep Research** (engine selection pending user decision).

## Key Documents
- Overview & roadmap: `docs/research/00-overview-and-roadmap.md`
- Engine & input latency: `docs/research/01-platform-and-engine.md`
- Telemetry & ML coaching: `docs/research/02-telemetry-and-ml.md`
- Sensitivity & `cm/360` math: `docs/research/03-sensitivity-and-cm360.md`
- Decision audit trail: `agents/decisions.tsv`

## Verification Gates
- Fast gate (changed files): `powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope changed`
- Full gate (CI & before closing a task): `powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope full`
- Static verifier alone: `python scripts/static_verify.py`
- Static verifier tests: `python -m unittest discover -s tests -p "test_*.py" -v`
- Git hook setup: `git config core.hooksPath .githooks`

## Invariants & Hard Constraints
- Every new source/doc file must stay `<= 600` LOC (split cleanly before exceeding).
- Zero secrets or `.env` files committed.
- Never alter sensitivity constants in docs/presets without verifying `cm/360 = 914.4 / (DPI * sens * yaw)` against a known game reference value.
- All timestamps for raw input telemetry must come from a monotonic high-resolution clock (`QPC` on Windows, `performance.now()` only as web fallback).
- Record architectural decisions and defect-to-rule guards in `agents/decisions.tsv`.

## Ownership Lanes (Future Fan-Out)
- `engine/` — Windowing, raw input capture, renderer, fixed-latency loop.
- `telemetry/` — Binary event ring buffer, session serialization, kinematic feature extraction.
- `ml/` — Offline training, ONNX export, defect classifier, adaptive curriculum scheduler.
- `sensitivity/` — `cm/360`, yaw/pitch game database, FOV/MDM scaling, DPI calibration.
- `docs/` — Technical specifications, research briefs, and user guides.
