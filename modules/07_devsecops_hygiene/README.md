# DevSecOps hygiene

## The Problem (Why This Exists)

Accidental donor binaries, local paths, keys, device identifiers, and silent
secret-allow comments can leak through an otherwise clean source release.

## How It Works (Mechanism & Architecture)

```text
tracked tree -> path/content scanner -> gitleaks/full-history audit -> gate
```

The scanner fails closed on forbidden extensions and sensitive path patterns;
CI installs the pinned external scanner and fails closed if it cannot run.

## Key Design Decisions & Trade-offs

False positives are preferable before publicization. The scanner is deliberately
small and deterministic; it does not pretend to replace a maintained secret
database or a human review of release history.

## How to Adapt to Your Project

```text
python -m arm64_portkit.cli hygiene .
gitleaks detect --no-banner --redact --ignore-gitleaks-allow
```

Add project-neutral fixture directories only when their contents are synthetic.

## Verification Boundaries & Known Limits

The local scanner cannot detect every encoded secret or history-only leak. Run a
full-history scanner and review GitHub artifacts before publishing.

