from __future__ import annotations

import os
import re
from pathlib import Path

FORBIDDEN_EXTENSIONS = {".apk", ".ipa", ".dmg", ".so", ".dll", ".dylib", ".keystore", ".jks", ".pem", ".p12", ".pfx", ".ab", ".assets"}
FORBIDDEN_TERMS = ("C:" + "\\Users\\", "/" + "Users/", "/" + "home/")
SKIP_DIRS = {".git", ".venv", "venv", "build", "dist", "__pycache__"}
PEM_RE = re.compile(r"BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY")
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]+")
MAX_TEXT_BYTES = 10 * 1024 * 1024


def scan_tree(root: Path, max_text_bytes: int = MAX_TEXT_BYTES) -> dict:
    violations: list[str] = []
    folded: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for d in list(dirnames):
            dp = Path(dirpath) / d
            if dp.is_symlink():
                violations.append(f"symlink:{dp.relative_to(root).as_posix()}")
                dirnames.remove(d)
        for name in filenames:
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink():
                violations.append(f"symlink:{rel}")
                continue
            if rel.casefold() in folded:
                violations.append(f"case-collision:{rel}")
            folded.add(rel.casefold())
            if path.suffix.lower() in FORBIDDEN_EXTENSIONS:
                violations.append(f"forbidden-extension:{rel}")
            try:
                if path.stat().st_size > max_text_bytes:
                    continue
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for term in FORBIDDEN_TERMS:
                if term in text:
                    violations.append(f"sensitive-text:{rel}:{term}")
            if PEM_RE.search(text):
                violations.append(f"sensitive-text:{rel}:PEM_PRIVATE_KEY")
            if JWT_RE.search(text):
                violations.append(f"sensitive-text:{rel}:JWT")
    return {"status": "ok" if not violations else "fail", "violations": violations, "files": len(folded)}

