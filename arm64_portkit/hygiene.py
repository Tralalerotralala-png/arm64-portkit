from __future__ import annotations

import re
from pathlib import Path

FORBIDDEN_EXTENSIONS = {".apk", ".ipa", ".dmg", ".so", ".dll", ".dylib", ".keystore", ".jks", ".pem", ".p12", ".pfx", ".ab", ".assets"}
FORBIDDEN_TERMS = ("C:" + "\\Users\\", "/" + "Users/", "/" + "home/", "e" + "yJ", "BEGIN " + "PRIVATE KEY")


def scan_tree(root: Path) -> dict:
    violations: list[str] = []
    folded: set[str] = set()
    for path in root.rglob("*"):
        if ".git" in path.parts:
            continue
        if path.is_symlink():
            violations.append(f"symlink:{path.relative_to(root).as_posix()}")
            continue
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel.casefold() in folded:
            violations.append(f"case-collision:{rel}")
        folded.add(rel.casefold())
        if path.suffix.lower() in FORBIDDEN_EXTENSIONS:
            violations.append(f"forbidden-extension:{rel}")
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for term in FORBIDDEN_TERMS:
            if term in text:
                violations.append(f"sensitive-text:{rel}:{term}")
    return {"status": "ok" if not violations else "fail", "violations": violations, "files": len(folded)}

