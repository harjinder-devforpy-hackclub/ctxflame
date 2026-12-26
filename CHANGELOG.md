# Changelog

All notable changes to `ctxflame` are documented in this file.

## [0.2.0] - 2026-12-25

### Added
- `ctxflame card`: Zero-dependency 1200×630 shareable dark-mode "Context Receipt" SVG generator for X/Twitter and GitHub READMEs.
- `ctxflame apply <profile>` and `ctxflame restore`: Reversible diet profile switcher (dry-run by default) that disables non-profile MCP servers and stashes unused skills/rules into timestamped `.ctxflame/backups/` with byte-for-byte restore.
- `ctxflame replay [session.jsonl] [--demo]`: Time-travel debugger and doom-loop detector for Claude Code / Codex `.jsonl` session transcripts, with ANSI timeline and offline interactive HTML scrubber (`ctxflame_replay.html`).
- `skills/ctxflame/SKILL.md`: Bundled installable agent skill for self-auditing workspaces in Claude Code, Codex, and Gemini CLI.

### Fixed
- Ignore `.ctxflame/` inside the workspace scanner so stashed backup files are never re-counted after `ctxflame apply`.
- Handle `ctxflame apply` cleanly on empty workspaces with zero discovered context assets.

## [0.1.0] - 2026-12-25

### Added
- Initial release of `ctxflame` with multi-harness scanner (`Claude Code`, `Cursor`, `Codex`, `Gemini CLI`, `OpenClaw`, `MCP`).
- Deterministic zero-dependency BPE-calibrated token estimator and ANSI terminal icicle/X-ray renderer.
- 18-rule static security and prompt-injection scanner (`CF-SEC-001`–`CF-SEC-018`) with SARIF 2.1.0 export.
- Jaccard skill-trigger collision detector and 5-profile context diet calculator (`minimal`, `frontend`, `backend`, `devops`, `research`).
- Self-contained offline interactive HTML/SVG flamegraph (`ctxflame flame`) with live Diet Simulator.
- Built-in zero-risk `ctxflame demo` fixture and `ctxflame diff` snapshot comparator.
