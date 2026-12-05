from __future__ import annotations

import json
from pathlib import Path
import zipfile


def audit_zip_members(path: str | Path, require_classic_zip: bool = False) -> dict:
    source = Path(path)
    with zipfile.ZipFile(source) as archive:
        members = archive.infolist()
        names = [item.filename for item in members]
        if len({name.casefold() for name in names}) != len(names):
            raise ValueError("case-colliding ZIP member")
        if require_classic_zip and any(item.file_size >= (1 << 32) or item.header_offset >= (1 << 32) for item in members):
            raise ValueError("Zip64 member exceeds classic ZIP limits")
        return {"status": "ok", "members": len(members), "zip64": any(item.extra for item in members)}


def receipt(**values) -> str:
    return json.dumps({"status": "ok", **values}, sort_keys=True)

