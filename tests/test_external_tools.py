from __future__ import annotations

import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get("PORTKIT_REQUIRE_EXTERNAL_TOOLS") == "1", "external CI tools are required only in CI")
class ExternalToolTests(unittest.TestCase):
    def test_glslang_validates_es300_and_es310(self):
        tool = shutil.which("glslangValidator")
        if not tool:
            self.fail("glslangValidator is required")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vert = root / "main.vert"
            frag = root / "main.frag"
            comp = root / "main.comp"
            vert.write_text("#version 300 es\nin vec3 a;\nvoid main(){gl_Position=vec4(a,1.0);}\n", encoding="utf-8")
            frag.write_text("#version 300 es\nprecision highp float;\nout vec4 color;\nvoid main(){color=vec4(1.0);}\n", encoding="utf-8")
            comp.write_text("#version 310 es\nlayout(local_size_x=1) in;\nvoid main(){}\n", encoding="utf-8")
            for shader, stage in ((vert, "vert"), (frag, "frag"), (comp, "comp")):
                subprocess.run([tool, "-S", stage, str(shader)], check=True, capture_output=True, text=True)

    def test_llvm_readelf_parses_arm64_elf64_header(self):
        tool = shutil.which("llvm-readelf")
        if not tool:
            self.fail("llvm-readelf is required")
        header = bytearray(64)
        header[:4] = b"\x7fELF"
        header[4:6] = b"\x02\x01"
        header[16:18] = struct.pack("<H", 3)
        header[18:20] = struct.pack("<H", 183)
        header[20:24] = struct.pack("<I", 1)
        with tempfile.NamedTemporaryFile(suffix=".elf") as stream:
            stream.write(header); stream.flush()
            result = subprocess.run([tool, "-h", stream.name], check=True, capture_output=True, text=True)
            self.assertIn("AArch64", result.stdout)
