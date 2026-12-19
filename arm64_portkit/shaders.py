from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import tempfile
import threading


class ShaderError(ValueError):
    pass


GRAPHICS_RULES = ("S-1", "S-2", "S-3", "S-4", "S-5", "S-6", "S-7", "S-8")
COMPUTE_RULES = ("C-1", "C-2", "C-3", "C-4", "C-5", "C-6", "C-7")
_CACHE_LOCKS_GUARD = threading.Lock()
_CACHE_LOCKS: dict[str, threading.Lock] = {}


def _cache_lock(key: str) -> threading.Lock:
    with _CACHE_LOCKS_GUARD:
        lock = _CACHE_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _CACHE_LOCKS[key] = lock
        return lock


def translator_fingerprint() -> str:
    """Return a deterministic SHA-256 over translator source and active rule sets."""
    digest = hashlib.sha256()
    digest.update(Path(__file__).read_bytes())
    digest.update(b"\x00")
    digest.update(",".join(GRAPHICS_RULES).encode("utf-8"))
    digest.update(b"\x00")
    digest.update(",".join(COMPUTE_RULES).encode("utf-8"))
    return digest.hexdigest()


def translate_cached(
    source: str,
    cache_dir: Path,
    stage: str = "fragment",
    *,
    fingerprint: str | None = None,
) -> tuple[str, bool]:
    """Translate a shader through an atomic, race-free, fingerprint-keyed disk cache.

    Returns ``(glsl_source, cache_hit)``.
    """
    if stage not in {"vertex", "fragment", "compute"}:
        raise ShaderError("shader stage must be vertex, fragment, or compute")
    active_fp = fingerprint or translator_fingerprint()
    src_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    key = hashlib.sha256(f"{active_fp}:{stage}:{src_hash}".encode("utf-8")).hexdigest()
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / f"{stage}-{key}.glsl"

    lock = _cache_lock(str(target.resolve()))
    with lock:
        if target.is_file():
            return target.read_text(encoding="utf-8"), True
        translated = convert_compute_text(source) if stage == "compute" else convert_text(source, stage)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{stage}-", suffix=".tmp", dir=cache_dir)
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(translated)
                stream.flush()
                os.fsync(stream.fileno())
            tmp_path.replace(target)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
        return translated, False


def convert_pair(vertex_source: str, fragment_source: str) -> tuple[str, str]:
    """Translate a matched VS/FS pair or reject the pass before emission."""
    _preflight(vertex_source, GRAPHICS_RULES)
    _preflight(fragment_source, GRAPHICS_RULES)
    if "#version 310" in vertex_source or "#version 310" in fragment_source:
        raise ShaderError("graphics pass requires ES 3.00 sources")
    return convert_text(vertex_source, "vertex"), convert_text(fragment_source, "fragment")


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
    text = re.sub(r"\btexture3d(?:<[^>]+>)?\b", "sampler3D", text, flags=re.I)
    # Unity's empty location macro is a source annotation, not GLSL syntax.
    text = re.sub(r"#\s*define\s+UNITY_LOCATION\s*\([^\n]*\)\s*\n", "", text)
    text = re.sub(r"\bUNITY_LOCATION\s*\([^)]*\)", "", text)
    text = re.sub(r"\b(thread|device|constant)\s+", "", text)
    text = re.sub(r"\b([A-Za-z_]\w*)\.sample\([^,]+,\s*([^\)]+)\)", r"texture(\1, \2)", text)
    text = re.sub(r"\bfract\s*\(", "fract(", text)
    # HLSLcc emits scalar and vector _sel helpers; GLSL's ternary is
    # scalar-only, so use component-wise mix for bool/int vectors.
    text = re.sub(r"\b_sel\s*\(", "portkit_sel(", text)
    text = text.replace("UNITY_UV_STARTS_AT_TOP", "0")
    text = re.sub(r"\bthread\s+([A-Za-z_]\w*)", r"\1", text)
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
    helpers = ""
    if "portkit_sel(" in text:
        helpers = (
            "bool portkit_sel(bool c, bool a, bool b){ return c ? a : b; }\n"
            "vec2 portkit_sel(bvec2 c, vec2 a, vec2 b){ return mix(b, a, vec2(c)); }\n"
            "vec3 portkit_sel(bvec3 c, vec3 a, vec3 b){ return mix(b, a, vec3(c)); }\n"
            "vec4 portkit_sel(bvec4 c, vec4 a, vec4 b){ return mix(b, a, vec4(c)); }\n"
            "ivec2 portkit_sel(bvec2 c, ivec2 a, ivec2 b){ return ivec2(mix(vec2(b), vec2(a), vec2(c))); }\n"
            "ivec3 portkit_sel(bvec3 c, ivec3 a, ivec3 b){ return ivec3(mix(vec3(b), vec3(a), vec3(c))); }\n"
            "ivec4 portkit_sel(bvec4 c, ivec4 a, ivec4 b){ return ivec4(mix(vec4(b), vec4(a), vec4(c))); }\n"
        )
    preamble = (
        "#version 300 es\nprecision highp float;\n"
        "float portkit_safe_rsqrt(float x){ if(isnan(x)||isinf(x)) return 0.0; return inversesqrt(max(abs(x), 1e-6)); }\n"
        "vec3 portkit_safe_normalize(vec3 v){ float d=max(dot(v,v),1e-8); return v*inversesqrt(d); }\n"
        "vec4 portkit_unflip_y(vec4 p){ p.y = -p.y; return p; }\n"
    ) + helpers
    return preamble + text.rstrip() + "\n"


def convert_compute_text(source: str) -> str:
    """Translate the portable compute subset using explicit C-1..C-7 rules."""
    _preflight(source, COMPUTE_RULES)
    text = _common_rules(source)
    text = re.sub(r"\bkernel\s+", "", text)
    text = text.replace("thread_position_in_grid", "gl_GlobalInvocationID")
    text = text.replace("thread_position_in_threadgroup", "gl_LocalInvocationID")
    text = re.sub(r"\bthreadgroup_barrier\s*\([^)]*\)", "memoryBarrierShared(); barrier()", text)
    text = re.sub(r"\bbitfieldInsert\s*\(([^,]+),\s*([^,]+),\s*([^,]+),\s*([^\)]+)\)",
                  r"bitfieldInsert(\1, \2, \4, \3)", text)
    text = re.sub(r"\batomicSub\s*\(([^,]+),\s*([^\)]+)\)", r"atomicAdd(\1, -(\2))", text)
    text = re.sub(r"\btexture2d\s*<\s*([^>]+)>", r"image2D", text, flags=re.I)
    text = re.sub(r"\bdevice\s+", "", text)
    storage = ""
    if "buffer" in text or "device" in source:
        storage = "layout(std430, binding=0) buffer PortkitBuffer{ uint portkit_data[]; };\n"
    preamble = (
        "#version 310 es\nlayout(local_size_x=1, local_size_y=1, local_size_z=1) in;\n"
        "precision highp float;\n" + storage
    )
    return preamble + text.rstrip() + "\n"
