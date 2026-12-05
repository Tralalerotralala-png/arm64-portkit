from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from arm64_portkit.cleanroom import PolicyError, inspect_archive, load_policy
from arm64_portkit.hygiene import scan_tree
from arm64_portkit.qa import adb_receipt, audit_apk_payload, audit_classic_zip, audit_zip_members, qa_receipt
from arm64_portkit.shaders import ShaderError, convert_compute_text, convert_pair, convert_text
from arm64_portkit.modules_05_android_runtime_ux import stamp_payload

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules/02_arm64_recomp_rt"))
import llsc_rewriter  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules/01_cleanroom_builders"))
import provider_protocol  # noqa: E402
import pyinstaller_audit  # noqa: E402
import macho  # noqa: E402
import manifest  # noqa: E402


class DepthTests(unittest.TestCase):
    def _policy(self, root: Path, framework: bytes = b"f") -> Path:
        fp = hashlib.sha256(framework).hexdigest()
        p = root / "policy.json"
        p.write_text(json.dumps({"schema": 1, "framework_sha256": [fp],
                                 "metadata_sha256": hashlib.sha256(b"m").hexdigest(),
                                 "max_members": 3, "max_ratio": 1000,
                                 "max_member_size": 64, "max_total_size": 128}), encoding="utf-8")
        return p

    def _archive(self, root: Path) -> Path:
        path = root / "input.zip"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("Payload/App/framework.bin", b"f")
            z.writestr("Payload/App/metadata.dat", b"m")
        return path

    def test_cleanroom_traversal(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); path = root / "bad.zip"
            with zipfile.ZipFile(path, "w") as z: z.writestr("../escape", b"x")
            with self.assertRaises(PolicyError): inspect_archive(path, load_policy(self._policy(root)))

    def test_cleanroom_duplicate_casefold(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); path = root / "dup.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("Payload/A", b"x"); z.writestr("payload/a", b"y")
            with self.assertRaises(PolicyError): inspect_archive(path, load_policy(self._policy(root)))

    def test_cleanroom_member_limit(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); path = root / "many.zip"
            with zipfile.ZipFile(path, "w") as z:
                for n in range(4): z.writestr(f"x{n}", b"x")
            with self.assertRaises(PolicyError): inspect_archive(path, load_policy(self._policy(root)))

    def test_cleanroom_size_limit(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); path = root / "large.zip"
            with zipfile.ZipFile(path, "w") as z: z.writestr("Payload/App/framework.bin", b"f" * 65)
            with self.assertRaises(PolicyError): inspect_archive(path, load_policy(self._policy(root)))

    def test_cleanroom_symlink_mode(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); path = root / "link.zip"
            info = zipfile.ZipInfo("Payload/App/framework.bin")
            info.external_attr = (0o120777 << 16)
            with zipfile.ZipFile(path, "w") as z: z.writestr(info, b"f")
            with self.assertRaises(PolicyError): inspect_archive(path, load_policy(self._policy(root)))

    def test_cleanroom_valid(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertEqual(inspect_archive(self._archive(root), load_policy(self._policy(root)))["status"], "ok")

    def test_shader_graphics_rules(self):
        out = convert_text("fragment float4 main(){ return float4(1); }")
        for token in ("#version 300 es", "vec4", "portkit_safe_rsqrt"): self.assertIn(token, out)

    def test_shader_stage_validation(self):
        with self.assertRaises(ShaderError): convert_text("float4 x;", "compute")

    def test_shader_hlslcc_rules(self):
        source = "#define UNITY_LOCATION(x)\nthread float4 main(){ return _sel(true, float4(1), float4(0)); }"
        out = convert_text(source, "vertex")
        self.assertNotIn("UNITY_LOCATION", out); self.assertNotIn("thread float", out)
        self.assertIn("portkit_sel", out); self.assertIn("isnan", out); self.assertIn("portkit_unflip_y", out)

    def test_shader_pair_is_all_or_nothing(self):
        vertex, fragment = convert_pair("float4 v;", "float4 f;")
        self.assertIn("#version 300 es", vertex); self.assertIn("#version 300 es", fragment)
        with self.assertRaises(ShaderError): convert_pair("unsupported", "float4 f;")

    def test_shader_fail_closed(self):
        for source in ("unsupported intrinsic", "asm(foo)", "raytracing()"):
            with self.assertRaises(ShaderError): convert_text(source)

    def test_compute_rules(self):
        out = convert_compute_text("kernel void main(){ thread_position_in_grid; threadgroup_barrier(mem_flags); atomicSub(x, y); bitfieldInsert(a,b,c,d); }")
        self.assertIn("#version 310 es", out); self.assertIn("gl_GlobalInvocationID", out); self.assertIn("barrier", out)
        self.assertIn("memoryBarrierShared", out); self.assertIn("atomicAdd", out); self.assertIn("bitfieldInsert(a, b, d, c)", out)

    def test_llsc_pair_rewrite(self):
        result = llsc_rewriter.rewrite("ldaxr x0, [x1]\n stlxr w2, x3, [x1]")
        self.assertEqual(result.pairs, 1); self.assertIn("PORTKIT_ATOMIC_PAIR", result.rewritten)

    def test_llsc_pair_variants(self):
        result = llsc_rewriter.rewrite("ldxr x0, [x1]\n stxr w2, x3, [x1]\nldxp x0, x1, [x2]\nstlxp w3, x4, x5, [x2]")
        self.assertEqual(result.pairs, 2)

    def test_llsc_clear_count(self):
        self.assertEqual(llsc_rewriter.rewrite("clrex\nclear_exclusive").clear_exclusive, 2)

    def test_zip_audit_safe(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertEqual(audit_zip_members(self._archive(root), require_classic_zip=True)["status"], "ok")

    def test_zip_audit_duplicate(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "dup.zip"
            with zipfile.ZipFile(path, "w") as z: z.writestr("A", b"x"); z.writestr("a", b"y")
            with self.assertRaises(ValueError): audit_zip_members(path)

    def test_apk_payload_rejects_save(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "p.zip"
            with zipfile.ZipFile(path, "w") as z: z.writestr("payload/save.json", b"x")
            with self.assertRaises(ValueError): audit_apk_payload(path)

    def test_apk_payload_accepts_generic(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "p.zip"
            with zipfile.ZipFile(path, "w") as z: z.writestr("payload/classes.dex", b"x")
            self.assertEqual(audit_apk_payload(path)["status"], "ok")

    def test_receipt_redacts_serial_and_path(self):
        receipt = qa_receipt("C:/private/device.apk", "a" * 64, 5)
        self.assertEqual(receipt["package"], "device.apk"); self.assertEqual(receipt["serial"], "REDACTED")

    def test_hygiene_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); target = root / "ok.txt"; target.write_text("ok")
            link = root / "link.txt"
            try: link.symlink_to(target)
            except (OSError, NotImplementedError): self.skipTest("symlinks unavailable")
            self.assertEqual(scan_tree(root)["status"], "fail")

    def test_hygiene_sensitive_text(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); (root / "note.txt").write_text("BEGIN " + "PRIVATE KEY", encoding="utf-8")
            self.assertEqual(scan_tree(root)["status"], "fail")

    def test_provider_request_binding(self):
        request = {"profile": "synthetic", "inputs": ["a"]}
        result = {"request_sha256": provider_protocol.request_id(request), "status": "ok", "output_sha256": "a" * 64, "command": ["tool"]}
        provider_protocol.validate_result(request, result)

    def test_provider_rejects_shell(self):
        request = {"profile": "synthetic"}
        result = {"request_sha256": provider_protocol.request_id(request), "status": "ok", "output_sha256": "a" * 64, "command": ["run.sh"]}
        with self.assertRaises(ValueError): provider_protocol.validate_result(request, result)

    def test_provider_rejects_unbound(self):
        with self.assertRaises(ValueError): provider_protocol.validate_result({}, {"request_sha256": "x", "status": "ok", "output_sha256": "a"})

    def test_policy_rejects_bad_hash(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "p.json"; p.write_text('{"schema":1,"framework_sha256":["bad"]}', encoding="utf-8")
            with self.assertRaises(PolicyError): load_policy(p)

    def test_policy_rejects_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "p.json"; p.write_text('{"schema":1,"schema":1,"framework_sha256":["' + "0" * 64 + '"]}', encoding="utf-8")
            with self.assertRaises(PolicyError): load_policy(p)

    def test_stamp_changes_when_size_changes(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "payload.bin"; path.write_bytes(b"a")
            first = stamp_payload(path); path.write_bytes(b"ab")
            self.assertNotEqual(first, stamp_payload(path))

    def test_stamp_is_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "payload.bin"; path.write_bytes(b"a")
            self.assertEqual(stamp_payload(path), stamp_payload(path))

    def test_audit_zip_rejects_path(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bad.zip"
            with zipfile.ZipFile(path, "w") as z: z.writestr("../bad", b"x")
            with self.assertRaises(ValueError): audit_zip_members(path)

    def test_audit_zip_requires_zip64(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError): audit_zip_members(self._archive(Path(td)), require_zip64=True)

    def test_controller_mapping_is_stable(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules/05_android_runtime_ux"))
        import controller_bridge
        self.assertEqual(controller_bridge.map_button(0), "south")
        self.assertIsNone(controller_bridge.map_button(99))

    def test_controller_deadzone(self):
        import controller_bridge
        self.assertEqual(controller_bridge.map_axis("x", 0.1), 0.0)
        self.assertEqual(controller_bridge.map_axis("x", 3.0), 1.0)

    def test_pipeline_manifest(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules/06_build_verify_qa"))
        import pipeline
        manifest = pipeline.ninja_manifest({"all": (["a.o"], ["cc", "a.c"])})
        self.assertIn("build all: portkit a.o", manifest)

    def test_receipt_uses_integer_window(self):
        self.assertEqual(qa_receipt("out.apk", "a" * 64, "7")["window_seconds"], 7)

    def test_adb_receipt_redacts_serial(self):
        result = adb_receipt("C:/tmp/out.apk", [{"name": "launch", "status": "ok", "serial": "secret"}])
        self.assertEqual(result["serial"], "REDACTED"); self.assertNotIn("secret", str(result))

    def test_classic_zip_alignment(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "classic.zip"
            with zipfile.ZipFile(path, "w", allowZip64=False) as z: z.writestr("classes.dex", b"x")
            self.assertTrue(audit_classic_zip(path)["classic_zip"])

    def test_macho_unencrypted_arm64_header(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "MachO"
            header = bytearray(32); header[:] = __import__("struct").pack("<8I", 0xFEEDFACF, 0x0100000C, 0, 2, 1, 24, 0, 0)
            command = __import__("struct").pack("<6I", 0x2C, 24, 0, 0, 0, 0)
            path.write_bytes(header + command)
            self.assertEqual(macho.inspect_macho(path)["cryptid"], 0)

    def test_macho_encrypted_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "MachO"
            header = bytearray(32); header[:] = __import__("struct").pack("<8I", 0xFEEDFACF, 0x0100000C, 0, 2, 1, 24, 0, 0)
            path.write_bytes(header + __import__("struct").pack("<6I", 0x2C, 24, 0, 0, 1, 0))
            self.assertEqual(macho.inspect_macho(path)["status"], "encrypted")

    def test_manifest_hashes_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); data = b"payload"; (root / "a.bin").write_bytes(data)
            digest = __import__("hashlib").sha256(data).hexdigest()
            p = root / "manifest.json"; p.write_text(json.dumps({"protocol": 1, "files": [{"path": "a.bin", "bytes": len(data), "sha256": digest}]}), encoding="utf-8")
            self.assertEqual(manifest.verify_manifest(p, root)["files"], 1)

    def test_manifest_rejects_duplicate_key(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); p = root / "manifest.json"; p.write_text('{"protocol":1,"protocol":1,"files":[]}', encoding="utf-8")
            with self.assertRaises(ValueError): manifest.verify_manifest(p, root)

    def test_compiler_command_selects_cache_wrapper(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules/06_build_verify_qa"))
        import pipeline
        self.assertEqual(pipeline.compiler_command(Path("a.cpp"), Path("a.o"))[0], "ccache")
        self.assertEqual(pipeline.compiler_command(Path("a.cpp"), Path("a.o"), cache="none")[0], "c++")

    def test_onedir_audit_requires_python_payload(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); (root / "tool.exe").write_bytes(b"x")
            with self.assertRaises(ValueError): pyinstaller_audit.audit_onedir(root)

    def test_onedir_audit_rejects_native_payload(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); (root / "tool.pyc").write_bytes(b"x"); (root / "native.so").write_bytes(b"x")
            with self.assertRaises(ValueError): pyinstaller_audit.audit_onedir(root)

    def test_onedir_audit_accepts_clean_tree(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); (root / "tool.pyc").write_bytes(b"x")
            self.assertEqual(pyinstaller_audit.audit_onedir(root)["status"], "ok")

    def test_elf_audit_rejects_missing_relro(self):
        from arm64_portkit.qa import audit_elf_fixture
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "e.json"; p.write_text('{"arch":"aarch64","pt_load_alignments":[4096]}', encoding="utf-8")
            with self.assertRaises(ValueError): audit_elf_fixture(p)

    def test_elf_audit_rejects_unknown_dependency(self):
        from arm64_portkit.qa import audit_elf_fixture
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "e.json"; p.write_text('{"arch":"aarch64","pt_load_alignments":[4096],"gnu_relro":true,"dt_needed":["libbad.so"]}', encoding="utf-8")
            with self.assertRaises(ValueError): audit_elf_fixture(p)

    def test_elf_audit_accepts_both_page_sizes(self):
        from arm64_portkit.qa import audit_elf_fixture
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "e.json"; p.write_text('{"arch":"aarch64","pt_load_alignments":[4096,16384],"gnu_relro":true,"dt_needed":[]}', encoding="utf-8")
            self.assertEqual(audit_elf_fixture(p)["alignments"], [4096, 16384])
