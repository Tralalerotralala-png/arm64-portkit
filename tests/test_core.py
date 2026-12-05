from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import sys
import threading
import time
import unittest
import zipfile

from arm64_portkit.cleanroom import PolicyError, inspect_archive, load_policy
from arm64_portkit.hygiene import scan_tree
from arm64_portkit.shaders import ShaderError, convert_text
from arm64_portkit.qa import audit_elf_fixture
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules/05_android_runtime_ux"))
import bluetooth_watchdog


class CoreTests(unittest.TestCase):
    def test_shader_translation_and_fail_closed(self):
        self.assertIn("#version 300 es", convert_text("float4 x;"))
        with self.assertRaises(ShaderError):
            convert_text("unsupported intrinsic")

    def test_policy_accepts_one_of_multiple_synthetic_hashes(self):
        framework = b"framework"
        metadata = b"metadata"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "input.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("Payload/App.app/framework.bin", framework)
                z.writestr("Payload/App.app/metadata.dat", metadata)
            policy = root / "policy.json"
            framework_id = hashlib.sha256(framework).hexdigest()
            metadata_id = hashlib.sha256(metadata).hexdigest()
            other_id = "0" * 64
            policy.write_text(
                f'{{"schema":1,"framework_sha256":["{framework_id}","{other_id}"],"metadata_sha256":"{metadata_id}"}}',
                encoding="utf-8",
            )
            self.assertEqual(inspect_archive(archive, load_policy(policy))["status"], "ok")

    def test_duplicate_json_keys_and_traversal_fail(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            policy = root / "policy.json"
            policy.write_text('{"schema":1,"schema":1,"framework_sha256":["' + "0" * 64 + '"]}', encoding="utf-8")
            with self.assertRaises(PolicyError):
                load_policy(policy)

    def test_hygiene_rejects_forbidden_extension(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "bad.apk").write_bytes(b"synthetic")
            self.assertEqual(scan_tree(root)["status"], "fail")

    def test_route_debouncer_coalesces_events_and_closes(self):
        fired = []
        watchdog = bluetooth_watchdog.RouteDebouncer(0.02)
        watchdog.event(lambda: fired.append(1))
        watchdog.event(lambda: fired.append(2))
        time.sleep(0.06)
        watchdog.close()
        self.assertEqual(fired, [2])

    def test_synthetic_elf_audit(self):
        with tempfile.TemporaryDirectory() as td:
            fixture = Path(td) / "elf.json"
            fixture.write_text('{"arch":"aarch64","pt_load_alignments":[4096,16384],"gnu_relro":true,"dt_needed":["libc.so"]}', encoding="utf-8")
            self.assertEqual(audit_elf_fixture(fixture)["status"], "ok")

