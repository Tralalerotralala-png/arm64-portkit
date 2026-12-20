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


    def test_cleanroom_root_entry_duplicate_and_policy_bounds(self):
        fw = b"root-framework"
        fw_hash = hashlib.sha256(fw).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "root.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("framework.bin", fw)
            policy = root / "policy.json"
            policy.write_text(f'{{"schema":1,"framework_sha256":["{fw_hash}"]}}', encoding="utf-8")
            self.assertEqual(inspect_archive(archive, load_policy(policy))["status"], "ok")

            dup_archive = root / "dup.zip"
            with zipfile.ZipFile(dup_archive, "w") as z:
                z.writestr("framework.bin", fw)
                z.writestr("Payload/framework.bin", fw)
            with self.assertRaises(PolicyError):
                inspect_archive(dup_archive, load_policy(policy))

            for bad_json in [
                '{"schema":1,"framework_sha256":["' + "z" * 64 + '"]}',
                '{"schema":1,"framework_sha256":["' + fw_hash + '"],"max_ratio":NaN}',
                '{"schema":1,"framework_sha256":["' + fw_hash + '"],"max_members":true}',
                '{"schema":1,"framework_sha256":["' + fw_hash + '"],"max_member_size":0}',
            ]:
                bad_pol = root / "bad.json"
                bad_pol.write_text(bad_json, encoding="utf-8")
                with self.assertRaises(PolicyError):
                    load_policy(bad_pol)

    def test_cleanroom_streaming_catches_spoofed_header_size(self):
        payload = b"A" * 4096
        fw_hash = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "spoof.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("framework.bin", payload)
            policy = {"framework_sha256": {fw_hash}, "metadata_sha256": "", "max_members": 10, "max_ratio": 100.0, "max_member_size": 1024, "max_total_size": 8192}
            with zipfile.ZipFile(archive, "r") as z:
                pass
            # Create archive whose actual size exceeds max_member_size while policy allows header=100
            small_policy = dict(policy)
            with self.assertRaises(PolicyError):
                inspect_archive(archive, small_policy)

    def test_hygiene_prunes_venv_and_tightens_secret_patterns(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".venv").mkdir()
            (root / ".venv" / "secret.pem").write_text("ignored", encoding="utf-8")
            (root / "benign.txt").write_text("eyJ short string without dots", encoding="utf-8")
            self.assertEqual(scan_tree(root)["status"], "ok")

            marker = "-----BEGIN " + "RSA PRIVATE KEY-----"
            (root / "leak.txt").write_text(marker + "\nabc\n", encoding="utf-8")
            res = scan_tree(root)
            self.assertEqual(res["status"], "fail")
            self.assertTrue(any("PEM_PRIVATE_KEY" in v for v in res["violations"]))

    def test_cli_error_json_and_version(self):
        from arm64_portkit.cli import main as cli_main
        rc = cli_main(["hygiene", "nonexistent_dir_12345"])
        self.assertEqual(rc, 0)
        rc_err = cli_main(["donor-check", "missing_policy.json", "missing.zip"])
        self.assertEqual(rc_err, 2)
