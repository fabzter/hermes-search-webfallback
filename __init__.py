"""Hermes web fallback plugin.

Directory plugin entrypoint for Hermes. Keep this file import-light so a
core update that moves one symbol does not brick plugin discovery before the
compatibility guard can run.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def register(ctx) -> None:
    from .commands import handle_cli, setup_cli
    from .compat import maybe_apply_incompatibility_fix, runtime_guard
    from .provider import HermesSearchWebFallbackProvider

    ctx.register_cli_command(
        name="webfallback",
        help="Doctor/fix commands for hermes-search-webfallback.",
        setup_fn=setup_cli,
        handler_fn=handle_cli,
        description="Inspect compatibility, config, and fallback-chain health.",
    )
    ctx.register_hook("on_session_start", runtime_guard)

    incompat = maybe_apply_incompatibility_fix()
    if incompat and incompat.get("changed"):
        logger.warning("hermes-search-webfallback auto-fix applied: %s", incompat.get("summary"))

    ctx.register_web_search_provider(HermesSearchWebFallbackProvider())
