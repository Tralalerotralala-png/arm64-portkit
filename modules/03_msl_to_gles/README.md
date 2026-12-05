# Metal-like shader to GLES

## The Problem (Why This Exists)

Mobile GLES 3.00 rejects desktop layout qualifiers, implicit half precision,
thread-local qualifiers, and several Metal texture-call forms; silently
emitting a shader produces black or corrupted frames.

## How It Works (Mechanism & Architecture)

```text
source text -> conservative rewrites -> #version 300 es -> optional glslang gate
                       \-> unsupported construct: fail closed
```

The small core translator handles only explicit, reviewable rewrites and emits
an error for unsupported constructs rather than a misleading fallback.

## Key Design Decisions & Trade-offs

Textual translation is easy to audit and keeps dependencies optional, but it is
not a complete compiler. Integrators should add a typed parser or a reviewed
cross-compiler when the shader surface exceeds this subset.

## How to Adapt to Your Project

```python
from arm64_portkit.shaders import convert_text
gles_source = convert_text(metal_source)
```

Add project-specific patterns as isolated tests and run `glslangValidator` on
the emitted vertex/fragment pair when available.

## Verification Boundaries & Known Limits

Synthetic tests prove deterministic rewrites and fail-closed behavior. They do
not prove driver acceptance, framebuffer state, precision, or visual parity.

