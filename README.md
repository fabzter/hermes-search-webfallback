# hermes-search-webfallback

Quota/error-aware web search + web extract fallback plugin for Hermes.

What it does:
- exposes a single provider name: `hermes-search-webfallback`
- tries a configurable search chain and extract chain
- falls through on quota/rate-limit/transient/provider-unavailable failures
- stops on unclassified errors by default so real bugs are visible
- ships a `hermes webfallback doctor` command
- self-checks compatibility on session start and can auto-switch config to a safe backend after a Hermes update

## Install

Option A: repo clone into user plugins

```bash
git clone <your-repo-url> ~/.hermes/plugins/hermes-search-webfallback
hermes plugins enable hermes-search-webfallback
```

Option B: Hermes plugin installer

```bash
hermes plugins install <owner>/hermes-search-webfallback
hermes plugins enable hermes-search-webfallback
```

## Activate

```bash
hermes webfallback activate
```

That writes:
- `web.search_backend: hermes-search-webfallback`
- `web.extract_backend: hermes-search-webfallback`
- `plugins.enabled += hermes-search-webfallback`
- default optional settings under `web.webfallback`

## Optional settings

```yaml
web:
  search_backend: hermes-search-webfallback
  extract_backend: hermes-search-webfallback
  webfallback:
    search_chain:
      - exa
      - tavily
      - firecrawl
      - parallel
      - searxng
      - brave-free
      - ddgs
    extract_chain:
      - firecrawl
      - tavily
      - exa
      - parallel
    retryable_status_codes: [408, 409, 425, 429, 500, 502, 503, 504]
    retryable_error_substrings:
      - rate limit
      - too many requests
      - timed out
      - timeout
      - temporarily unavailable
      - service unavailable
      - connection reset
      - connection refused
      - network
      - transport
      - retry later
    unavailable_error_substrings:
      - api key
      - not set
      - not installed
      - unauthorized
      - forbidden
      - invalid api key
      - missing credential
    max_hops: 6
    log_failures: true
    fail_open_on_unclassified_error: false
    auto_disable_on_incompatibility: true
    warn_on_incompatibility: true
```

## Design choices

Smart way for this release:
- no core Hermes patching
- no monkeypatching the dispatcher
- no fake provider shadowing built-ins
- one plugin provider that delegates to real providers in order

Future idea, not for this release:
- hybrid mode with a tiny core middleware hook for provider-failure classification

## Update conflict handling

This repo includes three guardrails:
1. runtime compatibility checks against required Hermes symbols
2. `hermes webfallback doctor [--fix-config]`
3. CI matrix against released Hermes and main branch

If Hermes changes enough to break the plugin, `auto_disable_on_incompatibility: true` lets the plugin switch configured web backends away from itself to the first safe available providers in the configured chains.

That is not magic. If every downstream provider is broken too, you still have work to do. But at least the blast radius is contained.
