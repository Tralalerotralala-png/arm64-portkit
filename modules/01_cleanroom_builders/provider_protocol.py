from __future__ import annotations

import hashlib
import json
from pathlib import Path

SHELL_ENTRYPOINTS = {"sh", "bash", "zsh", "cmd", "cmd.exe", "powershell", "pwsh", "python", "python.exe"}


def request_id(request: dict) -> str:
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def validate_result(request: dict, result: dict) -> None:
    if result.get("request_sha256") != request_id(request):
        raise ValueError("provider result is not bound to this request")
    if result.get("status") != "ok" or not isinstance(result.get("output_sha256"), str):
        raise ValueError("provider result is incomplete")
    command = result.get("command", [])
    if not isinstance(command, list) or not command or any(
        Path(str(arg)).name.lower() in SHELL_ENTRYPOINTS or
        Path(str(arg)).suffix.lower() in {".bat", ".cmd", ".ps1", ".sh"}
        for arg in command
    ):
        raise ValueError("shell entrypoints are not accepted")

