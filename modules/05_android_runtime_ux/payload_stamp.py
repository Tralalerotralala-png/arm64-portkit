from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile


def index_id(index_bytes: bytes) -> str:
    return hashlib.sha256(index_bytes).hexdigest()


def load_stamp(path: Path, expected_index: str, count: int) -> list[dict] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("index_sha256") != expected_index or len(data.get("files", [])) != count:
            return None
        return data["files"]
    except (OSError, ValueError, TypeError, KeyError):
        return None


def write_stamp(path: Path, index_sha256: str, files: list[dict]) -> None:
    payload = json.dumps({"index_sha256": index_sha256, "files": files}, sort_keys=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        tmp.write(payload)
        temporary = Path(tmp.name)
    temporary.replace(path)

