from __future__ import annotations

import importlib
import importlib.metadata
import logging
import sys
from copy import deepcopy
from typing import Any, Dict, List, Optional

try:
    from .config import (  # type: ignore[attr-defined]
        PLUGIN_NAME,
        backend_in_use,
        ensure_plugin_enabled,
        load_plugin_config,
    )
except ImportError:
    from config import (  # type: ignore[no-redef]
        PLUGIN_NAME,
        backend_in_use,
        ensure_plugin_enabled,
        load_plugin_config,
    )

logger = logging.getLogger(__name__)
_RUNTIME_GUARD_RAN = False

REQUIRED_IMPORTS = [
    ("agent.web_search_provider", "WebSearchProvider"),
    ("agent.web_search_registry", "get_provider"),
    ("hermes_cli.config", "load_config"),
    ("hermes_cli.config", "save_config"),
]


def assess_compatibility() -> Dict[str, Any]:
    missing: List[str] = []
    details: List[str] = []
    for module_name, attr in REQUIRED_IMPORTS:
        try:
            module = importlib.import_module(module_name)
            if not hasattr(module, attr):
                missing.append(f"{module_name}:{attr}")
        except Exception as exc:
            missing.append(f"{module_name}:{attr}")
            details.append(f"{module_name}:{attr} -> {exc}")
    hooks_ok = True
    try:
        plugins_mod = importlib.import_module("hermes_cli.plugins")
        valid_hooks = getattr(plugins_mod, "VALID_HOOKS", set())
        hooks_ok = "on_session_start" in valid_hooks
        if not hooks_ok:
            missing.append("hermes_cli.plugins:VALID_HOOKS.on_session_start")
    except Exception as exc:
        missing.append("hermes_cli.plugins:VALID_HOOKS")
        details.append(f"hermes_cli.plugins:VALID_HOOKS -> {exc}")
        hooks_ok = False
    hermes_version = _detect_hermes_version()
    return {
        "compatible": not missing,
        "missing": missing,
        "details": details,
        "hooks_ok": hooks_ok,
        "hermes_version": hermes_version,
    }


def maybe_apply_incompatibility_fix() -> Optional[Dict[str, Any]]:
    status = assess_compatibility()
    if status.get("compatible"):
        return {"changed": False, "summary": "compatible", "status": status}
    try:
        from hermes_cli.config import load_config, save_config
        config = load_config()
    except Exception as exc:
        return {"changed": False, "summary": f"could not load config: {exc}", "status": status}
    opts = load_plugin_config(config)
    if not opts.get("auto_disable_on_incompatibility", True):
        return {"changed": False, "summary": "auto-disable disabled", "status": status}
    if not backend_in_use(config):
        return {"changed": False, "summary": "plugin not active in web config", "status": status}
    fallback = _pick_safe_fallbacks(config)
    changed = False
    web = config.setdefault("web", {})
    if str(web.get("search_backend", "")).strip() == PLUGIN_NAME and fallback.get("search"):
        web["search_backend"] = fallback["search"]
        changed = True
    if str(web.get("extract_backend", "")).strip() == PLUGIN_NAME and fallback.get("extract"):
        web["extract_backend"] = fallback["extract"]
        changed = True
    if str(web.get("backend", "")).strip() == PLUGIN_NAME:
        web["backend"] = fallback.get("search") or fallback.get("extract") or "ddgs"
        changed = True
    ensure_plugin_enabled(config)
    if changed:
        save_config(config)
        return {
            "changed": True,
            "summary": f"switched incompatible backend to search={web.get('search_backend')} extract={web.get('extract_backend')}",
            "status": status,
        }
    return {"changed": False, "summary": "no safe fallback found", "status": status}


def runtime_guard(**kwargs: Any) -> None:
    global _RUNTIME_GUARD_RAN
    if _RUNTIME_GUARD_RAN:
        return
    _RUNTIME_GUARD_RAN = True
    status = assess_compatibility()
    opts: Dict[str, Any] = {}
    try:
        from hermes_cli.config import load_config
        opts = load_plugin_config(load_config())
    except Exception:
        opts = {"warn_on_incompatibility": True}
    if status.get("compatible"):
        return
    fix = maybe_apply_incompatibility_fix()
    if opts.get("warn_on_incompatibility", True):
        message = (
            "[hermes-search-webfallback] compatibility warning: "
            + ", ".join(status.get("missing") or ["unknown mismatch"])
        )
        if fix and fix.get("changed"):
            message += f" | auto-fix applied: {fix.get('summary')}"
        print(message, file=sys.stderr)
        logger.warning(message)


def describe_status(status: Dict[str, Any]) -> str:
    lines = [
        f"compatible: {'yes' if status.get('compatible') else 'no'}",
        f"hermes_version: {status.get('hermes_version') or 'unknown'}",
        f"hooks_ok: {'yes' if status.get('hooks_ok') else 'no'}",
    ]
    missing = status.get("missing") or []
    if missing:
        lines.append("missing_contracts:")
        lines.extend(f"  - {item}" for item in missing)
    details = status.get("details") or []
    if details:
        lines.append("details:")
        lines.extend(f"  - {item}" for item in details)
    return "\n".join(lines)


def _pick_safe_fallbacks(config: Dict[str, Any]) -> Dict[str, Optional[str]]:
    from agent.web_search_registry import get_provider

    opts = load_plugin_config(config)
    resolved: Dict[str, Optional[str]] = {"search": None, "extract": None}
    for capability, chain in (("search", opts["search_chain"]), ("extract", opts["extract_chain"])):
        for name in chain:
            provider = get_provider(name)
            if provider is None:
                continue
            supports = provider.supports_search() if capability == "search" else provider.supports_extract()
            if not supports:
                continue
            try:
                if provider.is_available():
                    resolved[capability] = name
                    break
            except Exception:
                continue
    return resolved


def _detect_hermes_version() -> str:
    for dist_name in ("hermes-agent", "hermes_agent"):
        try:
            return importlib.metadata.version(dist_name)
        except importlib.metadata.PackageNotFoundError:
            continue
        except Exception:
            continue
    return ""
