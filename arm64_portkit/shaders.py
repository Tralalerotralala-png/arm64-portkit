from __future__ import annotations

import re


class ShaderError(ValueError):
    pass


def convert_text(source: str) -> str:
    """Small fail-closed MSL-like subset translator for synthetic adaptation tests."""
    if "discard" in source or "unsupported" in source.lower():
        raise ShaderError("unsupported shader construct")
    text = source.replace("float4", "vec4").replace("float3", "vec3").replace("float2", "vec2")
    text = text.replace("half", "float").replace("texture2d", "sampler2D").replace("sampler2d", "sampler2D")
    text = re.sub(r"\b([A-Za-z_]\w*)\.sample\([^,]+,\s*([^\)]+)\)", r"texture(\1, \2)", text)
    text = re.sub(r"\bfragment\s+", "", text)
    text = re.sub(r"\b(thread|device|constant)\s+", "", text)
    text = text.replace("_safe_rsqrt", "portkit_safe_rsqrt")
    preamble = "#version 300 es\nprecision highp float;\nfloat portkit_safe_rsqrt(float x){ return inversesqrt(max(abs(x), 1e-6)); }\n"
    return preamble + text + ("\n" if not text.endswith("\n") else "")

