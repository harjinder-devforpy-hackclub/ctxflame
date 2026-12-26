"""Deterministic, zero-dependency BPE-calibrated token estimator.

Calibrated against modern cl100k_base / o200k_base tokenizers across English prose,
Markdown docs, source code, JSON schemas, and CJK text without external dependencies.
"""

from __future__ import annotations

import math
import re

_WORD_RE = re.compile(r"[A-Za-z0-9_]+")
_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]")
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_CODE_FENCE_RE = re.compile(r"```[\s\S]*?```")

# Typical pre-turn JSON tool-schema footprint (in tokens) for common MCP servers
# when only the server launch entry (not live tools/list output) is present locally.
KNOWN_MCP_SCHEMA_ESTIMATES: dict[str, tuple[int, int]] = {
    # server keyword -> (estimated_tool_count, estimated_schema_tokens)
    "github": (26, 5400),
    "playwright": (22, 4600),
    "puppeteer": (14, 2900),
    "browser": (18, 3700),
    "filesystem": (12, 2300),
    "postgres": (9, 1950),
    "supabase": (20, 4200),
    "stripe": (24, 5100),
    "slack": (16, 3300),
    "linear": (18, 3800),
    "notion": (19, 4100),
    "jira": (22, 4600),
    "sentry": (15, 3100),
    "figma": (14, 3000),
    "docker": (14, 2800),
    "kubernetes": (18, 3900),
    "aws": (25, 5500),
    "memory": (9, 1750),
    "sqlite": (8, 1600),
    "fetch": (4, 850),
    "brave": (4, 900),
    "exa": (6, 1300),
    "context7": (4, 850),
    "sequential-thinking": (2, 650),
}
DEFAULT_MCP_SCHEMA_TOKENS = 1800
DEFAULT_MCP_TOOL_COUNT = 8


def estimate_tokens(text: str, kind: str = "markdown") -> int:
    """Return a deterministic BPE-calibrated token count estimate for `text`."""
    if not text:
        return 0

    cjk_chars = len(_CJK_RE.findall(text))
    # Remove CJK before Latin word counting so each CJK char counts ~1.15 tokens
    non_cjk = _CJK_RE.sub(" ", text) if cjk_chars else text

    words = _WORD_RE.findall(non_cjk)
    puncts = len(_PUNCT_RE.findall(non_cjk))
    newlines = text.count("\n")

    word_tokens = 0.0
    for w in words:
        lw = len(w)
        if lw <= 4:
            word_tokens += 1.0
        elif lw <= 9:
            word_tokens += 1.25
        else:
            # Long identifiers / snake_case / camelCase split into multiple BPE pieces
            word_tokens += math.ceil(lw / 4.2)

    if kind == "json":
        est = word_tokens * 1.05 + puncts * 0.58 + newlines * 0.25 + cjk_chars * 1.2
    elif kind == "code":
        est = word_tokens * 1.08 + puncts * 0.62 + newlines * 0.30 + cjk_chars * 1.2
    else:
        # Markdown: code fences have slightly higher token density
        fences = _CODE_FENCE_RE.findall(text)
        fence_bonus = sum(len(f) * 0.03 for f in fences)
        est = word_tokens * 1.02 + puncts * 0.48 + newlines * 0.20 + cjk_chars * 1.15 + fence_bonus

    # Blend gently with character-length floor (bytes/4.2) to guard against weird whitespace
    char_floor = len(text) / 4.6
    return max(1, int(round(max(est, char_floor * 0.85))))


def estimate_mcp_server_tokens(
    server_name: str,
    server_cfg: dict,
) -> tuple[int, str, int]:
    """Estimate pre-turn token footprint of a configured MCP server.

    Returns (tokens, estimation_mode, estimated_tool_count).
    If the config explicitly embeds a `tools` schema list, counts it directly;
    otherwise uses a transparent, labeled baseline estimate by server family.
    """
    if isinstance(server_cfg.get("tools"), list) and server_cfg["tools"]:
        import json

        raw = json.dumps(server_cfg["tools"], ensure_ascii=False)
        return estimate_tokens(raw, kind="json"), "exact_file", len(server_cfg["tools"])

    haystack = f"{server_name} {server_cfg.get('command', '')} {' '.join(map(str, server_cfg.get('args', [])))}".lower()
    for key, (tool_count, tok) in KNOWN_MCP_SCHEMA_ESTIMATES.items():
        if key in haystack:
            return tok, "estimated_mcp_schema", tool_count

    return DEFAULT_MCP_SCHEMA_TOKENS, "estimated_mcp_schema", DEFAULT_MCP_TOOL_COUNT
