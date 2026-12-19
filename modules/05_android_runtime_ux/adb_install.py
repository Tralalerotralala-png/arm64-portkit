from __future__ import annotations

from pathlib import Path
import re

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_REMOTE_DIR_RE = re.compile(r"^/[A-Za-z0-9._/-]+$")


def validate_remote_apk_path(remote_dir: str, apk_name: str) -> str:
    """Validate and return a safe remote Android staging path for an APK."""
    if not _SAFE_REMOTE_DIR_RE.fullmatch(remote_dir) or ".." in Path(remote_dir).parts:
        raise ValueError("unsafe remote directory")
    if not _SAFE_NAME_RE.fullmatch(apk_name) or not apk_name.lower().endswith(".apk"):
        raise ValueError("unsafe APK filename")
    return f"{remote_dir.rstrip('/')}/{apk_name}"


def build_large_apk_install_commands(
    local_apk: str | Path,
    *,
    remote_dir: str = "/data/local/tmp",
    serial: str | None = None,
    adb_bin: str = "adb",
) -> list[list[str]]:
    """Build shell-free argv sequences for large-APK USB install via push + pm install -r.

    Preferring ``adb push`` followed by ``pm install -r`` avoids ``adb install``
    streaming timeouts on archives larger than 2 GiB.
    """
    apk_path = Path(local_apk)
    remote_apk = validate_remote_apk_path(remote_dir, apk_path.name)
    prefix = [adb_bin]
    if serial is not None:
        cleaned = serial.strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("invalid adb serial")
        prefix.extend(["-s", cleaned])
    return [
        [*prefix, "push", str(apk_path), remote_apk],
        [*prefix, "shell", "pm", "install", "-r", remote_apk],
        [*prefix, "shell", "rm", "-f", remote_apk],
    ]
