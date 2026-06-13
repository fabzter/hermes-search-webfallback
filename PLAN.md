# PLAN: hermes-search-webfallback — to working verified artifact

## Current state
- All source files exist and are structurally complete.
- Two known failures block `pytest -q` from passing.

## Open failures (must fix)

### F1: Syntax error in compat.py line 132
- **File:** `compat.py`
- **Line:** 132
- **Problem:** `return "\n` — string literal broken across lines. The closing `"` is on line 133.
- **Fix:** Replace lines 132-133 with a single line: `return "\n".join(lines)`

### F2: test_provider.py import fails — `ModuleNotFoundError: No module named 'agent'`
- **File:** `tests/test_provider.py` (triggered via `provider.py` top-level imports)
- **Root cause:** `provider.py` lines 10-11 import `from agent.web_search_provider import WebSearchProvider` and `from agent.web_search_registry import get_provider` at module level. When pytest runs outside the Hermes repo, `agent` is not on `PYTHONPATH`.
- **CI mitigates this:** `.github/workflows/compat.yml` clones Hermes into `/tmp/hermes-agent` and sets `PYTHONPATH: ".:/tmp/hermes-agent"`.
- **Fix options (pick one):**
  - **A (preferred):** Add a `conftest.py` that mocks/stubs the `agent` module before any test imports, or use `pytest-mock` / `unittest.mock` to make `agent` importable in tests.
  - **B:** Make top-level imports in `provider.py` lazy (import inside methods, not at module level). This would require refactoring `provider.py`.
  - **C:** Document that `PYTHONPATH` must include the Hermes repo and leave tests as-is. Requires the user to clone Hermes locally.

### F3 (latent): test_compat.py also depends on Hermes symbols
- `test_compat.py` patches `hermes_cli.config.load_config` and `hermes_cli.config.save_config`, and also patches `agent.web_search_registry.get_provider`. These patches work at test time but the `compat.py` module itself imports `hermes_cli.config` at function-call time (lazy, inside functions), so the test should work if the patches are applied before the functions run. But if Hermes isn't installed at all, `compat.py` line 10 imports `from .config import ...` which is fine, and the `importlib.import_module("hermes_cli.config")` calls inside functions will fail — but the tests patch those out.
- **Risk:** If `hermes_cli` is not installed, `test_compat.py` may still fail on the `from hermes_cli.config import load_config, save_config` line inside `maybe_apply_incompatibility_fix()`. However the test patches that import path. Worth verifying after F1 and F2 are fixed.

## Execution sequence

### Step 1: Fix F1 (syntax error)
- Edit `compat.py` lines 132-133.
- Command to verify: `python -c "import compat"` from repo root.

### Step 2: Fix F2 (test import failure)
- **Approach A implementation:** Create `tests/conftest.py` with a `sys.modules` stub for `agent` and `agent.web_search_provider` / `agent.web_search_registry` so that `provider.py` can be imported.
  - The stub needs: `WebSearchProvider` class (base for `HermesSearchWebFallbackProvider`), and `get_provider` function.
  - Tests already patch `provider.get_provider` and `provider.load_plugin_config`, so the stub just needs to exist to allow the module to load.

### Step 3: Run pytest and fix remaining issues
- `cd /Users/fabzter/hermes-search-webfallback && python -m pytest -q`
- Fix any additional failures that surface.

### Step 4: Verify compat check script
- `python scripts/compat_check.py` — should run without import errors. May report incompatible if `agent`/`hermes_cli` symbols aren't available, which is expected outside Hermes.

### Step 5: Verify CLI parseability
- `python -c "from commands import setup_cli, handle_cli"` — ensure no import errors.

## Test strategy
- **Unit tests (tests/):** Mock all Hermes and agent dependencies. Test fallthrough logic, failure classification, config normalization.
- **Compat script:** Smoke test that `assess_compatibility()` runs without crashing.
- **CI:** Matrix against Hermes stable + main with real Hermes on PYTHONPATH.

## Verification commands (post-fix)
```bash
# Syntax check
python -c "import compat, config, provider, commands"

# Run tests (with conftest stubs)
python -m pytest -q

# Compat script
python scripts/compat_check.py
```

## Activation / install steps (for user)
1. Clone repo into `~/.hermes/plugins/hermes-search-webfallback`
2. `hermes plugins enable hermes-search-webfallback`
3. `hermes webfallback activate`

## Conflict-risk notes
- If Hermes renames `WebSearchProvider` or changes its interface, `provider.py` breaks.
- If Hermes removes `on_session_start` from `VALID_HOOKS`, runtime guard breaks.
- CI runs weekly against Hermes `main` to detect these early.
- `auto_disable_on_incompatibility` provides a safety net at session start.
