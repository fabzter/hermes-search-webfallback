from __future__ import annotations

import json
from typing import Any

try:
    from .compat import (  # type: ignore[attr-defined]
        assess_compatibility,
        describe_status,
        maybe_apply_incompatibility_fix,
    )
except ImportError:
    from compat import (  # type: ignore[no-redef]
        assess_compatibility,
        describe_status,
        maybe_apply_incompatibility_fix,
    )

try:
    from .config import apply_recommended_config, ensure_plugin_enabled  # type: ignore[attr-defined]
except ImportError:
    from config import apply_recommended_config, ensure_plugin_enabled  # type: ignore[no-redef]


def setup_cli(parser) -> None:
    sub = parser.add_subparsers(dest="webfallback_action")
    doctor = sub.add_parser("doctor", help="Check plugin compatibility and config health.")
    doctor.add_argument("--json", action="store_true", dest="as_json")
    doctor.add_argument("--fix-config", action="store_true")
    activate = sub.add_parser("activate", help="Enable plugin and write recommended config.")
    activate.add_argument("--json", action="store_true", dest="as_json")
    parser.set_defaults(func=handle_cli)


def handle_cli(args: Any) -> int:
    action = getattr(args, "webfallback_action", None) or "doctor"
    if action == "activate":
        return _activate(args)
    return _doctor(args)


def _doctor(args: Any) -> int:
    status = assess_compatibility()
    fix = maybe_apply_incompatibility_fix() if getattr(args, "fix_config", False) else None
    payload = {"status": status, "fix": fix}
    if getattr(args, "as_json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(describe_status(status))
        if fix:
            print(f"\nfix: {fix.get('summary')}")
    return 0 if status.get("compatible") else 1


def _activate(args: Any) -> int:
    from hermes_cli.config import load_config, save_config

    config = load_config()
    config = apply_recommended_config(config)
    ensure_plugin_enabled(config)
    save_config(config)
    payload = {
        "activated": True,
        "search_backend": config.get("web", {}).get("search_backend"),
        "extract_backend": config.get("web", {}).get("extract_backend"),
        "enabled_plugins": config.get("plugins", {}).get("enabled", []),
    }
    if getattr(args, "as_json", False):
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print("activated: yes")
        print(f"search_backend: {payload['search_backend']}")
        print(f"extract_backend: {payload['extract_backend']}")
    return 0
