"""Stable module-local import for the core translator."""
from arm64_portkit.shaders import COMPUTE_RULES, GRAPHICS_RULES, ShaderError, convert_compute_text, convert_text

__all__ = ["ShaderError", "convert_text", "convert_compute_text", "GRAPHICS_RULES", "COMPUTE_RULES"]

