from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version as pkg_version
import json
from pathlib import Path
import zipfile

from arm64_portkit.cleanroom import PolicyError, inspect_archive, load_policy
from arm64_portkit.hygiene import scan_tree
from arm64_portkit.qa import (
    audit_apk_payload,
    audit_elf_binary,
    audit_elf_fixture,
    audit_release_parity,
    qa_receipt,
)
from arm64_portkit.shaders import convert_text


def _get_version() -> str:
    try:
        return pkg_version("arm64-portkit")
    except PackageNotFoundError:
        return "0.1.0"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="portkit")
    parser.add_argument("--version", action="version", version=f"%(prog)s {_get_version()}")
    sub = parser.add_subparsers(dest="command", required=True)
    donor = sub.add_parser("donor-check")
    donor.add_argument("policy", type=Path)
    donor.add_argument("archive", type=Path)
    shader = sub.add_parser("shader-convert")
    shader.add_argument("source", type=Path)
    shader.add_argument("output", type=Path)
    hygiene = sub.add_parser("hygiene")
    hygiene.add_argument("root", type=Path)
    elf = sub.add_parser("audit-elf")
    elf.add_argument("target", type=Path)
    payload = sub.add_parser("audit-apk-payload")
    payload.add_argument("archive", type=Path)
    parity = sub.add_parser("release-parity")
    parity.add_argument("expected_tag")
    parity.add_argument("assets_json", type=Path)
    receipt = sub.add_parser("qa-receipt")
    receipt.add_argument("--package", required=True)
    receipt.add_argument("--expected-apk-sha256", required=True)
    receipt.add_argument("--window-seconds", type=int, default=10)
    args = parser.parse_args(argv)
    try:
        if args.command == "donor-check":
            result = inspect_archive(args.archive, load_policy(args.policy))
        elif args.command == "shader-convert":
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(convert_text(args.source.read_text(encoding="utf-8")), encoding="utf-8")
            result = {"output": str(args.output), "status": "ok"}
        elif args.command == "hygiene":
            result = scan_tree(args.root)
        elif args.command == "audit-elf":
            if args.target.suffix.lower() == ".json":
                result = audit_elf_fixture(args.target)
            else:
                result = audit_elf_binary(args.target)
        elif args.command == "audit-apk-payload":
            result = audit_apk_payload(args.archive)
        elif args.command == "release-parity":
            assets = json.loads(args.assets_json.read_text(encoding="utf-8"))
            result = audit_release_parity(args.expected_tag, assets)
        else:
            result = qa_receipt(args.package, args.expected_apk_sha256, args.window_seconds)
    except (PolicyError, ValueError, OSError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, indent=2, sort_keys=True))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result.get("status", "ok") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
