"""Standalone compat check script — run from repo root."""

import sys
from pathlib import Path

# Ensure repo root is on sys.path so ``import compat`` resolves.
_repo_root = Path(__file__).resolve().parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from compat import assess_compatibility, describe_status

status = assess_compatibility()
print(describe_status(status))
raise SystemExit(0 if status.get("compatible") else 1)
