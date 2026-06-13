# SPEC: hermes-search-webfallback

## Identity
- **Plugin name:** `hermes-search-webfallback`
- **Kind:** backend plugin for Hermes (external repo, no core patching)
- **Provides:** one web search provider named `hermes-search-webfallback`

## Goals
- Expose a single provider that delegates search and extract to a configurable ordered chain of real Hermes providers.
- Fall through on transient/quota/unavailable failures to the next provider in the chain.
- Stop on unclassified errors (by default) so real bugs surface to the user.
- Optional `fail_open_on_unclassified_error` to treat unknown errors as retryable.
- Self-monitor compatibility with the host Hermes installation on every session start.
- Auto-disable itself (switch configured web backends to safe alternatives) when Hermes updates break required contracts.
- Ship CLI commands (`hermes webfallback doctor`, `hermes webfallback activate`) for inspection and setup.
- CI matrix that tests against Hermes `stable` and `main` weekly.

## Non-goals (this release)
- **No core Hermes patching.** No modifications to Hermes source.
- **No monkeypatching** the Hermes web dispatcher or provider resolution.
- **No fake provider shadowing** built-in provider names.
- **No hybrid middleware hook in Hermes core.** Mentioned in README as a future idea only.

## Provider contract
- Inherits from `agent.web_search_provider.WebSearchProvider`.
- `name` → `"hermes-search-webfallback"`.
- `is_available()` → always `True` (delegates availability to chain members).
- `supports_search()` → `True`.
- `supports_extract()` → `True`.
- `search(query, limit)` → returns `{"success": bool, "data": ..., "meta": {"webfallback": {...}}}`.
- `extract(urls, **kwargs)` → returns `List[{"url": ..., "title": ..., "content": ..., "raw_content": ..., "error": ..., "metadata": {"webfallback": {...}}}]`.
- Both methods record `attempts` in metadata (provider name, decision, reason).

### Failure classification (per `_classify_failure`)
1. If the error string or status code matches `retryable_status_codes` or `retryable_error_substrings` → **retry next** (non-terminal).
2. If the error matches `unavailable_error_substrings` → **retry next** (non-terminal).
3. Otherwise → **terminal** (stop the chain).
4. If `fail_open_on_unclassified_error` is `True`, unclassified errors become non-terminal.

### Required Hermes symbols (compatibility contract)
- `agent.web_search_provider.WebSearchProvider`
- `agent.web_search_registry.get_provider`
- `hermes_cli.config.load_config`
- `hermes_cli.config.save_config`
- `hermes_cli.plugins.VALID_HOOKS` must include `"on_session_start"`

## Config contract
Settings live under `web.webfallback` in Hermes config:

| Key | Type | Default | Description |
|---|---|---|---|
| `search_chain` | `List[str]` | `[exa, tavily, firecrawl, parallel, searxng, brave-free, ddgs]` | Ordered provider names for search |
| `extract_chain` | `List[str]` | `[firecrawl, tavily, exa, parallel]` | Ordered provider names for extract |
| `retryable_status_codes` | `List[int]` | `[408, 409, 425, 429, 500, 502, 503, 504]` | HTTP status codes that trigger fallthrough |
| `retryable_error_substrings` | `List[str]` | (rate limit, timeouts, network errors) | Error substrings that trigger fallthrough |
| `unavailable_error_substrings` | `List[str]` | (api key, auth errors) | Provider-unavailable substrings that trigger fallthrough |
| `max_hops` | `int` | `6` | Max providers to try per operation |
| `log_failures` | `bool` | `true` | Log each failed attempt |
| `fail_open_on_unclassified_error` | `bool` | `false` | Treat unknown errors as retryable |
| `auto_disable_on_incompatibility` | `bool` | `true` | Auto-switch backends on Hermes update incompatibility |
| `warn_on_incompatibility` | `bool` | `true` | Print warning to stderr on session start if incompatible |

Activation (`hermes webfallback activate`) sets:
- `web.search_backend: hermes-search-webfallback`
- `web.extract_backend: hermes-search-webfallback`
- `plugins.enabled` includes `hermes-search-webfallback`
- `web.webfallback` with defaults

## Conflict detection and auto-fix
- On session start: `runtime_guard` hook runs `assess_compatibility()`.
- If incompatible and `auto_disable_on_incompatibility` is true and plugin is active:
  - Walk configured `search_chain` and `extract_chain` looking for the first available provider.
  - Switch `web.search_backend` / `web.extract_backend` to safe alternatives.
  - Save config.
- CI runs weekly against Hermes `main` to detect breakage early.

## Verification criteria
- `pytest -q` passes (with Hermes repo on `PYTHONPATH`).
- `hermes webfallback doctor` reports compatible when running inside Hermes.
- `hermes webfallback activate` writes correct config entries.
- Compat check script exits 0 when compatible.
- Plugin does not import any `agent.*` or `hermes_cli.*` symbols at module top-level in `__init__.py` (imports are deferred to `register()`).
