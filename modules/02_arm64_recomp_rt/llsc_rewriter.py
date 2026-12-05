from __future__ import annotations

import re
from dataclasses import dataclass

PAIR = re.compile(r"\b(?P<loadop>ldaxr|ldxr|ldar|ldxp|ldaxp)\b(?P<load>[^\n]+)\n(?P<indent>\s*)(?P<storeop>stlxr|stxr|stlxp|stxp)\b(?P<store>[^\n]+)")


@dataclass(frozen=True)
class RewriteReport:
    pairs: int
    clear_exclusive: int
    rewritten: str


def rewrite_exclusive_pairs(assembly: str) -> str:
    """Annotate LL/SC pairs; preserve operands for a later target-specific lowering."""
    def replace(match: re.Match[str]) -> str:
        return "// PORTKIT_ATOMIC_PAIR\n" + match.group(0)
    return PAIR.sub(replace, assembly)


def rewrite(assembly: str) -> RewriteReport:
    rewritten = rewrite_exclusive_pairs(assembly)
    return RewriteReport(
        pairs=rewritten.count("// PORTKIT_ATOMIC_PAIR"),
        clear_exclusive=len(re.findall(r"\b(?:clrex|clear_exclusive)\b", assembly)),
        rewritten=rewritten,
    )

