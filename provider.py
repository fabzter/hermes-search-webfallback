from __future__ import annotations

import asyncio
import inspect
import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

try:
    from agent.web_search_provider import WebSearchProvider  # type: ignore[attr-defined]
    from agent.web_search_registry import get_provider  # type: ignore[attr-defined]
except ImportError:
    # Hermes not on PYTHONPATH — test/conftest stubs cover this path
    WebSearchProvider = object  # type: ignore[assignment,misc]
    def get_provider(name):  # type: ignore[no-redef]
        return None

try:
    from .config import PLUGIN_NAME, load_plugin_config  # type: ignore[attr-defined]
except ImportError:
    from config import PLUGIN_NAME, load_plugin_config  # type: ignore[no-redef]

logger = logging.getLogger(__name__)
_STATUS_RE = re.compile(r"(?<!\d)([45]\d\d)(?!\d)")


@dataclass
class AttemptOutcome:
    provider: str
    success: bool
    terminal: bool
    reason: str = ""
    payload: Any = None


class HermesSearchWebFallbackProvider(WebSearchProvider):
    @property
    def name(self) -> str:
        return PLUGIN_NAME

    @property
    def display_name(self) -> str:
        return "Hermes Search WebFallback"

    def is_available(self) -> bool:
        return True

    def supports_search(self) -> bool:
        return True

    def supports_extract(self) -> bool:
        return True

    def search(self, query: str, limit: int = 5) -> Dict[str, Any]:
        opts = load_plugin_config()
        attempts: List[Dict[str, Any]] = []
        for provider_name in opts["search_chain"][: opts["max_hops"]]:
            provider = _eligible_provider(provider_name, capability="search")
            if provider is None:
                attempts.append({"provider": provider_name, "decision": "skip", "reason": "missing_or_incapable"})
                continue
            outcome = _run_search(provider, query=query, limit=limit, opts=opts)
            attempts.append({"provider": provider_name, "decision": "success" if outcome.success else ("stop" if outcome.terminal else "retry_next"), "reason": outcome.reason})
            if outcome.success:
                data = dict(outcome.payload)
                data.setdefault("meta", {})
                data["meta"]["webfallback"] = {"attempts": attempts, "selected_provider": provider_name}
                return data
            if outcome.terminal:
                return _search_error(outcome.reason, attempts)
        return _search_error("all fallback providers failed", attempts)

    async def extract(self, urls: List[str], **kwargs: Any) -> List[Dict[str, Any]]:
        opts = load_plugin_config()
        attempts: List[Dict[str, Any]] = []
        for provider_name in opts["extract_chain"][: opts["max_hops"]]:
            provider = _eligible_provider(provider_name, capability="extract")
            if provider is None:
                attempts.append({"provider": provider_name, "decision": "skip", "reason": "missing_or_incapable"})
                continue
            outcome = await _run_extract(provider, urls=urls, opts=opts, **kwargs)
            attempts.append({"provider": provider_name, "decision": "success" if outcome.success else ("stop" if outcome.terminal else "retry_next"), "reason": outcome.reason})
            if outcome.success:
                tagged = []
                for item in outcome.payload:
                    row = dict(item)
                    meta = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
                    meta = dict(meta)
                    meta["webfallback"] = {"attempts": attempts, "selected_provider": provider_name}
                    row["metadata"] = meta
                    tagged.append(row)
                return tagged
            if outcome.terminal:
                return _extract_error(urls, outcome.reason, attempts)
        return _extract_error(urls, "all fallback providers failed", attempts)

    def get_setup_schema(self) -> Dict[str, Any]:
        return {
            "name": "Hermes Search WebFallback",
            "badge": "plugin",
            "tag": "Quota/error-aware fallback chain across multiple web providers.",
            "env_vars": [],
        }


def _eligible_provider(name: str, capability: str) -> Optional[WebSearchProvider]:
    provider = get_provider(name)
    if provider is None or provider.name == PLUGIN_NAME:
        return None
    if capability == "search" and not provider.supports_search():
        return None
    if capability == "extract" and not provider.supports_extract():
        return None
    return provider


def _run_search(provider: WebSearchProvider, *, query: str, limit: int, opts: Dict[str, Any]) -> AttemptOutcome:
    try:
        payload = provider.search(query, limit)
    except Exception as exc:
        return _classify_failure(provider.name, f"exception: {exc}", opts)
    if isinstance(payload, dict) and payload.get("success"):
        return AttemptOutcome(provider=provider.name, success=True, terminal=False, payload=payload)
    error = _extract_search_error(payload)
    return _classify_failure(provider.name, error, opts, payload=payload)


async def _run_extract(provider: WebSearchProvider, *, urls: List[str], opts: Dict[str, Any], **kwargs: Any) -> AttemptOutcome:
    try:
        if inspect.iscoroutinefunction(provider.extract):
            payload = await provider.extract(urls, **kwargs)
        else:
            payload = await asyncio.to_thread(provider.extract, urls, **kwargs)
    except Exception as exc:
        return _classify_failure(provider.name, f"exception: {exc}", opts)
    if _extract_payload_success(payload):
        return AttemptOutcome(provider=provider.name, success=True, terminal=False, payload=payload)
    error = _extract_extract_error(payload)
    return _classify_failure(provider.name, error, opts, payload=payload)


def _extract_payload_success(payload: Any) -> bool:
    if not isinstance(payload, list):
        return False
    if not payload:
        return True
    return any(not row.get("error") for row in payload if isinstance(row, dict))


def _extract_search_error(payload: Any) -> str:
    if isinstance(payload, dict):
        return str(payload.get("error") or "unknown search failure")
    return f"unexpected search payload: {type(payload).__name__}"


def _extract_extract_error(payload: Any) -> str:
    if isinstance(payload, list):
        errors = []
        for row in payload:
            if isinstance(row, dict) and row.get("error"):
                errors.append(str(row["error"]))
        if errors:
            return "; ".join(errors)
        return "extract returned no usable content"
    return f"unexpected extract payload: {type(payload).__name__}"


def _classify_failure(provider_name: str, error: str, opts: Dict[str, Any], payload: Any = None) -> AttemptOutcome:
    text = (error or "unknown error").strip()
    lowered = text.lower()
    status_code = _parse_status_code(lowered)
    retryable_codes = set(opts.get("retryable_status_codes", []))
    retryable_terms = opts.get("retryable_error_substrings", [])
    unavailable_terms = opts.get("unavailable_error_substrings", [])
    if status_code in retryable_codes or any(term in lowered for term in retryable_terms):
        return AttemptOutcome(provider=provider_name, success=False, terminal=False, reason=text, payload=payload)
    if any(term in lowered for term in unavailable_terms):
        return AttemptOutcome(provider=provider_name, success=False, terminal=False, reason=text, payload=payload)
    if opts.get("fail_open_on_unclassified_error", False):
        return AttemptOutcome(provider=provider_name, success=False, terminal=False, reason=text, payload=payload)
    return AttemptOutcome(provider=provider_name, success=False, terminal=True, reason=text, payload=payload)


def _parse_status_code(text: str) -> Optional[int]:
    match = _STATUS_RE.search(text or "")
    if not match:
        return None
    try:
        return int(match.group(1))
    except Exception:
        return None


def _search_error(message: str, attempts: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "success": False,
        "error": message,
        "meta": {"webfallback": {"attempts": attempts}},
    }


def _extract_error(urls: List[str], message: str, attempts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {
            "url": url,
            "title": "",
            "content": "",
            "raw_content": "",
            "error": message,
            "metadata": {"webfallback": {"attempts": attempts}},
        }
        for url in urls
    ]
