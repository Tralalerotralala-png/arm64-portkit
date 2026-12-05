from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "arm64_portkit"))
from shaders import convert_text  # noqa: E402


class ShaderGlslangTests(unittest.TestCase):
    def test_representative_translated_stages_validate(self):
        tool = shutil.which("glslangValidator")
        if not tool:
            if os.environ.get("PORTKIT_REQUIRE_GLSLANG") == "1":
                self.fail("glslangValidator is required for this gate")
            self.skipTest("glslangValidator is not installed")
        vertex = "precision highp float; layout(location=0) in vec3 a_position; void main(){gl_Position=vec4(a_position,1.0);}\n"
        fragment = "precision highp float; uniform sampler2D tex2d; out vec4 fragColor; void main(){fragColor=texture(tex2d,vec2(0.5));}\n"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            v = root / "stage.vert"
            f = root / "stage.frag"
            v.write_text(convert_text(vertex, "vertex"), encoding="utf-8")
            f.write_text(convert_text(fragment, "fragment"), encoding="utf-8")
            for stage, path in (("vert", v), ("frag", f)):
                result = subprocess.run([tool, "-S", stage, str(path)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
