"""Compatibility import for the synthetic test package."""

import hashlib
from pathlib import Path


def stamp_payload(path: Path) -> str:
    """Return a content stamp for a payload file without retaining its bytes."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

