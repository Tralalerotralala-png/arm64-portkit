# arm64-portkit

`arm64-portkit` is a standalone, game-agnostic MIT toolkit for clean-room
Android ARM64 ports, static recompilation experiments, GLES 3.x translation,
and reproducible verification. It ships synthetic fixtures only: users supply
their own lawful inputs and toolchains.

## Pick what you need

| Goal | Module | Command or entry point |
| --- | --- | --- |
| Validate a local donor/provider contract | `modules/01_cleanroom_builders` | `portkit donor-check policy.json archive.zip` |
| Emulate ARM64 exclusives or mask narrow ABI values | `modules/02_arm64_recomp_rt` | include the header-only C++ helpers |
| Translate a small Metal-like shader | `modules/03_msl_to_gles` | `portkit shader-convert input.msl output.glsl` |
| Guard guest GLES state | `modules/04_gles3_host_guards` | include the C++17 headers |
| Import payloads and debounce Android routes | `modules/05_android_runtime_ux` | copy the Java/Python templates |
| Audit ELF/APK-like ZIPs and generate receipts | `modules/06_build_verify_qa` | `portkit audit-elf fixture.json` |
| Scan a tree for clean-room or secret violations | `modules/07_devsecops_hygiene` | `portkit hygiene .` |

## Quick start

```text
python -m pip install --requirement requirements-dev.lock
python -m pip install --no-deps --no-build-isolation --editable .
python -m unittest discover -s tests -v
python -m arm64_portkit.cli hygiene .
python -m arm64_portkit.cli shader-convert examples/fixtures/sample.msl build/sample.glsl
```

All tests are offline and synthetic. Optional integrations such as clang++,
glslangValidator, readelf, gitleaks, Ninja and ccache are detected but never
downloaded by the core package. See [ARCHITECTURE.md](ARCHITECTURE.md) for
the adaptation boundaries and [modules/](modules/) for the five-section guide
in every exportable module.

The CI build dependencies are pinned in `requirements-dev.lock`. To refresh it,
update `requirements-dev.in` and run `pip-compile --generate-hashes
--allow-unsafe --output-file requirements-dev.lock requirements-dev.in`.

## Clean-room boundary

The toolkit does not identify, extract, or redistribute any particular game,
publisher, engine, donor archive, save, or device. Keep those inputs outside
this repository and audit generated release bundles before distribution.

## Support

Support is voluntary support for general open-source development. Donations are
optional and never required: [Ko-fi](https://ko-fi.com/jukenews).

- **[GoFundMe](https://gofund.me/267a0abd9)** — help me pay for my medical bills (optional and never required).
