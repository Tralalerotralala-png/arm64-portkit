from __future__ import annotations

import json
from pathlib import Path
import struct
import zipfile

_ALLOWED_DT_NEEDED = {"libc.so", "libdl.so", "liblog.so", "libm.so", "libandroid.so"}
_PT_LOAD = 1
_PT_DYNAMIC = 2
_PT_GNU_RELRO = 0x6474E552
_DT_NULL = 0
_DT_NEEDED = 1
_DT_STRTAB = 5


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
    if not needed.issubset(_ALLOWED_DT_NEEDED):
        raise ValueError("unexpected DT_NEEDED dependency")
    return {"status": "ok", "arch": data["arch"], "alignments": alignments,
            "gnu_relro": True, "dt_needed": sorted(needed)}


def _read_cstr(buf: bytes, offset: int) -> str:
    if offset < 0 or offset >= len(buf):
        raise ValueError("ELF string table offset out of bounds")
    end = buf.find(b"\x00", offset)
    if end == -1:
        raise ValueError("unterminated ELF string table entry")
    return buf[offset:end].decode("utf-8", errors="replace")


def audit_elf_binary(path: Path, *, allowed_needed: set[str] | None = None) -> dict:
    """Parse a real little-endian ELF64 AArch64 binary without external tools."""
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("file is not an ELF binary")
    if data[4] != 2 or data[5] != 1:
        raise ValueError("only little-endian ELF64 binaries are supported")
    e_machine = struct.unpack_from("<H", data, 18)[0]
    if e_machine != 183:
        raise ValueError("ELF machine architecture is not AArch64")
    e_phoff = struct.unpack_from("<Q", data, 32)[0]
    e_phentsize = struct.unpack_from("<H", data, 54)[0]
    e_phnum = struct.unpack_from("<H", data, 56)[0]
    if e_phentsize < 56 or e_phoff + e_phentsize * e_phnum > len(data):
        raise ValueError("ELF program headers are truncated")

    load_segments: list[tuple[int, int, int]] = []
    alignments: list[int] = []
    has_relro = False
    dynamic_span: tuple[int, int] | None = None
    for idx in range(e_phnum):
        off = e_phoff + idx * e_phentsize
        p_type, _p_flags, p_offset, p_vaddr, _p_paddr, p_filesz, _p_memsz, p_align = struct.unpack_from(
            "<IIQQQQQQ", data, off
        )
        if p_type == _PT_LOAD:
            if p_align not in {4096, 16384}:
                raise ValueError("unsupported PT_LOAD alignment")
            alignments.append(int(p_align))
            load_segments.append((p_vaddr, p_offset, p_filesz))
        elif p_type == _PT_GNU_RELRO:
            has_relro = True
        elif p_type == _PT_DYNAMIC:
            dynamic_span = (p_offset, p_filesz)

    if not alignments:
        raise ValueError("ELF binary has no PT_LOAD segments")
    if not has_relro:
        raise ValueError("GNU_RELRO is required")

    def _vaddr_to_offset(vaddr: int) -> int | None:
        for seg_vaddr, seg_off, seg_size in load_segments:
            if seg_vaddr <= vaddr < seg_vaddr + seg_size:
                return seg_off + (vaddr - seg_vaddr)
        return None

    needed: list[str] = []
    if dynamic_span is not None:
        dyn_off, dyn_size = dynamic_span
        if dyn_off + dyn_size > len(data):
            raise ValueError("ELF dynamic section is truncated")
        needed_offsets: list[int] = []
        strtab_vaddr: int | None = None
        for pos in range(dyn_off, dyn_off + dyn_size - (dyn_size % 16), 16):
            d_tag, d_val = struct.unpack_from("<qQ", data, pos)
            if d_tag == _DT_NULL:
                break
            if d_tag == _DT_NEEDED:
                needed_offsets.append(d_val)
            elif d_tag == _DT_STRTAB:
                strtab_vaddr = d_val
        if needed_offsets:
            if strtab_vaddr is None:
                raise ValueError("ELF DT_NEEDED entries present without DT_STRTAB")
            strtab_off = _vaddr_to_offset(strtab_vaddr)
            if strtab_off is None:
                raise ValueError("ELF DT_STRTAB address is not mapped by PT_LOAD")
            for name_off in needed_offsets:
                needed.append(_read_cstr(data, strtab_off + name_off))

    allowed = _ALLOWED_DT_NEEDED if allowed_needed is None else allowed_needed
    unexpected = sorted(set(needed) - allowed)
    if unexpected:
        raise ValueError(f"unexpected DT_NEEDED dependency: {', '.join(unexpected)}")
    return {"status": "ok", "arch": "aarch64", "alignments": alignments,
            "gnu_relro": True, "dt_needed": sorted(set(needed))}


def _normalize_tag(tag: str) -> str:
    cleaned = tag.strip()
    if not cleaned:
        raise ValueError("expected_tag must not be empty")
    return cleaned[1:] if cleaned.startswith(("v", "V")) and len(cleaned) > 1 and cleaned[1].isdigit() else cleaned


def audit_release_parity(expected_tag: str, assets: list[dict]) -> dict:
    """Fail closed when release assets drift from the expected Git tag or versionCode."""
    expected_version = _normalize_tag(expected_tag)
    if not assets:
        raise ValueError("at least one release asset record is required")

    mismatches: list[str] = []
    version_codes: set[int] = set()
    checked: list[dict] = []
    for raw in assets:
        name = str(raw.get("name", "")).strip()
        if not name:
            raise ValueError("release asset name is required")
        asset_version = _normalize_tag(str(raw.get("version", "")))
        badge_raw = str(raw.get("badge", "")).strip()
        if not badge_raw:
            mismatches.append(f"{name}:missing-badge")
        else:
            badge_version = _normalize_tag(badge_raw)
            if badge_version != expected_version:
                mismatches.append(f"{name}:badge={badge_version}!=tag={expected_version}")
        if asset_version != expected_version:
            mismatches.append(f"{name}:version={asset_version}!=tag={expected_version}")
        code = raw.get("version_code")
        if code is not None:
            if not isinstance(code, int) or isinstance(code, bool) or code <= 0:
                raise ValueError(f"{name}:version_code must be a positive integer")
            version_codes.add(code)
        checked.append({
            "name": Path(name).name,
            "version": asset_version,
            "badge": _normalize_tag(badge_raw) if badge_raw else "",
            "version_code": code,
        })

    if len(version_codes) > 1:
        mismatches.append(f"version_code_mismatch:{sorted(version_codes)}")
    if mismatches:
        raise ValueError("release parity failed: " + "; ".join(mismatches))
    return {
        "status": "ok",
        "expected_tag": expected_tag.strip(),
        "expected_version": expected_version,
        "assets": checked,
        "version_codes": sorted(version_codes),
    }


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
                      require_zip64: bool = False, require_alignment: int | None = None) -> dict:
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
            if require_alignment and info.header_offset % require_alignment:
                raise ValueError("ZIP member header is not aligned")
    return {"status": "ok", "members": len(names), "zip64": zip64}


def audit_classic_zip(path: Path, *, alignment: int = 4) -> dict:
    """Require a classic (non-Zip64) archive and aligned local-file headers."""
    try:
        result = audit_zip_members(path, require_classic_zip=True, require_alignment=alignment)
    except (zipfile.LargeZipFile, ValueError) as exc:
        raise ValueError(str(exc)) from exc
    return {**result, "classic_zip": True, "alignment": alignment}


def adb_receipt(package: str, events: list[dict]) -> dict:
    """Normalize ADB QA events while intentionally discarding serial numbers."""
    return {"status": "ok", "package": Path(package).name,
            "events": [{"name": str(e.get("name", "")), "status": str(e.get("status", ""))} for e in events],
            "serial": "REDACTED"}


def qa_receipt(package: str, expected_sha256: str, window_seconds: int) -> dict:
    safe_package = Path(package).name
    return {"status": "not-run", "package": safe_package, "expected_sha256": expected_sha256,
            "window_seconds": int(window_seconds), "device_test_observed": False,
            "serial": "REDACTED", "redaction": "device identifiers are never recorded"}
