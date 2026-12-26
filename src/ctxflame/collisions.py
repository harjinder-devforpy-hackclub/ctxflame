"""Skill and rule trigger-collision detector using keyword Jaccard similarity."""

from __future__ import annotations

import re

from ctxflame.models import CollisionPair, ContextItem

_WORD_RE = re.compile(r"[a-z][a-z0-9_-]{2,}")

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "your", "you", "are",
    "use", "when", "into", "all", "any", "can", "will", "should", "must", "only",
    "not", "but", "have", "has", "how", "what", "why", "who", "where", "which",
    "also", "more", "most", "make", "build", "create", "using", "used", "help",
    "skill", "skills", "agent", "agents", "claude", "cursor", "codex", "gemini",
    "code", "file", "files", "project", "workflow", "tool", "tools", "always",
    "never", "ensure", "follow", "best", "practices", "guidelines", "rules",
}


def _extract_signature_terms(item: ContextItem) -> set[str]:
    parts = [item.name, item.description, " ".join(item.triggers)]
    for sec in item.sections[:4]:
        parts.append(sec.title)
    text = " ".join(parts).lower()
    raw = _WORD_RE.findall(text)
    terms: set[str] = set()
    for token in raw:
        # Split hyphenated/snake_case tokens too
        for sub in re.split(r"[-_]", token):
            if len(sub) >= 3 and sub not in STOPWORDS:
                terms.add(sub)
    return terms


def detect_collisions(
    items: list[ContextItem],
    threshold: float = 0.28,
) -> list[CollisionPair]:
    """Identify pairs of skills/rules with high trigger/description keyword overlap."""
    eligible = [
        i for i in items if i.category in {"skill", "rule", "command", "agent"}
    ]
    signatures = {i.id: _extract_signature_terms(i) for i in eligible}

    pairs: list[CollisionPair] = []
    n = len(eligible)
    for idx_a in range(n):
        a = eligible[idx_a]
        set_a = signatures[a.id]
        if len(set_a) < 3:
            continue
        for idx_b in range(idx_a + 1, n):
            b = eligible[idx_b]
            set_b = signatures[b.id]
            if len(set_b) < 3:
                continue
            shared = sorted(set_a & set_b)
            if len(shared) < 2:
                continue
            union = set_a | set_b
            sim = len(shared) / len(union)
            if sim >= threshold:
                pairs.append(
                    CollisionPair(
                        item_a_id=a.id,
                        item_a_name=a.name,
                        item_b_id=b.id,
                        item_b_name=b.name,
                        similarity=round(sim, 3),
                        shared_terms=shared[:8],
                    )
                )

    pairs.sort(key=lambda p: p.similarity, reverse=True)
    return pairs
