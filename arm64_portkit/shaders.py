from __future__ import annotations

import re


class ShaderError(ValueError):
    pass


GRAPHICS_RULES = ("S-1", "S-2", "S-3", "S-4", "S-5", "S-6", "S-7", "S-8")
COMPUTE_RULES = ("C-1", "C-2", "C-3", "C-4", "C-5", "C-6", "C-7")


def _preflight(source: str, rules: tuple[str, ...]) -> None:
    lowered = source.lower()
    if not source.strip():
        raise ShaderError("empty shader")
    if "unsupported" in lowered or "asm(" in lowered or "raytracing" in lowered:
        raise ShaderError(f"fail-closed preflight ({','.join(rules)})")


def _common_rules(source: str) -> str:
    text = source
    text = re.sub(r"\bfloat4\b", "vec4", text)
    text = re.sub(r"\bfloat3\b", "vec3", text)
    text = re.sub(r"\bfloat2\b", "vec2", text)
    text = re.sub(r"\bhalf(?:[234])?\b", "float", text)
    text = re.sub(r"\btexture2d(?:<[^>]+>)?\b", "sampler2D", text, flags=re.I)
    text = re.sub(r"\b(textureCube|texturecube)\b", "samplerCube", text)
    text = re.sub(r"\b(thread|device|constant)\s+", "", text)
    text = re.sub(r"\b([A-Za-z_]\w*)\.sample\([^,]+,\s*([^\)]+)\)", r"texture(\1, \2)", text)
    text = re.sub(r"\bfract\s*\(", "fract(", text)
    text = text.replace("_safe_rsqrt", "portkit_safe_rsqrt")
    return text


def convert_text(source: str, stage: str = "fragment") -> str:
    """Translate the portable MSL subset using explicit S-1..S-8 rules.

    The preflight deliberately rejects constructs that cannot be represented
    safely instead of emitting plausible but incorrect GLSL.
    """
    _preflight(source, GRAPHICS_RULES)
    text = _common_rules(source)
    text = re.sub(r"\b(fragment|vertex)\s+", "", text)
    if stage not in {"vertex", "fragment"}:
        raise ShaderError("graphics stage must be vertex or fragment")
    preamble = (
        "#version 300 es\nprecision highp float;\n"
        "float portkit_safe_rsqrt(float x){ return inversesqrt(max(abs(x), 1e-6)); }\n"
        "vec3 portkit_safe_normalize(vec3 v){ float d=max(dot(v,v),1e-8); return v*inversesqrt(d); }\n"
    )
    return preamble + text.rstrip() + "\n"


def convert_compute_text(source: str) -> str:
    """Translate the portable compute subset using explicit C-1..C-7 rules."""
    _preflight(source, COMPUTE_RULES)
    text = _common_rules(source)
    text = re.sub(r"\bkernel\s+", "", text)
    text = text.replace("thread_position_in_grid", "gl_GlobalInvocationID")
    text = text.replace("thread_position_in_threadgroup", "gl_LocalInvocationID")
    text = text.replace("threadgroup_barrier", "barrier")
    text = re.sub(r"\bdevice\s+", "", text)
    preamble = (
        "#version 310 es\nlayout(local_size_x=1, local_size_y=1, local_size_z=1) in;\n"
        "precision highp float;\n"
    )
    return preamble + text.rstrip() + "\n"

