# CONTEXT: hermes-search-webfallback — durable working snapshot

## Repo
- **Path:** `/Users/fabzter/hermes-search-webfallback`
- **Type:** External Hermes plugin (directory plugin, not core)
- **GitHub account caveat:** Active account is `fabriziohernandez`. `fabzter` is logged in locally but inactive. Do NOT create/push remote repos. Local files only.

## Architecture overview

```
hermes-search-webfallback/
├── plugin.yaml              # Plugin manifest: name, version, provides_web_providers
├── __init__.py              # Entry point: register(ctx) — deferred imports only
├── config.py                # Defaults, normalization, load_plugin_config(), apply_recommended_config()
├── compat.py                # Compatibility assessment, runtime guard, auto-fix
├── provider.py              # HermesSearchWebFallbackProvider + fallthrough logic
├── commands.py              # CLI: webfallback doctor, webfallback activate
├── pyproject.toml           # pytest config: pythonpath = ["."]
├── README.md                # User-facing docs
├── scripts/
│   └── compat_check.py      # Standalone compat check script
├── tests/
│   ├── test_provider.py     # Search/extract fallthrough tests (mocked)
│   └── test_compat.py       # Compatibility and auto-fix tests (mocked)
└── .github/workflows/
    └── compat.yml           # CI matrix: Hermes stable + main, weekly
```

## Key design decisions (already made, do not revisit)
1. **Smart way only** — no core Hermes patching, no monkeypatching dispatcher, no fake provider shadowing.
2. **Provider name:** `hermes-search-webfallback` (exposed via `provides_web_providers` in plugin.yaml).
3. **Config path:** `web.webfallback.*` in Hermes config.
4. **Runtime guard hook:** `on_session_start` — checks compatibility and can auto-switch backends.
5. **Deferred imports in __init__.py:** All `agent.*` and `hermes_cli.*` imports happen inside `register()`, not at module top-level, so plugin discovery survives symbol moves.
6. **Hybrid approach:** Mentioned in README as future idea only. Do not implement.

## Current failures (as of last pytest run)

### F1: compat.py syntax error
- **Line 132-133:** `return "\n` broken across lines.
- **Fix:** Make it `return "\n".join(lines)` on one line.

### F2: test_provider.py ModuleNotFoundError
- **Cause:** `provider.py` lines 10-11 do top-level `from agent.web_search_provider import WebSearchProvider` and `from agent.web_search_registry import get_provider`. `agent` module only exists inside Hermes repo.
- **CI workaround:** `.github/workflows/compat.yml` clones Hermes and sets `PYTHONPATH`.
- **Local fix needed:** Create `tests/conftest.py` that injects stubs for `agent.web_search_provider` and `agent.web_search_registry` into `sys.modules` before tests import anything.

## Hermes config baseline (before activation)
- `web.backend = ddgs`
- No `plugins.enabled` section existed.
- User intends to activate this plugin as the web backend.

## How to resume work
1. Read this file for context.
2. Read TODO.md for the checklist.
3. Read PLAN.md for the execution sequence.
4. Start with F1 (one-line syntax fix), then F2 (conftest.py stubs).
5. Run `python -m pytest -q` from repo root after each fix.
6. Do not push to GitHub — local work only (fabzter account is inactive).

## Files to consult
- `SPEC.md` — stable product/technical specification
- `PLAN.md` — execution plan with steps and verification commands
- `TODO.md` — checklist with status markers
- `CONTEXT.md` — this file

## Notes for future agent
- The `agent` module is part of the Hermes codebase (likely at `hermes-agent/agent/`). It is NOT a pip package.
- `hermes_cli` is also part of Hermes (likely `hermes-agent/hermes_cli/`).
- Tests mock both of these aggressively. The CI clones Hermes for the real thing.
- `pyproject.toml` sets `pythonpath = ["."]` so `from provider import ...` works in tests (repo root on path).
- All `.pyc` and cache dirs are gitignored.
