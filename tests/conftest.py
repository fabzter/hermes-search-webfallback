"""conftest for hermes-search-webfallback tests.

Stubs the ``agent`` namespace so test modules can import the plugin
provider without needing Hermes check-ed out on PYTHONPATH.

These stubs are intentionally minimal — they only exist to allow module
loading.  Individual tests are responsible for patching the specific
functions they depend on.
"""

from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Stub agent.web_search_provider
# ---------------------------------------------------------------------------

class _StubWebSearchProvider:
    """Minimal ABC stub — matches the shape provider.py expects at module load."""

    @property
    def name(self) -> str:  # pragma: no cover
        raise NotImplementedError

    def is_available(self) -> bool:  # pragma: no cover
        raise NotImplementedError

    def supports_search(self) -> bool:  # pragma: no cover
        return False

    def supports_extract(self) -> bool:  # pragma: no cover
        return False

    def search(self, query: str, limit: int = 5) -> Dict[str, Any]:  # pragma: no cover
        raise NotImplementedError

    def extract(self, urls: List[str], **kwargs: Any) -> Any:  # pragma: no cover
        raise NotImplementedError

    def get_setup_schema(self) -> Dict[str, Any]:  # pragma: no cover
        return {}


# ---------------------------------------------------------------------------
# Stub agent.web_search_registry
# ---------------------------------------------------------------------------

_registry_stub = SimpleNamespace(get_provider=lambda name: None)  # noqa: F811


# ---------------------------------------------------------------------------
# Injection
# ---------------------------------------------------------------------------

_agent = ModuleType("agent")
_agent.web_search_provider = ModuleType("agent.web_search_provider")
_agent.web_search_provider.WebSearchProvider = _StubWebSearchProvider
_agent.web_search_registry = _registry_stub  # type: ignore[assignment]

# Wired under both ``agent`` and ``agent.web_search_*`` so both absolute
# and relative-style imports resolve.
sys.modules.setdefault("agent", _agent)
sys.modules.setdefault("agent.web_search_provider", _agent.web_search_provider)
sys.modules.setdefault("agent.web_search_registry", _registry_stub)

# Hermes CLI stubs — let tests patch load_config / save_config without
# ModuleNotFoundError from the mock framework's recursive import.
_hermes_cli = ModuleType("hermes_cli")
_hermes_cli_config = ModuleType("hermes_cli.config")
_hermes_cli_config.load_config = lambda: {}
_hermes_cli_config.save_config = lambda cfg: None
_hermes_cli.config = _hermes_cli_config
sys.modules.setdefault("hermes_cli", _hermes_cli)
sys.modules.setdefault("hermes_cli.config", _hermes_cli_config)


# ---------------------------------------------------------------------------
# Package injection — lets provider/compat use relative imports (from . import)
# when tests import them as top-level modules.
# ---------------------------------------------------------------------------

import importlib
from pathlib import Path

_plugin_root = Path(__file__).resolve().parent.parent
_plugin_name = "hermes_search_webfallback"

# Register the plugin as a package so relative imports work.
_plugin_pkg = ModuleType(_plugin_name)
_plugin_pkg.__path__ = [str(_plugin_root)]  # type: ignore[attr-defined]
_plugin_pkg.__package__ = _plugin_name
_plugin_pkg.__file__ = str(_plugin_root / "__init__.py")
sys.modules[_plugin_name] = _plugin_pkg

# Pre-load submodules AS PACKAGE MEMBERS and also alias them under their
# bare names in sys.modules so that ``from compat import ...`` resolves
# the package version (which has __package__ set).  Without the alias,
# ``import compat`` would re-import compat.py as a bare top-level module
# whose ``__package__`` is None, and relative imports inside compat.py
# would fail.
for _sub in ("config", "compat", "provider", "commands"):
    _full = f"{_plugin_name}.{_sub}"
    if _full not in sys.modules:
        _path = _plugin_root / f"{_sub}.py"
        _mod = ModuleType(_full)
        _mod.__package__ = _plugin_name
        _mod.__file__ = str(_path)
        _mod.__loader__ = __loader__  # type: ignore[name-defined]
        sys.modules[_full] = _mod
        sys.modules[_sub] = _mod
        # Execute the source so the module body runs with __package__ set.
        with open(_path, "rb") as _fh:
            _src = _fh.read()
        exec(compile(_src, str(_path), "exec"), _mod.__dict__)
