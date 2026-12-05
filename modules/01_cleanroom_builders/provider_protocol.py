from __future__ import annotations

import hashlib
import json
from pathlib import Path


def request_id(request: dict) -> str:
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def validate_result(request: dict, result: dict) -> None:
    if result.get("request_sha256") != request_id(request):
        raise ValueError("provider result is not bound to this request")
    if result.get("status") != "ok" or not isinstance(result.get("output_sha256"), str):
        raise ValueError("provider result is incomplete")
    if any(str(arg).lower().endswith((".bat", ".cmd", ".ps1", ".sh")) for arg in result.get("command", [])):
        raise ValueError("shell entrypoints are not accepted")

