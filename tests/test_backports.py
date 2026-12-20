from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

from arm64_portkit.qa import audit_elf_binary, audit_release_parity
from arm64_portkit.shaders import ShaderError, translate_cached, translator_fingerprint

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules/05_android_runtime_ux"))
import adb_install  # noqa: E402
import controller_bridge  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules/06_build_verify_qa"))
import qa as mod06_qa  # noqa: E402


def _synthetic_arm64_elf(*, align: int = 16384, include_relro: bool = True, needed: list[str] | None = None) -> bytes:
    """Build a minimal valid little-endian ELF64 AArch64 image in memory."""
    strtab = b"\x00"
    offsets: list[int] = []
    for name in (needed or []):
        offsets.append(len(strtab))
        strtab += name.encode("utf-8") + b"\x00"
    dyn_entries = []
    if offsets:
        dyn_entries.append((5, 0x200))  # DT_STRTAB
        for off in offsets:
            dyn_entries.append((1, off))  # DT_NEEDED
    dyn_entries.append((0, 0))  # DT_NULL
    dyn_bytes = b"".join(struct.pack("<qQ", tag, val) for tag, val in dyn_entries)

    ph_count = 1 + int(include_relro) + int(bool(offsets))
    ehdr = bytearray(64)
    ehdr[:4] = b"\x7fELF"
    ehdr[4:6] = b"\x02\x01"
    ehdr[6] = 1
    struct.pack_into("<HHIQQQIHHHHHH", ehdr, 16, 3, 183, 1, 0, 64, 0, 0, 64, 56, ph_count, 0, 0, 0)

    phdrs = bytearray()
    # PT_LOAD covering file offset 0..0x400 mapped at vaddr 0..0x400
    phdrs += struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, 0x400, 0x400, align)
    if include_relro:
        phdrs += struct.pack("<IIQQQQQQ", 0x6474E552, 4, 0x100, 0x100, 0x100, 0x100, 0x100, 8)
    if offsets:
        phdrs += struct.pack("<IIQQQQQQ", 2, 6, 0x300, 0x300, 0x300, len(dyn_bytes), len(dyn_bytes), 8)

    image = bytearray(0x400)
    image[:64] = ehdr
    image[64:64 + len(phdrs)] = phdrs
    image[0x200:0x200 + len(strtab)] = strtab
    image[0x300:0x300 + len(dyn_bytes)] = dyn_bytes
    return bytes(image)


class BackportTests(unittest.TestCase):
    def test_release_parity_accepts_matching_assets(self):
        result = audit_release_parity("v1.1.3", [
            {"name": "builder-win.zip", "version": "1.1.3", "badge": "v1.1.3", "version_code": 113},
            {"name": "builder-android.apk", "version": "v1.1.3", "badge": "1.1.3", "version_code": 113},
        ])
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["expected_version"], "1.1.3")
        self.assertEqual(result["version_codes"], [113])

    def test_release_parity_rejects_badge_and_code_drift(self):
        with self.assertRaises(ValueError):
            audit_release_parity("v1.1.3", [
                {"name": "builder-win.zip", "version": "1.1.2", "badge": "1.1.2", "version_code": 112},
                {"name": "builder-android.apk", "version": "1.1.3", "badge": "1.0.1", "version_code": 101},
            ])

    def test_real_elf64_binary_audit(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "libgood.bin"
            good.write_bytes(_synthetic_arm64_elf(align=16384, include_relro=True, needed=["libc.so", "liblog.so"]))
            result = audit_elf_binary(good)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["dt_needed"], ["libc.so", "liblog.so"])

            no_relro = Path(td) / "libnorelro.bin"
            no_relro.write_bytes(_synthetic_arm64_elf(include_relro=False))
            with self.assertRaises(ValueError):
                audit_elf_binary(no_relro)

            bad_dep = Path(td) / "libbaddep.bin"
            bad_dep.write_bytes(_synthetic_arm64_elf(needed=["libc.so", "libunknown.so"]))
            with self.assertRaises(ValueError):
                audit_elf_binary(bad_dep)

    def test_mod06_zip64_ignores_benign_extra_field(self):
        with tempfile.TemporaryDirectory() as td:
            archive = Path(td) / "classic.zip"
            info = zipfile.ZipInfo("assets/sample.txt")
            info.extra = b"\x55\x54\x05\x00\x01\x00\x00\x00\x00"  # benign UT timestamp extra
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr(info, b"hello")
            result = mod06_qa.audit_zip_members(archive, require_classic_zip=True)
            self.assertEqual(result["status"], "ok")
            self.assertFalse(result["zip64"])

    def test_shader_fingerprint_and_concurrent_cache(self):
        fp1 = translator_fingerprint()
        fp2 = translator_fingerprint()
        self.assertEqual(len(fp1), 64)
        self.assertEqual(fp1, fp2)
        src = "fragment float4 main(){ return float4(1.0); }"
        with tempfile.TemporaryDirectory() as td:
            cache = Path(td)
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda _: translate_cached(src, cache, "fragment"), range(16)))
            outputs = {out for out, _hit in results}
            self.assertEqual(len(outputs), 1)
            self.assertTrue(any(hit for _out, hit in results))
            out_invalidated, hit_invalidated = translate_cached(src, cache, "fragment", fingerprint="0" * 64)
            self.assertFalse(hit_invalidated)
            self.assertIn("#version 300 es", out_invalidated)
            with self.assertRaises(ShaderError):
                translate_cached(src, cache, "geometry")

    def test_large_apk_adb_install_commands(self):
        cmds = adb_install.build_large_apk_install_commands("/tmp/app-release.apk", serial="DEV123")
        self.assertEqual(cmds[0], ["adb", "-s", "DEV123", "push", str(Path("/tmp/app-release.apk")), "/data/local/tmp/app-release.apk"])
        self.assertEqual(cmds[1], ["adb", "-s", "DEV123", "shell", "pm", "install", "-r", "/data/local/tmp/app-release.apk"])
        self.assertEqual(cmds[2], ["adb", "-s", "DEV123", "shell", "rm", "-f", "/data/local/tmp/app-release.apk"])
        with self.assertRaises(ValueError):
            adb_install.validate_remote_apk_path("/data/local/tmp", "../bad.apk")
        with self.assertRaises(ValueError):
            adb_install.validate_remote_apk_path("/data/local/tmp;rm", "app.apk")

    def test_controller_action_table_and_glyph_metrics(self):
        table = controller_bridge.normalize_action_table([
            {"action_id": "confirm", "label": "Confirm", "code": 0},
            {"action_id": "cancel", "label": "Cancel", "code": 1},
        ])
        self.assertEqual(len(table), 2)
        with self.assertRaises(ValueError):
            controller_bridge.normalize_action_table([{"action_id": "jump", "label": "   ", "code": 0}])
        with self.assertRaises(ValueError):
            controller_bridge.normalize_action_table([
                {"action_id": "jump", "label": "Jump", "code": 0},
                {"action_id": "JUMP", "label": "Jump 2", "code": 1},
            ])
        metrics = controller_bridge.supersampled_glyph_metrics(32, scale=4)
        self.assertEqual(metrics["raster_px"], 128)
        self.assertEqual(metrics["mip_levels"], 3)
        with self.assertRaises(ValueError):
            controller_bridge.supersampled_glyph_metrics(32, scale=3)
