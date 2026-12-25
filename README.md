# aim-coach-ml

AI-driven FPS aim trainer focused on high-frequency raw mouse telemetry, kinematic defect diagnosis, adaptive curriculum learning, and exact cross-game `cm/360` sensitivity matching.

> Status: **Pre-build Deep Research & Architecture** (nombre provisional del proyecto).

## Documentation

- [AGENTS.md](AGENTS.md) — Repo router, gates, and conventions (`pstack`).
- [Research Overview & Roadmap](docs/research/00-overview-and-roadmap.md) — Synthesis, recommendation, MVP phases, and open decisions.
- [01 — Platform, Engine & Input Latency](docs/research/01-platform-and-engine.md) — Web vs Unity vs Unreal vs Godot 4 vs Custom Rust (`SDL3` + `wgpu` + Win32 Raw Input).
- [02 — Telemetry, Kinematics & ML Coaching](docs/research/02-telemetry-and-ml.md) — Recording schema, SPARC/jerk/submovements, Voltaic taxonomy, and tiered ML curriculum.
- [03 — Sensitivity & cm/360 Conversion Math](docs/research/03-sensitivity-and-cm360.md) — Exact formulas, verified yaw constants, MDM/focal-length ADS scaling, and preset schema.
- [decisions.tsv](agents/decisions.tsv) — Architecture and rule audit trail.

## Verification

```powershell
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope full
```
