# Contributing to adrenalina

Thank you for helping make **adrenalina** faster, sharper, and more accurate for every FPS player! Everything in this repository is open source under the [MIT License](LICENSE).

## Ways to Contribute

- **Bug reports & reproducible frame/input issues** — open an issue using the Bug Report template.
- **Community `.admap` scenarios** — submit balanced drills under `maps/` validated with `scripts/validate_maps.py`.
- **Core engine & kinematics** — improve Blood `0.0.22` modules under `src/` or the thin Win32/D3D11 shim under `ffi/`.
- **Offline ML & telemetry analysis** — improve feature extraction (`SPARC`, `LDLJ`, octants, fatigue) or coaching logic under `ml/`.
- **Documentation & translations** — refine specs in `docs/` or help keep `README.md` / `README.es.md` accurate.

## Local Development Setup

### Prerequisites
- **Windows 10/11** (native runtime & D3D11 flip-model target).
- **Blood `0.0.22`** compiler/CLI (`blood`) on `PATH`.
- **Python 3.12+** (stdlib only — no mandatory third-party packages).
- **Git** with the repository pre-commit hook enabled:

```powershell
git config core.hooksPath .githooks
```

### Repository Layout

| Path | Ownership |
| --- | --- |
| `src/` | Blood core (`sensitivity`, `kinematics`, `kinematics_adv`, scenarios, UI, `main`) |
| `ffi/` | Thin Win32 C shim (`GetRawInputBuffer`, `QPC`, D3D11 flip-model, `waveOut` audio, `.adraw` telemetry) |
| `ml/` | Offline Python stdlib pipeline (`adraw_reader`, `features`, `coach_ml`) |
| `maps/` | Declarative `.admap` v1 scenarios (see [docs/MAP_FORMAT.md](docs/MAP_FORMAT.md)) |
| `docs/` | Architecture, research briefs, and map specification |
| `scripts/` | Static verifier, map validator, and Windows verification gate |
| `tests/` | Python unit tests for static verification and the ML pipeline |
| `assets/` | Pixel-art brand kit, app icons, banner, and UI screenshots |

## Verification Gates

Run the matching gate before opening a pull request:

```powershell
# Fast loop (static verifier + Blood unit tests)
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope changed

# Full gate (static verifier + Python tests + blood check/test/lint/build)
powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope full

# Validate community .admap files
python scripts/validate_maps.py
```

### Individual Commands

```powershell
python scripts/static_verify.py
python -m unittest discover -s tests -p "test_*.py" -v
blood test
blood check
blood lint
blood build adrenalina.main -o build/adrenalina.exe
```

## Hard Invariants & Conventions

1. **File size limit:** Keep every source and documentation file `<= 600` lines.
2. **No secrets or local artifacts:** Never commit `.env` files, API keys, `data/sessions/`, `logs/`, or `adrenalina_config.cfg`.
3. **Exact sensitivity math:** Never alter game yaw constants without matching unit tests against `cm/360 = 914.4 / (DPI * sens * yaw)`.
4. **Monotonic input timestamps:** All raw mouse telemetry must use `QPC` (`QueryPerformanceCounter`) on Windows.
5. **Zero bloat in the hot loop:** Keep ML, file I/O, and heavy analysis completely outside the per-frame input/render loop.
6. **Blood `v0.0.22` syntax:** Use `pub`/`priv`, `//` comments only, no trailing `;`, and sibling `*_tests.blood` files for unit tests.
7. **Decision log:** Record meaningful architectural decisions and defect-to-rule guards in [agents/decisions.tsv](agents/decisions.tsv).

## Submitting a `.admap` Scenario

1. Follow the schema and angular-size formulas in [docs/MAP_FORMAT.md](docs/MAP_FORMAT.md).
2. Save your file as `maps/<unique_slug>.admap` with `# adrenalina map v1` as the first line.
3. Validate offline and via the app CLI:
   ```powershell
   python scripts/validate_maps.py maps/<unique_slug>.admap
   build\adrenalina.exe --validate-map maps/<unique_slug>.admap
   ```
4. Include the pillar (`CLICKING` / `TRACKING` / `REACTIVITY` / `SWITCHING`), target angular diameter, and training intent in your PR description.

## Pull Request Process

1. Fork the repository and create a focused branch (`feat/...`, `fix/...`, `docs/...`, `map/...`).
2. Keep changes minimal, cohesive, and aligned with the invariants above.
3. Add or update unit tests for any new math, parsing, or behavior changes.
4. Make sure `scripts/verify.ps1 -Scope full` passes on Windows (and CI passes on GitHub Actions).
5. Open a PR using the repository PR template explaining **what** changed, **why**, and **how it was verified**.

## Code of Conduct

Participation is governed by our [Code of Conduct](CODE_OF_CONDUCT.md). Be respectful, direct, and constructive.
