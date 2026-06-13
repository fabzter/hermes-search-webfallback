from __future__ import annotations

from unittest.mock import patch

from compat import assess_compatibility, maybe_apply_incompatibility_fix


def test_assess_compatibility_success_shape():
    status = assess_compatibility()
    assert "compatible" in status
    assert "missing" in status


def test_maybe_apply_fix_switches_active_backend_when_incompatible():
    config = {
        "web": {
            "backend": "ddgs",
            "search_backend": "hermes-search-webfallback",
            "extract_backend": "hermes-search-webfallback",
            "webfallback": {
                "search_chain": ["ddgs"],
                "extract_chain": ["exa"],
                "auto_disable_on_incompatibility": True,
            },
        },
        "plugins": {"enabled": ["hermes-search-webfallback"]},
    }

    class P:
        def __init__(self, can_search, can_extract):
            self._search = can_search
            self._extract = can_extract
        def supports_search(self):
            return self._search
        def supports_extract(self):
            return self._extract
        def is_available(self):
            return True

    saved = {}

    def fake_save(cfg):
        saved["config"] = cfg

    with patch("compat.assess_compatibility", return_value={"compatible": False, "missing": ["x"], "details": [], "hooks_ok": False, "hermes_version": "test"}),          patch("hermes_cli.config.load_config", return_value=config),          patch("hermes_cli.config.save_config", side_effect=fake_save),          patch("compat.load_plugin_config", return_value={
             "search_chain": ["ddgs"],
             "extract_chain": ["exa"],
             "retryable_status_codes": [429],
             "retryable_error_substrings": ["rate limit"],
             "unavailable_error_substrings": ["api key"],
             "max_hops": 6,
             "log_failures": True,
             "fail_open_on_unclassified_error": False,
             "auto_disable_on_incompatibility": True,
             "warn_on_incompatibility": True,
         }),          patch("compat.get_provider", side_effect=lambda name: {"ddgs": P(True, False), "exa": P(False, True)}.get(name), create=True):
        # patch target for _pick_safe_fallbacks import path
        with patch("agent.web_search_registry.get_provider", side_effect=lambda name: {"ddgs": P(True, False), "exa": P(False, True)}.get(name)):
            result = maybe_apply_incompatibility_fix()

    assert result["changed"] is True
    assert saved["config"]["web"]["search_backend"] == "ddgs"
    assert saved["config"]["web"]["extract_backend"] == "exa"
