from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import patch

from provider import HermesSearchWebFallbackProvider


class SearchProvider:
    def __init__(self, name, payload):
        self.name = name
        self.display_name = name
        self._payload = payload

    def supports_search(self):
        return True

    def supports_extract(self):
        return False

    def is_available(self):
        return True

    def search(self, query, limit=5):
        return self._payload


class ExtractProvider:
    def __init__(self, name, payload):
        self.name = name
        self.display_name = name
        self._payload = payload

    def supports_search(self):
        return False

    def supports_extract(self):
        return True

    def is_available(self):
        return True

    async def extract(self, urls, **kwargs):
        return self._payload


def _opts(**overrides):
    base = {
        "search_chain": ["exa", "ddgs"],
        "extract_chain": ["firecrawl", "exa"],
        "retryable_status_codes": [429, 500, 502, 503, 504],
        "retryable_error_substrings": ["rate limit", "timeout", "not set", "not installed"],
        "unavailable_error_substrings": ["api key", "not set", "not installed", "forbidden", "unauthorized"],
        "max_hops": 6,
        "fail_open_on_unclassified_error": False,
    }
    base.update(overrides)
    return base


def test_search_falls_through_from_429_to_next_provider():
    providers = {
        "exa": SearchProvider("exa", {"success": False, "error": "429 rate limit"}),
        "ddgs": SearchProvider("ddgs", {"success": True, "data": {"web": [{"title": "ok", "url": "https://example.com", "description": "", "position": 1}]}}),
    }
    with patch("provider.load_plugin_config", return_value=_opts()), patch("provider.get_provider", side_effect=providers.get):
        result = HermesSearchWebFallbackProvider().search("test", 3)
    assert result["success"] is True
    assert result["meta"]["webfallback"]["selected_provider"] == "ddgs"


def test_search_stops_on_unclassified_error_by_default():
    providers = {
        "exa": SearchProvider("exa", {"success": False, "error": "boom: parser mismatch"}),
        "ddgs": SearchProvider("ddgs", {"success": True, "data": {"web": []}}),
    }
    with patch("provider.load_plugin_config", return_value=_opts()), patch("provider.get_provider", side_effect=providers.get):
        result = HermesSearchWebFallbackProvider().search("test", 3)
    assert result["success"] is False
    assert result["error"] == "boom: parser mismatch"


def test_search_can_fail_open_on_unclassified_error_when_enabled():
    providers = {
        "exa": SearchProvider("exa", {"success": False, "error": "boom: parser mismatch"}),
        "ddgs": SearchProvider("ddgs", {"success": True, "data": {"web": []}}),
    }
    with patch("provider.load_plugin_config", return_value=_opts(fail_open_on_unclassified_error=True)), patch("provider.get_provider", side_effect=providers.get):
        result = HermesSearchWebFallbackProvider().search("test", 3)
    assert result["success"] is True
    assert result["meta"]["webfallback"]["selected_provider"] == "ddgs"


def test_extract_falls_through_to_next_provider():
    providers = {
        "firecrawl": ExtractProvider("firecrawl", [{"url": "https://a", "title": "", "content": "", "raw_content": "", "error": "503 timeout"}]),
        "exa": ExtractProvider("exa", [{"url": "https://a", "title": "ok", "content": "body", "raw_content": "body", "metadata": {}}]),
    }
    with patch("provider.load_plugin_config", return_value=_opts()), patch("provider.get_provider", side_effect=providers.get):
        result = asyncio.run(HermesSearchWebFallbackProvider().extract(["https://a"]))
    assert result[0]["content"] == "body"
    assert result[0]["metadata"]["webfallback"]["selected_provider"] == "exa"
