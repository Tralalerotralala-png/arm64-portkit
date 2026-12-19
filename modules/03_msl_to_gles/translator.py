"""Stable module-local import for the core translator."""
from arm64_portkit.shaders import (
    COMPUTE_RULES,
    GRAPHICS_RULES,
    ShaderError,
    convert_compute_text,
    convert_pair,
    convert_text,
    translate_cached,
    translator_fingerprint,
)

__all__ = [
    "ShaderError",
    "convert_text",
    "convert_pair",
    "convert_compute_text",
    "translate_cached",
    "translator_fingerprint",
    "GRAPHICS_RULES",
    "COMPUTE_RULES",
]
