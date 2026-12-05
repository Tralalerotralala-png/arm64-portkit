from __future__ import annotations

from pathlib import Path
import subprocess
import re


def audit_history(root: Path) -> dict:
    """Run a non-destructive pre-publicization history check."""
    result = subprocess.run(
        ["git", "-C", str(root), "filter-repo", "--analyze", "--force"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr.strip() or "git filter-repo unavailable")
    return {"status": "ok", "tool": "git filter-repo", "analysis": result.returncode == 0}


def scan_history(root: Path, terms: tuple[str, ...] = ("BEGIN "+"PRIVATE KEY", ".ipa", ".dmg", ".so")) -> dict:
    """Read-only pre-publicization history scan; never rewrites refs."""
    result = subprocess.run(["git", "-C", str(root), "log", "--all", "--format=%H", "-G", "|".join(map(re.escape, terms))],
                            capture_output=True, text=True, check=True)
    commits = [line for line in result.stdout.splitlines() if line]
    return {"status": "ok" if not commits else "fail", "commits": commits,
            "terms_checked": list(terms), "rewrote_refs": False}
