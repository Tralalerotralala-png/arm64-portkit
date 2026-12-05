from __future__ import annotations

import json
from pathlib import Path
import zipfile


def _has_zip64_end_record(path: Path) -> bool:
    with path.open("rb") as stream:
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(max(0, size - 65557))
        return b"PK\x06\x06" in stream.read()


def audit_elf_fixture(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("arch") != "aarch64" or not data.get("pt_load_alignments"):
        raise ValueError("fixture is not an ARM64 ELF audit record")
    alignments = [int(x) for x in data["pt_load_alignments"]]
    if any(x not in {4096, 16384} for x in alignments):
        raise ValueError("unsupported PT_LOAD alignment")
    if data.get("gnu_relro") is not True:
        raise ValueError("GNU_RELRO is required")
    needed = set(data.get("dt_needed", []))
    allowed = {"libc.so", "libdl.so", "liblog.so", "libm.so", "libandroid.so"}
    if not needed.issubset(allowed):
        raise ValueError("unexpected DT_NEEDED dependency")
    return {"status": "ok", "arch": data["arch"], "alignments": alignments,
            "gnu_relro": True, "dt_needed": sorted(needed)}


def audit_apk_payload(path: Path) -> dict:
    forbidden = ("save", "credential", "private-key")
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
    bad = [name for name in names if any(word in name.casefold() for word in forbidden)]
    if bad:
        raise ValueError("forbidden payload member")
    return {"status": "ok", "members": len(names),
            "zip64": _has_zip64_end_record(path) or any(item.file_size >= 2**32 or item.compress_size >= 2**32 for item in infos),
            "stored_media": sum(item.compress_type == zipfile.ZIP_STORED for item in infos)}


def audit_zip_members(path: Path, *, require_classic_zip: bool = False,
                      require_zip64: bool = False) -> dict:
    """Audit ZIP member names and compression without extracting the archive."""
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        if len({name.casefold() for name in names}) != len(names):
            raise ValueError("duplicate ZIP member")
        zip64 = _has_zip64_end_record(path) or any(item.file_size >= 2**32 or item.compress_size >= 2**32 for item in infos)
        if require_classic_zip and zip64:
            raise ValueError("Zip64 member where classic ZIP is required")
        if require_zip64 and not zip64:
            raise ValueError("Zip64 member is required")
        for info in infos:
            if info.filename.startswith("/") or ".." in Path(info.filename).parts:
                raise ValueError("unsafe ZIP member path")
    return {"status": "ok", "members": len(names), "zip64": zip64}


def qa_receipt(package: str, expected_sha256: str, window_seconds: int) -> dict:
    safe_package = Path(package).name
    return {"status": "not-run", "package": safe_package, "expected_sha256": expected_sha256,
            "window_seconds": int(window_seconds), "device_test_observed": False,
            "serial": "REDACTED", "redaction": "device identifiers are never recorded"}

