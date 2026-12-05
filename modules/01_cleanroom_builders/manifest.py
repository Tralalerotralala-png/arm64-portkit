from __future__ import annotations

import hashlib
import json
from pathlib import Path


def verify_manifest(path: Path, root: Path) -> dict:
    """Verify a provider-v1 path/size/SHA-256 manifest without executing files."""
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate manifest key")
            result[key] = value
        return result
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    if data.get("protocol") != 1 or not isinstance(data.get("files"), list):
        raise ValueError("unsupported provider manifest")
    seen = set()
    for item in data["files"]:
        name = str(item.get("path", ""))
        if not name or name in seen or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("unsafe or duplicate manifest path")
        seen.add(name)
        target = root / name
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if int(item.get("bytes", -1)) != target.stat().st_size or digest != str(item.get("sha256", "")).lower():
            raise ValueError("manifest digest mismatch")
    return {"status": "ok", "protocol": 1, "files": len(seen)}
