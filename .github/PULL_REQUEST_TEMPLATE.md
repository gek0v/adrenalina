## Summary

<!-- Describe what this PR changes and why. -->

## Type of Change

- [ ] Bug fix
- [ ] New feature
- [ ] Performance / latency improvement
- [ ] Community `.admap` scenario
- [ ] Documentation / branding
- [ ] Refactor / tests

## Checklist

- [ ] Every modified/added file stays `<= 600` LOC.
- [ ] No secrets, `.env`, `adrenalina_config.cfg`, `logs/`, or `data/sessions/` files included.
- [ ] Architectural decisions recorded in `agents/decisions.tsv` (if applicable).
- [ ] Unit tests added or updated (including yaw tests if sensitivity constants changed).
- [ ] Verification gates passed:
  - [ ] `python scripts/static_verify.py`
  - [ ] `python -m unittest discover -s tests -p "test_*.py" -v`
  - [ ] `powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 -Scope full` (for `src/` or `ffi/` changes)
  - [ ] `python scripts/validate_maps.py` (for `maps/` changes)
