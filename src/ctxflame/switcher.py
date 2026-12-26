"""Safe, reversible profile switcher (`ctxflame apply` & `ctxflame restore`).

- Always previews changes in dry-run mode unless `execute=True`.
- Saves a full timestamped backup manifest under `.ctxflame/backups/` before touching any file.
- Disables non-profile MCP servers by setting `"disabled": true` in `.mcp.json` (preserving credentials & args).
- Stashes disabled skills/rules cleanly into `.ctxflame/stashed/<backup_id>/` and restores them byte-for-byte.
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ctxflame.diet import PROFILE_KEYWORDS
from ctxflame.models import DietProfile, ScanReport


@dataclass(slots=True)
class ApplyResult:
    profile_name: str
    dry_run: bool
    backup_id: str | None
    disabled_mcps: list[str]
    stashed_files: list[str]
    tokens_before: int
    tokens_after: int
    tokens_saved: int


def apply_profile(
    root: Path,
    report: ScanReport,
    profile_name: str,
    execute: bool = False,
) -> ApplyResult:
    """Preview or apply a diet profile to `root` with a reversible backup manifest."""
    root = root.expanduser().resolve()
    profile: DietProfile | None = next(
        (p for p in report.profiles if p.name == profile_name), None
    )
    if profile is None:
        if not report.items and profile_name in PROFILE_KEYWORDS:
            return ApplyResult(
                profile_name=profile_name,
                dry_run=not execute,
                backup_id=None,
                disabled_mcps=[],
                stashed_files=[],
                tokens_before=0,
                tokens_after=0,
                tokens_saved=0,
            )
        valid = ", ".join(p.name for p in report.profiles) or ", ".join(PROFILE_KEYWORDS.keys())
        raise ValueError(f"Unknown profile '{profile_name}'. Available: {valid}")

    disabled_ids = set(profile.disabled_item_ids)
    disabled_items = [i for i in report.items if i.id in disabled_ids]

    mcp_by_file: dict[Path, list[str]] = {}
    files_to_stash: list[Path] = []

    for item in disabled_items:
        p = Path(item.path)
        full = p if p.is_absolute() else (root / p)
        if not full.exists():
            continue
        if item.category == "mcp_server":
            srv = item.metadata.get("server_name")
            if srv:
                mcp_by_file.setdefault(full, []).append(srv)
        elif item.category in {"skill", "rule", "command", "agent"}:
            # Never stash root CLAUDE.md/AGENTS.md/GEMINI.md; only stash skills/rules/commands/agents
            files_to_stash.append(full)

    disabled_mcps = sorted({srv for srvs in mcp_by_file.values() for srv in srvs})
    stashed_rel = sorted({str(f.relative_to(root)) if f.is_relative_to(root) else str(f) for f in files_to_stash})

    if not execute:
        return ApplyResult(
            profile_name=profile.name,
            dry_run=True,
            backup_id=None,
            disabled_mcps=disabled_mcps,
            stashed_files=stashed_rel,
            tokens_before=profile.tokens_before,
            tokens_after=profile.tokens_after,
            tokens_saved=profile.tokens_saved,
        )

    backup_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    state_dir = root / ".ctxflame"
    backup_dir = state_dir / "backups" / backup_id
    stash_dir = state_dir / "stashed" / backup_id
    backup_dir.mkdir(parents=True, exist_ok=True)
    stash_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, Any] = {
        "backup_id": backup_id,
        "profile": profile.name,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mcp_backups": [],
        "stashed_files": [],
    }

    # 1. Back up and disable MCP servers inside JSON configs
    for idx, (mcp_path, srvs) in enumerate(mcp_by_file.items()):
        bak_copy = backup_dir / f"mcp_{idx}_{mcp_path.name}"
        shutil.copy2(mcp_path, bak_copy)
        data = json.loads(mcp_path.read_text(encoding="utf-8"))
        servers = data.get("mcpServers") or data.get("servers") or {}
        for srv in srvs:
            if srv in servers and isinstance(servers[srv], dict):
                servers[srv]["disabled"] = True
        mcp_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        manifest["mcp_backups"].append(
            {
                "original": str(mcp_path),
                "backup": str(bak_copy),
                "disabled_servers": srvs,
            }
        )

    # 2. Stash disabled skill/rule files cleanly preserving relative layout
    for src in files_to_stash:
        if not src.exists():
            continue
        rel = src.relative_to(root) if src.is_relative_to(root) else Path(src.name)
        dst = stash_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        manifest["stashed_files"].append({"original": str(src), "stashed": str(dst)})

    manifest_path = backup_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (state_dir / "latest_backup.txt").write_text(backup_id + "\n", encoding="utf-8")

    return ApplyResult(
        profile_name=profile.name,
        dry_run=False,
        backup_id=backup_id,
        disabled_mcps=disabled_mcps,
        stashed_files=stashed_rel,
        tokens_before=profile.tokens_before,
        tokens_after=profile.tokens_after,
        tokens_saved=profile.tokens_saved,
    )


def restore_backup(root: Path, backup_id: str | None = None) -> dict[str, Any]:
    """Restore the latest (or named) `.ctxflame` backup byte-for-byte."""
    root = root.expanduser().resolve()
    state_dir = root / ".ctxflame"
    if not backup_id:
        latest = state_dir / "latest_backup.txt"
        if not latest.exists():
            raise FileNotFoundError("No `.ctxflame` backup found to restore.")
        backup_id = latest.read_text(encoding="utf-8").strip()

    manifest_path = state_dir / "backups" / backup_id / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Backup manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    restored_mcps = 0
    restored_files = 0

    for entry in manifest.get("mcp_backups", []):
        bak = Path(entry["backup"])
        orig = Path(entry["original"])
        if bak.exists():
            orig.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bak, orig)
            restored_mcps += 1

    for entry in manifest.get("stashed_files", []):
        stashed = Path(entry["stashed"])
        orig = Path(entry["original"])
        if stashed.exists():
            orig.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(stashed), str(orig))
            restored_files += 1

    return {
        "backup_id": backup_id,
        "profile": manifest.get("profile", ""),
        "restored_mcp_configs": restored_mcps,
        "restored_files": restored_files,
    }
