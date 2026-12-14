from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from arm64_portkit.cleanroom import inspect_archive, load_policy
from arm64_portkit.hygiene import scan_tree
from arm64_portkit.qa import audit_apk_payload, audit_elf_fixture, qa_receipt
from arm64_portkit.shaders import convert_text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="portkit")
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
    elf.add_argument("fixture", type=Path)
    payload = sub.add_parser("audit-apk-payload")
    payload.add_argument("archive", type=Path)
    receipt = sub.add_parser("qa-receipt")
    receipt.add_argument("--package", required=True)
    receipt.add_argument("--expected-apk-sha256", required=True)
    receipt.add_argument("--window-seconds", type=int, default=10)
    args = parser.parse_args(argv)
    result: dict[str, Any]
    if args.command == "donor-check":
        result = inspect_archive(args.archive, load_policy(args.policy))
    elif args.command == "shader-convert":
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(convert_text(args.source.read_text(encoding="utf-8")), encoding="utf-8")
        result = {"output": str(args.output), "status": "ok"}
    elif args.command == "hygiene":
        result = scan_tree(args.root)
    elif args.command == "audit-elf":
        result = audit_elf_fixture(args.fixture)
    elif args.command == "audit-apk-payload":
        result = audit_apk_payload(args.archive)
    else:
        result = qa_receipt(args.package, args.expected_apk_sha256, args.window_seconds)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result.get("status", "ok") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
