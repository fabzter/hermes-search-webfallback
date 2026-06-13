from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Iterable, List

DEFAULT_SEARCH_CHAIN = [
    "exa",
    "tavily",
    "firecrawl",
    "parallel",
    "searxng",
    "brave-free",
    "ddgs",
]
DEFAULT_EXTRACT_CHAIN = [
    "firecrawl",
    "tavily",
    "exa",
    "parallel",
]
DEFAULT_RETRYABLE_STATUS_CODES = [408, 409, 425, 429, 500, 502, 503, 504]
DEFAULT_RETRYABLE_ERROR_SUBSTRINGS = [
    "rate limit",
    "too many requests",
    "timed out",
    "timeout",
    "temporarily unavailable",
    "service unavailable",
    "connection reset",
    "connection refused",
    "network",
    "transport",
    "retry later",
]
DEFAULT_UNAVAILABLE_ERROR_SUBSTRINGS = [
    "api key",
    "not set",
    "not installed",
    "unauthorized",
    "forbidden",
    "invalid api key",
    "missing credential",
]
DEFAULTS: Dict[str, Any] = {
    "search_chain": DEFAULT_SEARCH_CHAIN,
    "extract_chain": DEFAULT_EXTRACT_CHAIN,
    "retryable_status_codes": DEFAULT_RETRYABLE_STATUS_CODES,
    "retryable_error_substrings": DEFAULT_RETRYABLE_ERROR_SUBSTRINGS,
    "unavailable_error_substrings": DEFAULT_UNAVAILABLE_ERROR_SUBSTRINGS,
    "max_hops": 6,
    "log_failures": True,
    "fail_open_on_unclassified_error": False,
    "auto_disable_on_incompatibility": True,
    "warn_on_incompatibility": True,
}
PLUGIN_NAME = "hermes-search-webfallback"


def load_plugin_config(config: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if config is None:
        from hermes_cli.config import load_config
        config = load_config()
    web = config.get("web", {}) if isinstance(config, dict) else {}
    raw = web.get("webfallback", {}) if isinstance(web, dict) else {}
    merged = deepcopy(DEFAULTS)
    if isinstance(raw, dict):
        for key, value in raw.items():
            merged[key] = value
    merged["search_chain"] = _normalize_chain(merged.get("search_chain"), capability="search")
    merged["extract_chain"] = _normalize_chain(merged.get("extract_chain"), capability="extract")
    merged["retryable_status_codes"] = _normalize_int_list(merged.get("retryable_status_codes"), DEFAULT_RETRYABLE_STATUS_CODES)
    merged["retryable_error_substrings"] = _normalize_str_list(merged.get("retryable_error_substrings"), DEFAULT_RETRYABLE_ERROR_SUBSTRINGS)
    merged["unavailable_error_substrings"] = _normalize_str_list(merged.get("unavailable_error_substrings"), DEFAULT_UNAVAILABLE_ERROR_SUBSTRINGS)
    try:
        merged["max_hops"] = max(1, int(merged.get("max_hops", DEFAULTS["max_hops"])))
    except Exception:
        merged["max_hops"] = DEFAULTS["max_hops"]
    merged["log_failures"] = bool(merged.get("log_failures", True))
    merged["fail_open_on_unclassified_error"] = bool(merged.get("fail_open_on_unclassified_error", False))
    merged["auto_disable_on_incompatibility"] = bool(merged.get("auto_disable_on_incompatibility", True))
    merged["warn_on_incompatibility"] = bool(merged.get("warn_on_incompatibility", True))
    return merged


def backend_in_use(config: Dict[str, Any] | None = None) -> bool:
    if config is None:
        from hermes_cli.config import load_config
        config = load_config()
    web = config.get("web", {}) if isinstance(config, dict) else {}
    if not isinstance(web, dict):
        return False
    return any(str(web.get(key, "")).strip() == PLUGIN_NAME for key in ("backend", "search_backend", "extract_backend"))


def ensure_plugin_enabled(config: Dict[str, Any]) -> Dict[str, Any]:
    plugins = config.setdefault("plugins", {})
    enabled = plugins.get("enabled")
    if not isinstance(enabled, list):
        enabled = []
    if PLUGIN_NAME not in enabled:
        enabled.append(PLUGIN_NAME)
    plugins["enabled"] = enabled
    return config


def apply_recommended_config(config: Dict[str, Any]) -> Dict[str, Any]:
    web = config.setdefault("web", {})
    web["search_backend"] = PLUGIN_NAME
    web["extract_backend"] = PLUGIN_NAME
    web.setdefault("webfallback", {})
    for key, value in DEFAULTS.items():
        web["webfallback"].setdefault(key, deepcopy(value))
    ensure_plugin_enabled(config)
    return config


def _normalize_chain(value: Any, capability: str) -> List[str]:
    if not isinstance(value, list):
        value = DEFAULT_SEARCH_CHAIN if capability == "search" else DEFAULT_EXTRACT_CHAIN
    out: List[str] = []
    seen = set()
    for item in value:
        name = str(item).strip()
        if not name or name == PLUGIN_NAME or name in seen:
            continue
        seen.add(name)
        out.append(name)
    defaults = DEFAULT_SEARCH_CHAIN if capability == "search" else DEFAULT_EXTRACT_CHAIN
    for item in defaults:
        if item not in seen:
            out.append(item)
            seen.add(item)
    return out


def _normalize_int_list(value: Any, fallback: Iterable[int]) -> List[int]:
    items = value if isinstance(value, list) else list(fallback)
    out: List[int] = []
    for item in items:
        try:
            parsed = int(item)
        except Exception:
            continue
        if parsed not in out:
            out.append(parsed)
    return out or list(fallback)


def _normalize_str_list(value: Any, fallback: Iterable[str]) -> List[str]:
    items = value if isinstance(value, list) else list(fallback)
    out: List[str] = []
    for item in items:
        text = str(item).strip().lower()
        if text and text not in out:
            out.append(text)
    return out or [str(x).lower() for x in fallback]
