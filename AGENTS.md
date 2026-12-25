# AGENTS.md — adrenalina

Short router for this repository (`pstack` + `Blood 0.0.22`). Keep `<= 60` lines and `<= 4,500` bytes.

## Project Scope
- **Windows-only** FPS aim trainer built from scratch in **Blood** (`adrenalina`).
- High-frequency raw mouse telemetry (1k-8kHz), kinematic defect diagnosis, adaptive ML curriculum, and exact `cm/360` cross-game sensitivity conversion.
- Current phase: **Phases 0–9 Complete (`v0.1.0`) — 4 scenarios + `waveOut` PCM/BPM audio + SPARC/LDLJ + `.adraw`/`.admap` + `HISTORY` + `RESULTS+` + `COACH` + `SENS TOOLS` (DPI/MDM/A-B/Temp) + Ghost Replay + Python ML suite (`ml/`)**.

## Key Documents
- Overview & roadmap: `docs/research/00-overview-and-roadmap.md`
- Engine & input latency: `docs/research/01-platform-and-engine.md`
- Telemetry & ML coaching: `docs/research/02-telemetry-and-ml.md`
- Sensitivity & `cm/360` math: `docs/research/03-sensitivity-and-cm360.md`
- Blood Windows architecture: `docs/research/04-blood-windows-architecture.md`
- Decision audit trail: `agents/decisions.tsv`

## Verification Gates
- Fast gate: `powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope changed`
- Full gate: `powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope full`
- Blood inner loop: `blood test`
- Blood finish gate: `blood check`, `blood lint`, `blood build adrenalina.main -o build/adrenalina.exe`
- Git hook setup: `git config core.hooksPath .githooks`

## Invariants & Hard Constraints
- Every new source/doc file must stay `<= 600` LOC.
- Zero secrets or `.env` files committed.
- Never alter game yaw constants without matching unit tests against `cm/360 = 914.4 / (DPI * sens * yaw)`.
- All raw input timestamps must use a monotonic high-res clock (`QPC` on Windows).
- Record architectural decisions and defect-to-rule guards in `agents/decisions.tsv`.
- Use Blood `v0.0.22` syntax (`pub`/`priv`, `//` comments only, no trailing `;`, sibling `*_tests.blood`).

## Ownership Lanes
- `src/` — Blood core (`sensitivity`, `kinematics`, `kinematics_adv`, scenarios, `main`).
- `ffi/` — Thin Win32 C shim (`GetRawInputBuffer`, `QPC`, D3D11 flip-model, `win32_audio`, `win32_telemetry`).
- `ml/` — Offline Python stdlib ML pipeline (`adraw_reader`, `features`, `coach_ml`).
- `docs/` — Technical specs & research briefs.
