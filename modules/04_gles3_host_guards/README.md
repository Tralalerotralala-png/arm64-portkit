# GLES 3 host guards

## The Problem (Why This Exists)

Guest render callbacks can leak VAO, framebuffer, stencil, texture, uniform,
or error state into the host. MSAA/HDR copies are especially prone to invalid
operations and one-frame black flashes.

## How It Works (Mechanism & Architecture)

```text
capture host state -> guest callback / resolve / blit -> restore state -> trace error
```

Header-only RAII and callback wrappers make restoration unconditional, including
when the guest path throws or returns early.

## Key Design Decisions & Trade-offs

Two-stage resolve-then-blit is explicit and works for multisampled targets;
`glCopyTexSubImage2D` alone cannot resolve every HDR or default-framebuffer case.
Caching uniform metadata avoids synchronous link-time queries in hot loops.

## How to Adapt to Your Project

```cpp
portkit::gles_guard::copy_isolated(copy, save, restore, resolve_msaa, blit);
```

Connect the callbacks to your GLES dispatch table and add a production-format
probe for each framebuffer format and sample count.

## Verification Boundaries & Known Limits

Host compilation proves templates are usable and state restoration is expressed.
Only an actual GLES context on target GPUs can prove MSAA, HDR, ANGLE, or driver
error behavior.

