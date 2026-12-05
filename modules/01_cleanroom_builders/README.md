# Clean-room builders

## The Problem (Why This Exists)

Unbounded archives, ambiguous donor identities, shell entrypoints, and
request/result mismatches can turn a BYO-copy tool into an unsafe installer.

## How It Works (Mechanism & Architecture)

```text
policy + archive -> bounded inspection -> request.json -> provider -> result.json
                                             \------ identity hash ------/
```

The policy parser rejects duplicate keys and pins one or more synthetic
framework identities. The provider protocol binds results to canonical request
JSON and accepts direct argv-only executables.

## Key Design Decisions & Trade-offs

Streaming ZIP inspection and explicit limits are slower than trusting filenames,
but prevent traversal and compression-bomb surprises. Hash identity is used in
addition to metadata because names and version strings are not evidence.

## How to Adapt to Your Project

```python
from pathlib import Path
from arm64_portkit.cleanroom import load_policy, inspect_archive
report = inspect_archive(Path("owner-input.zip"), load_policy(Path("policy.json")))
```

Replace only the policy schema and archive member selectors; keep the bounds and
the request/result binding intact.

## Verification Boundaries & Known Limits

Synthetic tests prove parser behavior and identity binding. They do not prove
entitlement, compiler correctness, APK playability, or device compatibility.

