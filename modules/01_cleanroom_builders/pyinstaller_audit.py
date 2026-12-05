from __future__ import annotations

from pathlib import Path
import zipfile


def audit_onedir(path: Path) -> dict:
    """Audit a PyInstaller --onedir tree without executing its contents."""
    root = path.resolve()
    if not root.is_dir():
        raise ValueError("onedir output is not a directory")
    members = [p for p in root.rglob("*") if p.is_file()]
    names = {p.relative_to(root).as_posix() for p in members}
    if not any(name.endswith(".pyc") for name in names):
        raise ValueError("onedir output has no Python payload")
    forbidden = {".ipa", ".dmg", ".so", ".dll", ".apk"}
    bad = [name for name in names if Path(name).suffix.lower() in forbidden]
    if bad:
        raise ValueError(f"forbidden bundled artifact: {bad[0]}")
    return {"status": "ok", "members": len(members), "mode": "onedir"}


def audit_archive(path: Path) -> dict:
    """Reject a one-file archive when it contains a donor or native payload."""
    with zipfile.ZipFile(path) as archive:
        names = [item.filename for item in archive.infolist()]
    if any(Path(name).suffix.lower() in {".ipa", ".dmg", ".so", ".dll"} for name in names):
        raise ValueError("archive contains a donor/native binary")
    return {"status": "ok", "members": len(names), "mode": "archive"}
