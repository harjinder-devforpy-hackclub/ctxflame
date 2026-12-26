---
name: ctxflame-self-audit
description: Audit this workspace's AI coding-agent context bloat, SKILL.md security risks, MCP server token tax, and skill trigger collisions using ctxflame.
allowed-tools: Bash, Read
---

# `ctxflame` Self-Audit Skill

Use this skill whenever the user asks to check context window bloat, audit installed skills or `.mcp.json` security, detect overlapping skill triggers, or switch to a leaner agent profile.

## Workflow
1. Run `ctxflame scan . --include-home` to inspect pre-turn token tax, health grade, security findings, and skill collisions.
2. If high or critical security findings appear, run `ctxflame audit . --format markdown` and present the exact file path, line number, rule ID, and remediation for each finding.
3. To visualize context allocation interactively, run `ctxflame flame . -o ctxflame_report.html` and tell the user where the offline HTML flamegraph was saved.
4. To slim down context before a focused task, preview a diet profile first with `ctxflame apply <profile>` (dry-run by default) and only pass `--yes` after the user confirms.
