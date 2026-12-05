from __future__ import annotations

import struct
from pathlib import Path

MH_MAGIC_64 = 0xFEEDFACF
CPU_TYPE_ARM64 = 0x0100000C
LC_ENCRYPTION_INFO_64 = 0x2C


def inspect_macho(path: Path) -> dict:
    """Inspect only the public 64-bit Mach-O header and encryption command."""
    data = path.read_bytes()
    if len(data) < 32:
        raise ValueError("Mach-O header is truncated")
    magic, cputype, _cpusubtype, _filetype, ncmds, sizeofcmds, _flags, _reserved = struct.unpack_from("<8I", data)
    if magic != MH_MAGIC_64 or cputype != CPU_TYPE_ARM64:
        raise ValueError("unsupported Mach-O architecture")
    cursor = 32
    encrypted = None
    for _ in range(ncmds):
        if cursor + 8 > len(data):
            raise ValueError("Mach-O load command is truncated")
        cmd, cmdsize = struct.unpack_from("<2I", data, cursor)
        if cmdsize < 8 or cursor + cmdsize > len(data):
            raise ValueError("invalid Mach-O load command size")
        if cmd == LC_ENCRYPTION_INFO_64:
            if cmdsize < 24:
                raise ValueError("truncated LC_ENCRYPTION_INFO_64")
            encrypted = struct.unpack_from("<I", data, cursor + 16)[0]
        cursor += cmdsize
    if cursor != 32 + sizeofcmds:
        raise ValueError("Mach-O load-command span mismatch")
    if encrypted is None:
        raise ValueError("LC_ENCRYPTION_INFO_64 is missing")
    return {"status": "ok" if encrypted == 0 else "encrypted", "arch": "arm64", "cryptid": encrypted}
