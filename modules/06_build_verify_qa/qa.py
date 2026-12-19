from __future__ import annotations

import json
from pathlib import Path
import zipfile

from arm64_portkit.qa import _has_zip64_end_record


def audit_zip_members(path: str | Path, require_classic_zip: bool = False) -> dict:
    source = Path(path)
    with zipfile.ZipFile(source) as archive:
        members = archive.infolist()
        names = [item.filename for item in members]
        if len({name.casefold() for name in names}) != len(names):
            raise ValueError("case-colliding ZIP member")
        zip64 = _has_zip64_end_record(source) or any(
            item.file_size >= (1 << 32)
            or item.compress_size >= (1 << 32)
            or item.header_offset >= (1 << 32)
            for item in members
        )
        if require_classic_zip and zip64:
            raise ValueError("Zip64 member exceeds classic ZIP limits")
        return {"status": "ok", "members": len(members), "zip64": zip64}


def receipt(**values) -> str:
    return json.dumps({"status": "ok", **values}, sort_keys=True)
