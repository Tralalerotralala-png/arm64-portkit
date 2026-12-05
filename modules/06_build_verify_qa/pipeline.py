from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import subprocess


@dataclass
class CasDag:
    root: Path
    cache: dict[str, str] = field(default_factory=dict)

    def key(self, inputs: list[Path], command: list[str]) -> str:
        digest = hashlib.sha256("\0".join(command).encode())
        for path in inputs:
            digest.update(path.as_posix().encode())
            digest.update(path.read_bytes())
        return digest.hexdigest()

    def run(self, inputs: list[Path], command: list[str]) -> tuple[str, bool]:
        key = self.key(inputs, command)
        if key in self.cache:
            return self.cache[key], True
        completed = subprocess.run(command, cwd=self.root, check=True, capture_output=True, text=True)
        output = completed.stdout + completed.stderr
        self.cache[key] = output
        return output, False


def ninja_manifest(targets: dict[str, tuple[list[str], list[str]]]) -> str:
    lines = ["rule portkit", "  command = $command", ""]
    for name, (inputs, command) in sorted(targets.items()):
        lines.extend([f"build {name}: portkit {' '.join(inputs)}", f"  command = {' '.join(command)}", ""])
    return "\n".join(lines)
