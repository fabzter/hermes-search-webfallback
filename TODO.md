# TODO: hermes-search-webfallback

Legend: `[ ]` = open, `[x]` = done, `[~]` = in progress

## Critical

- [x] **FIX** compat.py line 132 syntax error: `return "\n` unterminated string literal
- [x] **FIX** test_provider.py import failure: `ModuleNotFoundError: No module named 'agent'` — added conftest.py stubs + import fallbacks in provider/compat/commands

## Done

- [x] Run `pytest -q` — 6 passed, 0 failed
- [x] Run `python scripts/compat_check.py` — runs clean (incompatible outside Hermes, expected)
- [x] Verify `python -c "from commands import setup_cli, handle_cli"` — imports cleanly
- [x] All .py files compile (py_compile check)

## Nice-to-have (future)

- [ ] Test against real Hermes installation (not just CI stubs)
- [ ] Add more edge-case tests: empty chains, all providers unavailable, malformed payloads
- [ ] Document PYTHONPATH requirement for local test runs
- [ ] Install plugin and run `hermes webfallback doctor` inside Hermes
- [ ] Push to GitHub (fabzter account) when ready

## Resolved failures

1. compat.py line 132 — unterminated string literal. Fixed: `return "\n".join(lines)` on one line.
2. commands.py line 36 — same split-fstring pattern. Fixed.
3. compat.py patching regression — `def _pick_safe_fallbacks` signature lost. Fixed.
4. Relative import failure (all modules) — added try/except fallbacks to absolute imports.
5. hermes_cli stubs missing in conftest — added for test_maybe_apply_fix.

## Current state

- **Repo:** /Users/fabzter/hermes-search-webfallback
- **Tests:** 6/6 passing
- **Compat check:** operational
- **CLI commands:** importable
- **Not pushed to GitHub** (fabzter account inactive; fabriziohernandez active)
