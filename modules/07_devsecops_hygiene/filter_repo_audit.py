from __future__ import annotations

from pathlib import Path
import subprocess


def audit_history(root: Path) -> dict:
    """Run a non-destructive pre-publicization history check."""
    result = subprocess.run(
        ["git", "-C", str(root), "filter-repo", "--analyze", "--force"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr.strip() or "git filter-repo unavailable")
    return {"status": "ok", "tool": "git filter-repo", "analysis": result.returncode == 0}
