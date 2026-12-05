# Build, verify, and QA

## The Problem (Why This Exists)

A package can sign successfully while containing misaligned ARM64 segments,
missing dependencies, Zip64 records, or unverified payloads.

## How It Works (Mechanism & Architecture)

```text
inputs + toolchain -> fingerprinted stages -> APK/ELF stream auditors -> receipt
```

The Python auditors operate on bounded streams and emit numeric JSON suitable
for CI and independent review.

## Key Design Decisions & Trade-offs

Streaming avoids allocating multi-gigabyte packages. Static checks are cheap and
repeatable, while optional readelf/zipalign integrations provide deeper target
checks without becoming mandatory dependencies.

## How to Adapt to Your Project

```python
from arm64_portkit.qa import audit_zip_members
print(audit_zip_members("candidate.zip", require_classic_zip=True))
```

Add your package's expected native names and page-size policy as configuration,
never as hardcoded proprietary data.

## Verification Boundaries & Known Limits

Static receipts do not replace Android loader tests, live rendering, input
response, performance measurements, or gameplay QA.

