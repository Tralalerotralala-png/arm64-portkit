from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import subprocess
import json


@dataclass
class CasDag:
    root: Path
    cache: dict[str, str] = field(default_factory=dict)
    cache_path: Path | None = None

    def __post_init__(self) -> None:
        if self.cache_path and self.cache_path.is_file():
            self.cache.update(json.loads(self.cache_path.read_text(encoding="utf-8")))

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
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(self.cache, sort_keys=True), encoding="utf-8")
        return output, False


def ninja_manifest(targets: dict[str, tuple[list[str], list[str]]]) -> str:
    lines = ["rule portkit", "  command = $command", ""]
    for name, (inputs, command) in sorted(targets.items()):
        lines.extend([f"build {name}: portkit {' '.join(inputs)}", f"  command = {' '.join(command)}", ""])
    return "\n".join(lines)


def compiler_command(source: Path, output: Path, *, compiler: str = "c++", cache: str = "ccache") -> list[str]:
    """Return a reproducible Ninja command using ccache/sccache when present."""
    wrapper = cache if cache in {"ccache", "sccache"} else ""
    return [part for part in (wrapper, compiler, "-std=c++17", "-c", str(source), "-o", str(output)) if part]
