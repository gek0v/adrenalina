# Security Policy

## Design Principles

**adrenalina** is built as a **local-first, zero-network** desktop application:

- No account system, no remote telemetry uploads, and no background updater.
- No kernel drivers, no DLL injection, and no interaction with other game processes or anti-cheat systems.
- Raw telemetry (`.adraw` and `sessions.csv`) stays strictly on your local disk under `data/sessions/`.
- All community `.admap` files are plain UTF-8 `key=value` data files validated without code execution.

## Supported Versions

| Version | Supported |
| --- | --- |
| `0.1.x` (`master`) | Yes |

## Reporting a Vulnerability

If you discover a security vulnerability (for example: memory safety issues in `ffi/*.c`, unsafe file handling when loading `.admap` or `.adraw` files, or command injection in `scripts/` / `ml/`):

1. **Do not** open a public issue with exploit details.
2. Open a private report through **GitHub Security Advisories** (`Security` tab -> `Report a vulnerability` on [github.com/gek0v/adrenalina](https://github.com/gek0v/adrenalina)).
3. Include:
   - Affected file(s) and commit SHA / version.
   - Minimal reproduction steps or sample malformed input (`.admap` / `.adraw` / `.cfg`).
   - Expected vs. actual behavior and potential impact.

We aim to acknowledge reports within **72 hours** and provide a fix or mitigation plan as quickly as possible.

## Safe Handling of Untrusted Maps & Recordings

- Run `python scripts/validate_maps.py <file.admap>` before loading third-party map files.
- Never run unverified binaries or scripts shared outside official repository releases.
