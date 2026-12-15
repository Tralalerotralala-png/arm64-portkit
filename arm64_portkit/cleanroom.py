from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import zipfile

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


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


def _pos_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise PolicyError(f"invalid {name}")
    return value


def _pos_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PolicyError(f"invalid {name}")
    val = float(value)
    if not math.isfinite(val) or val <= 0:
        raise PolicyError(f"invalid {name}")
    return val


def load_policy(path: Path) -> dict:
    data = _strict_json(path)
    if data.get("schema") != 1 or not isinstance(data.get("framework_sha256"), list):
        raise PolicyError("unsupported policy")
    hashes = {str(x).lower() for x in data["framework_sha256"]}
    if not hashes or any(not _SHA256_RE.fullmatch(x) for x in hashes):
        raise PolicyError("framework identities must be SHA-256")
    metadata = str(data.get("metadata_sha256", "")).lower()
    if metadata and not _SHA256_RE.fullmatch(metadata):
        raise PolicyError("metadata identity must be SHA-256")
    return {
        "framework_sha256": hashes,
        "metadata_sha256": metadata,
        "max_members": _pos_int(data.get("max_members", 50000), "max_members"),
        "max_ratio": _pos_float(data.get("max_ratio", 100.0), "max_ratio"),
        "max_member_size": _pos_int(data.get("max_member_size", 2 * 1024**3), "max_member_size"),
        "max_total_size": _pos_int(data.get("max_total_size", 8 * 1024**3), "max_total_size"),
    }


def _safe_name(name: str) -> None:
    normalized = name.replace("\\", "/")
    p = Path(normalized)
    if p.is_absolute() or any(part in {"", ".", ".."} for part in p.parts) or ":" in normalized:
        raise PolicyError("unsafe archive path")


def _stream_sha256(z: zipfile.ZipFile, info: zipfile.ZipInfo, max_bytes: int) -> tuple[str, int]:
    digest = hashlib.sha256()
    read_bytes = 0
    with z.open(info, "r") as fp:
        while chunk := fp.read(1024 * 1024):
            read_bytes += len(chunk)
            if read_bytes > max_bytes:
                raise PolicyError("archive member size limit exceeded")
            digest.update(chunk)
    return digest.hexdigest(), read_bytes


def inspect_archive(archive: Path, policy: dict) -> dict:
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        if len(infos) > policy["max_members"]:
            raise PolicyError("archive member limit exceeded")
        header_total = sum(max(0, i.file_size) for i in infos)
        if header_total > policy["max_total_size"]:
            raise PolicyError("archive expanded size limit exceeded")
        compressed = max(1, sum(max(0, i.compress_size) for i in infos))
        if max(1, header_total) / compressed > policy["max_ratio"]:
            raise PolicyError("archive compression ratio exceeded")
        seen: set[str] = set()
        framework = None
        metadata = None
        actual_total = 0
        for info in infos:
            _safe_name(info.filename)
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise PolicyError("symbolic links are not accepted")
            if info.file_size > policy["max_member_size"]:
                raise PolicyError("archive member size limit exceeded")
            norm = info.filename.replace("\\", "/")
            key = norm.casefold()
            if key in seen:
                raise PolicyError("duplicate archive path")
            seen.add(key)
            lower = norm.lower()
            is_framework = lower == "framework.bin" or lower.endswith("/framework.bin")
            is_metadata = lower == "metadata.dat" or lower.endswith("/metadata.dat")
            if is_framework or is_metadata:
                if is_framework and framework is not None:
                    raise PolicyError("duplicate framework.bin")
                if is_metadata and metadata is not None:
                    raise PolicyError("duplicate metadata.dat")
                remaining = policy["max_total_size"] - actual_total
                member_cap = min(policy["max_member_size"], max(0, remaining))
                digest, read_bytes = _stream_sha256(z, info, member_cap)
                actual_total += read_bytes
                if actual_total / compressed > policy["max_ratio"]:
                    raise PolicyError("archive compression ratio exceeded")
                if is_framework:
                    framework = digest
                else:
                    metadata = digest
    if framework not in policy["framework_sha256"]:
        raise PolicyError("framework identity rejected")
    if policy["metadata_sha256"] and metadata != policy["metadata_sha256"]:
        raise PolicyError("metadata identity rejected")
    return {"status": "ok", "framework_sha256": framework, "metadata_sha256": metadata, "members": len(infos)}

