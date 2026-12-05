# Architecture

## End-to-end flow

```text
Owner-supplied archive
        |
        v
Clean-room donor/provider policy ----> desktop or on-device builder
        |                                      |
        v                                      v
ARM64 recompilation + shader translation --> signed Android package
        |                                      |
        +--> BuildForge/CAS/Ninja ----------> ELF/APK/ZIP auditors
                                               |
                                               v
                              production-format probes + numeric QA receipt
                                               |
                                               v
                                  hygiene, secret, and path gates
```

Each module is independently importable. The builder contract binds a request
to a result; the runtime headers handle ABI and synchronization primitives; the
shader translator fails closed; GLES guards restore guest state; Android UX
templates protect saves and route changes; auditors operate on streams; and
hygiene checks run before a publicization step.

## Design boundaries

- Core Python uses only the standard library and never performs network access.
- C++ helpers are header-only and compile against synthetic GLES/EGL stubs.
- Android templates are API-26-compatible examples; they do not ship an engine
  or a game activity.
- Static receipts prove only the inspected bytes and inputs. They do not prove
  gameplay, entitlement, GPU correctness, or device compatibility.

## Adaptation recipe

1. Define a project policy with accepted framework identities and bounded archive
   limits in module 01.
2. Connect the project's translator and native runtime to the module 02/03
   interfaces, keeping generated outputs outside source control.
3. Wrap every guest GLES callback with module 04 guards and run production-format
   probes on the target GPUs.
4. Select the Android templates in module 05, preserving the app's save paths.
5. Feed the resulting package and ELF closure to module 06, then run module 07
   before publishing a source or binary artifact.

