from __future__ import annotations

import json
from pathlib import Path
import zipfile


def audit_elf_fixture(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("arch") != "aarch64" or not data.get("pt_load_alignments"):
        raise ValueError("fixture is not an ARM64 ELF audit record")
    alignments = [int(x) for x in data["pt_load_alignments"]]
    if any(x not in {4096, 16384} for x in alignments):
        raise ValueError("unsupported PT_LOAD alignment")
    return {"status": "ok", "arch": data["arch"], "alignments": alignments}


def audit_apk_payload(path: Path) -> dict:
    forbidden = ("save", "credential", "private-key")
    with zipfile.ZipFile(path) as archive:
        names = [item.filename for item in archive.infolist()]
    bad = [name for name in names if any(word in name.casefold() for word in forbidden)]
    if bad:
        raise ValueError("forbidden payload member")
    return {"status": "ok", "members": len(names)}


def qa_receipt(package: str, expected_sha256: str, window_seconds: int) -> dict:
    return {"status": "not-run", "package": package, "expected_sha256": expected_sha256,
            "window_seconds": window_seconds, "device_test_observed": False}

