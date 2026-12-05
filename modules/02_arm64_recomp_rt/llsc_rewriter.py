from __future__ import annotations

import re

PAIR = re.compile(r"\b(ldaxr|ldxr)\b(?P<load>[^\n]+)\n(?P<indent>\s*)(stlxr|stxr)\b(?P<store>[^\n]+)")


def rewrite_exclusive_pairs(assembly: str) -> str:
    """Annotate paired LL/SC sequences so a backend can lower them atomically."""
    def replace(match: re.Match[str]) -> str:
        return "// PORTKIT_ATOMIC_PAIR\n" + match.group(0)
    return PAIR.sub(replace, assembly)

