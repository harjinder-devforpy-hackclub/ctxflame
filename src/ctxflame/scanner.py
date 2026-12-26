"""Multi-harness discovery scanner for AI coding agent configs, skills, and MCP servers."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from ctxflame.models import ContextItem, SectionSlice
from ctxflame.tokenizer import estimate_mcp_server_tokens, estimate_tokens

logger = logging.getLogger("ctxflame.scanner")

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    "target",
    ".next",
    ".nuxt",
    ".tox",
    ".mypy_cache",
    ".ctxflame",
}

MAX_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB safety cap

# Exact filename -> (harness, category)
EXACT_INSTRUCTION_FILES: dict[str, tuple[str, str]] = {
    "CLAUDE.md": ("claude", "instruction"),
    "CLAUDE.local.md": ("claude", "instruction"),
    "AGENTS.md": ("codex", "instruction"),
    "CODEX.md": ("codex", "instruction"),
    "GEMINI.md": ("gemini", "instruction"),
    ".cursorrules": ("cursor", "rule"),
    ".windsurfrules": ("windsurf", "rule"),
    "copilot-instructions.md": ("copilot", "instruction"),
}

MCP_CONFIG_NAMES = {
    ".mcp.json",
    "mcp.json",
    "claude_desktop_config.json",
}

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


def _make_id(prefix: str, path_str: str, extra: str = "") -> str:
    h = hashlib.sha1(f"{prefix}:{path_str}:{extra}".encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{h}"


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Minimal zero-dependency YAML frontmatter parser for SKILL.md / .mdc files."""
    m = _FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, text[m.end() :]


def split_markdown_sections(text: str) -> list[SectionSlice]:
    """Split a Markdown document into top-level heading slices with token counts."""
    lines = text.splitlines()
    if not lines:
        return []

    slices: list[SectionSlice] = []
    cur_title = "(preamble)"
    cur_start = 1
    buf: list[str] = []

    for idx, line in enumerate(lines, start=1):
        m = _HEADING_RE.match(line)
        if m and len(m.group(1)) <= 2:
            if buf:
                content = "\n".join(buf).strip()
                if content:
                    slices.append(
                        SectionSlice(
                            title=cur_title,
                            tokens=estimate_tokens(content, kind="markdown"),
                            start_line=cur_start,
                            end_line=idx - 1,
                        )
                    )
            cur_title = m.group(2).strip()[:64]
            cur_start = idx
            buf = [line]
        else:
            buf.append(line)

    if buf:
        content = "\n".join(buf).strip()
        if content:
            slices.append(
                SectionSlice(
                    title=cur_title,
                    tokens=estimate_tokens(content, kind="markdown"),
                    start_line=cur_start,
                    end_line=len(lines),
                )
            )
    return slices


def _detect_harness_from_path(rel_parts: tuple[str, ...]) -> str:
    joined = "/".join(rel_parts).lower()
    if ".claude" in joined or "claude" in joined:
        return "claude"
    if ".cursor" in joined or "cursor" in joined:
        return "cursor"
    if ".codex" in joined or "codex" in joined or "agents.md" in joined:
        return "codex"
    if ".gemini" in joined or "gemini" in joined:
        return "gemini"
    if ".openclaw" in joined or "openclaw" in joined:
        return "openclaw"
    if ".windsurf" in joined:
        return "windsurf"
    return "universal"


def _read_text_safe(path: Path) -> str | None:
    try:
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            logger.warning("Skipping oversized file (>2MiB): %s", path)
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        logger.debug("Could not read %s: %s", path, exc)
        return None


def _parse_mcp_json(path: Path, display_path: str) -> list[ContextItem]:
    raw = _read_text_safe(path)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.debug("Invalid JSON in %s", path)
        return []

    servers = data.get("mcpServers") or data.get("servers") or {}
    if not isinstance(servers, dict):
        return []

    items: list[ContextItem] = []
    for srv_name, srv_cfg in servers.items():
        if not isinstance(srv_cfg, dict):
            continue
        if srv_cfg.get("disabled") is True:
            continue
        tokens, est_mode, tool_count = estimate_mcp_server_tokens(srv_name, srv_cfg)
        cfg_text = json.dumps({srv_name: srv_cfg}, indent=2)
        items.append(
            ContextItem(
                id=_make_id("mcp", str(path), srv_name),
                name=f"mcp:{srv_name}",
                harness="mcp",
                category="mcp_server",
                path=display_path,
                tokens=tokens,
                bytes_size=len(cfg_text.encode("utf-8")),
                lines=cfg_text.count("\n") + 1,
                estimation_mode=est_mode,
                description=f"MCP server '{srv_name}' (~{tool_count} tools via {srv_cfg.get('command', srv_cfg.get('url', 'remote'))})",
                triggers=[srv_name.lower()],
                metadata={
                    "server_name": srv_name,
                    "command": srv_cfg.get("command", ""),
                    "args": srv_cfg.get("args", []),
                    "url": srv_cfg.get("url", ""),
                    "env_keys": list((srv_cfg.get("env") or {}).keys())
                    if isinstance(srv_cfg.get("env"), dict)
                    else [],
                    "estimated_tools": tool_count,
                    "raw_config": cfg_text,
                },
            )
        )
    return items


def _build_markdown_item(
    path: Path,
    display_path: str,
    harness: str,
    category: str,
) -> ContextItem | None:
    text = _read_text_safe(path)
    if text is None:
        return None
    meta, body = parse_frontmatter(text)
    name = meta.get("name") or (
        path.parent.name if path.name.upper() == "SKILL.MD" else path.name
    )
    desc = meta.get("description") or ""
    if not desc:
        # Grab first non-heading non-empty line as summary
        for ln in body.splitlines():
            s = ln.strip()
            if s and not s.startswith("#") and not s.startswith("```"):
                desc = s[:140]
                break

    triggers: list[str] = []
    if meta.get("globs"):
        triggers.extend(g.strip() for g in meta["globs"].split(",") if g.strip())
    if meta.get("triggers"):
        triggers.extend(t.strip() for t in meta["triggers"].split(",") if t.strip())

    tokens = estimate_tokens(text, kind="markdown")
    sections = split_markdown_sections(body)
    return ContextItem(
        id=_make_id(category, str(path)),
        name=name,
        harness=harness,
        category=category,
        path=display_path,
        tokens=tokens,
        bytes_size=len(text.encode("utf-8")),
        lines=text.count("\n") + 1,
        estimation_mode="exact_file",
        description=desc,
        triggers=triggers,
        sections=sections,
        metadata={"frontmatter": meta, "raw_text": text},
    )


def scan_paths(
    roots: list[Path],
    max_depth: int = 6,
) -> list[ContextItem]:
    """Walk one or more root directories and collect all AI coding-agent context items."""
    discovered: list[ContextItem] = []
    seen_files: set[Path] = set()

    for root in roots:
        root = root.expanduser().resolve()
        if not root.exists():
            logger.warning("Path does not exist: %s", root)
            continue

        base_depth = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root):
            cur = Path(dirpath)
            depth = len(cur.parts) - base_depth
            if depth > max_depth:
                dirnames[:] = []
                continue

            # Prune noisy build/vcs dirs while keeping dot-dirs like .claude, .cursor, .codex, .gemini
            dirnames[:] = [
                d for d in sorted(dirnames) if d not in SKIP_DIRS
            ]

            for fname in sorted(filenames):
                fpath = cur / fname
                try:
                    resolved = fpath.resolve()
                except OSError:
                    continue
                if resolved in seen_files:
                    continue

                try:
                    rel = fpath.relative_to(root)
                    display_path = str(rel)
                    rel_parts = rel.parts
                except ValueError:
                    display_path = str(fpath)
                    rel_parts = fpath.parts

                lower_parts = [p.lower() for p in rel_parts]
                in_agent_dir = any(
                    p in {".claude", ".cursor", ".codex", ".gemini", ".openclaw", ".agents", ".windsurf"}
                    for p in lower_parts
                )

                # 1. MCP config files (also check settings.json inside .claude/.gemini for mcpServers)
                if fname in MCP_CONFIG_NAMES or (
                    fname in {"settings.json", "settings.local.json"} and in_agent_dir
                ):
                    seen_files.add(resolved)
                    mcp_items = _parse_mcp_json(fpath, display_path)
                    discovered.extend(mcp_items)
                    continue

                # 2. Exact known instruction files
                if fname in EXACT_INSTRUCTION_FILES:
                    seen_files.add(resolved)
                    harness, category = EXACT_INSTRUCTION_FILES[fname]
                    item = _build_markdown_item(fpath, display_path, harness, category)
                    if item:
                        discovered.append(item)
                    continue

                # 3. SKILL.md files anywhere
                if fname.upper() == "SKILL.MD":
                    seen_files.add(resolved)
                    harness = _detect_harness_from_path(rel_parts)
                    item = _build_markdown_item(fpath, display_path, harness, "skill")
                    if item:
                        discovered.append(item)
                    continue

                # 4. Cursor .mdc rules or markdown inside agent dirs (.claude/commands, .claude/agents, .cursor/rules)
                if in_agent_dir and fpath.suffix.lower() in {".md", ".mdc"}:
                    seen_files.add(resolved)
                    harness = _detect_harness_from_path(rel_parts)
                    if "rules" in lower_parts or fpath.suffix.lower() == ".mdc":
                        cat = "rule"
                    elif "commands" in lower_parts:
                        cat = "command"
                    elif "agents" in lower_parts:
                        cat = "agent"
                    elif "skills" in lower_parts:
                        cat = "skill"
                    else:
                        cat = "instruction"
                    item = _build_markdown_item(fpath, display_path, harness, cat)
                    if item:
                        discovered.append(item)

    discovered.sort(key=lambda x: x.tokens, reverse=True)
    return discovered


def default_home_roots() -> list[Path]:
    """Return existing user-level AI agent config directories in $HOME."""
    home = Path.home()
    candidates = [
        home / ".claude",
        home / ".cursor",
        home / ".codex",
        home / ".gemini",
        home / ".openclaw",
        home / ".agents",
    ]
    return [p for p in candidates if p.exists()]
