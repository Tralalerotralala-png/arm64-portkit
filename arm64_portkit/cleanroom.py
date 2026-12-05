from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile


class PolicyError(ValueError):
    pass


def _strict_json(path: Path) -> dict:
    def pairs(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise PolicyError("duplicate JSON key")
            out[key] = value
        return out
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)


def load_policy(path: Path) -> dict:
    data = _strict_json(path)
    if data.get("schema") != 1 or not isinstance(data.get("framework_sha256"), list):
        raise PolicyError("unsupported policy")
    hashes = {str(x).lower() for x in data["framework_sha256"]}
    if not hashes or any(len(x) != 64 for x in hashes):
        raise PolicyError("framework identities must be SHA-256")
    metadata = str(data.get("metadata_sha256", "")).lower()
    if metadata and len(metadata) != 64:
        raise PolicyError("metadata identity must be SHA-256")
    return {
        "framework_sha256": hashes,
        "metadata_sha256": metadata,
        "max_members": int(data.get("max_members", 50000)),
        "max_ratio": float(data.get("max_ratio", 100.0)),
        "max_member_size": int(data.get("max_member_size", 2 * 1024**3)),
        "max_total_size": int(data.get("max_total_size", 8 * 1024**3)),
    }


def _safe_name(name: str) -> None:
    normalized = name.replace("\\", "/")
    p = Path(normalized)
    if p.is_absolute() or any(part in {"", ".", ".."} for part in p.parts) or ":" in normalized:
        raise PolicyError("unsafe archive path")


def inspect_archive(archive: Path, policy: dict) -> dict:
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        if len(infos) > policy["max_members"]:
            raise PolicyError("archive member limit exceeded")
        total_size = sum(max(0, i.file_size) for i in infos)
        if total_size > policy["max_total_size"]:
            raise PolicyError("archive expanded size limit exceeded")
        total = max(1, total_size)
        compressed = max(1, sum(max(0, i.compress_size) for i in infos))
        if total / compressed > policy["max_ratio"]:
            raise PolicyError("archive compression ratio exceeded")
        seen: set[str] = set()
        framework = None
        metadata = None
        for info in infos:
            _safe_name(info.filename)
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise PolicyError("symbolic links are not accepted")
            if info.file_size > policy["max_member_size"]:
                raise PolicyError("archive member size limit exceeded")
            key = info.filename.replace("\\", "/").casefold()
            if key in seen:
                raise PolicyError("duplicate archive path")
            seen.add(key)
            lower = info.filename.lower()
            if lower.endswith("/framework.bin"):
                framework = hashlib.sha256(z.read(info)).hexdigest()
            elif lower.endswith("/metadata.dat"):
                metadata = hashlib.sha256(z.read(info)).hexdigest()
    if framework not in policy["framework_sha256"]:
        raise PolicyError("framework identity rejected")
    if policy["metadata_sha256"] and metadata != policy["metadata_sha256"]:
        raise PolicyError("metadata identity rejected")
    return {"status": "ok", "framework_sha256": framework, "metadata_sha256": metadata, "members": len(infos)}

