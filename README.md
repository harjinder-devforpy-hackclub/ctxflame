<div align="center">

<img src="docs/assets/logo.png" alt="ctxflame logo" width="92" />

# ctxflame

**See what's silently eating 35,000+ tokens of your AI coding agent before you type a single word.**

`v0.2.0` · `Python 3.10+` · `Zero Dependencies` · `18 Security Rules (SARIF)` · `MIT License`

[Quickstart](#try-it-in-2-seconds-zero-risk) · [Flamegraph](#interactive-flamegraph--live-diet-simulator) · [Security X-Ray](#static-security-x-ray--ci) · [Replay & Collisions](#doom-loop-replay--skill-collisions) · [Commands](#commands)

<br />

<img src="docs/assets/cover.png" alt="ctxflame — Context Flamegraph & Security X-Ray" width="100%" />

</div>

**`ctxflame`** is a zero-dependency, 100% local **Context Flamegraph, Static Security X-Ray, Skill Collision Detector, Reversible Diet Switcher, and Doom-Loop Replay Debugger** for **Claude Code, Cursor, Codex, Gemini CLI, OpenClaw, and MCP**.

No API keys. No live proxy. No telemetry. Pure Python standard library (`>=3.10`). Installs in under 1 second.

---

## Try It in 2 Seconds (Zero Risk)

```bash
pip install -e .
ctxflame demo
```

`ctxflame demo` builds a realistic multi-harness bloated workspace in a temporary directory (never touching your real files), prints an ANSI icicle chart + security X-ray + collision matrix + diet savings, and writes a self-contained interactive HTML flamegraph (`ctxflame_demo.html`).

<div align="center">
  <img src="docs/assets/demo.gif" alt="ctxflame terminal demo" width="100%" />
</div>

---

## Why `ctxflame`?

Modern coding-agent setups quietly accumulate 30–80 `SKILL.md` files, giant `CLAUDE.md`/`AGENTS.md` handbooks, `.cursor/rules/*.mdc` rules, and 10–16 MCP servers. Before you type a single word:

1. **Silent Pre-Turn Context Tax** — Instruction files, skills, and MCP tool schemas routinely burn **20,000–65,000 tokens (10%–35% of your window)** on every turn, degrading reasoning and inflating token spend.
2. **Unreviewed Supply-Chain & Prompt-Injection Risk** — Teams run `npm audit` on packages, yet install community `SKILL.md` files instructing agents to run `curl | bash`, read `~/.aws/credentials`, or bypass `--dangerously-skip-permissions` with zero static checks.
3. **Silent Skill Trigger Collisions** — Overlapping React/UI or Git/PR skills fight over the same prompts across harnesses, causing unpredictable behavior.
4. **Runaway Agent Doom Loops** — When an agent gets stuck retrying the same failing `Bash` or `Edit` call, it can burn **300,000+ tokens** before you notice.

---

## Interactive Flamegraph & Live Diet Simulator

`ctxflame flame -o report.html` exports a **single offline HTML file** (zero external scripts or CDNs):
- **Zoomable SVG Flamegraph** — Drill down from `Root → Harness → Skill / MCP → Markdown Section`.
- **Live Diet Simulator** — Toggle individual skills and MCP servers on/off and watch pre-turn tokens, context window %, and monthly burn update live.
- **Reversible Diet Switcher** — Run `ctxflame apply devops --yes` to cut bloat by **78.7%** (`34,855 → 7,407 tok`) with automatic byte-for-byte backup, and undo anytime with `ctxflame restore`.

<div align="center">
  <img src="docs/assets/flamegraph_preview.png" alt="ctxflame interactive HTML flamegraph and live diet simulator" width="100%" />
</div>

---

## Doom-Loop Replay & Skill Collisions

- **Time-Travel Session Replay (`ctxflame replay --demo`)** — Parses `.jsonl` agent session logs, highlights repeated failing tool loops (catching **2 doom loops / 399,390 wasted tokens** in the demo trace), and exports an interactive HTML timeline scrubber.
- **Trigger Collision Detector** — Surfaces overlapping keyword triggers across Claude Code, Cursor, Codex, and Gemini CLI skills (`react-ui-pro ↔ cursor-react-ui` at **60%**, `git-pr-reviewer ↔ github-pr-ship` at **47%**).

<div align="center">
  <img src="docs/assets/security_replay_preview.png" alt="ctxflame doom-loop replay and skill collision detector" width="100%" />
</div>

---

## Shareable Context Receipt (`1200×630` SVG)

Generate a crisp receipt card of your workspace's context tax, security grade, and monthly burn for GitHub READMEs or X:

```bash
ctxflame card -o docs/assets/ctxflame_card.svg
```

<div align="center">
  <img src="docs/assets/ctxflame_card.svg" alt="ctxflame shareable context receipt card" width="88%" />
</div>

---

## Static Security X-Ray & CI

Run all **18 deterministic static security & prompt-injection rules** (`CF-SEC-001` through `CF-SEC-018`) locally or drop [`examples/github-action-ci.yml`](examples/github-action-ci.yml) into `.github/workflows/ctxflame.yml` to block unsafe skills or unpinned MCP servers on every pull request:

```bash
ctxflame audit . --format sarif -o ctxflame.sarif --fail-on high
```

---

## Commands

| Command | What It Does |
|---|---|
| `ctxflame scan [path]` | Prints ANSI icicle bar, top context offenders, security X-ray, trigger collisions, and diet savings. |
| `ctxflame scan --include-home` | Also scans `~/.claude`, `~/.cursor`, `~/.codex`, `~/.gemini`, `~/.openclaw`, and `~/.agents`. |
| `ctxflame flame -o report.html` | Exports a **self-contained, zero-CDN interactive HTML/SVG Flamegraph** with a live Diet Simulator. |
| `ctxflame audit --format sarif --fail-on high` | Runs all **18 static security & prompt-injection rules** and exports SARIF 2.1.0 for GitHub Code Scanning. |
| `ctxflame diet --write` | Clusters discovered skills & MCPs into lean task profiles (`minimal`, `frontend`, `backend`, `devops`, `research`). |
| `ctxflame apply <profile> --yes` | Safely applies a lean diet profile (disables unused MCPs & stashes skills) with automatic backup. |
| `ctxflame restore` | Restores the latest `.ctxflame` backup byte-for-byte. |
| `ctxflame replay --demo` | Time-travel debugs a `.jsonl` agent session, flagging tool doom-loops & exporting an HTML scrubber. |
| `ctxflame card -o card.svg` | Exports a **shareable 1200×630 Context Receipt SVG** designed for X & GitHub READMEs. |
| `ctxflame diff --base a.json --head b.json` | Shows exact per-item token deltas between two JSON snapshots for PR checks. |
| `ctxflame demo` | Runs the full pipeline on a built-in realistic bloated fixture workspace. |

---

## Sample CLI Output (`ctxflame demo`)

```text
ctxflame v0.2.0 — AI Coding Agent Context Flamegraph & Security X-Ray
──────────────────────────────────────────────────────────────────────────────────────
  Pre-Turn Tax : 34,855 tokens (17.4% of 200,000 window)   GRADE F
  Assets Found : 19 items   Est. Uncached Burn: $184.03/mo (80 turns/day @ $3.00/1M)
  Security     : 4 CRIT  6 HIGH  3 MED  1 LOW   |  Collisions: 4 pairs

TOP CONTEXT OFFENDERS
   1. mcp:github                 [mcp:mcp_s]      ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓  5,400 tok  2.7% ~est
   2. mcp:stripe                 [mcp:mcp_s]      ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░  5,100 tok  2.5% ~est
   3. mcp:playwright             [mcp:mcp_s]      ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░  4,600 tok  2.3% ~est
   4. mcp:notion                 [mcp:mcp_s]      ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░  4,100 tok  2.1% ~est
   5. CLAUDE.md                  [claude:instr]   ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░  3,942 tok  2.0%

SKILL TRIGGER COLLISIONS (4 overlapping pairs)
  ⚡ react-ui-pro <-> cursor-react-ui (60% overlap: accessible, components, design, layouts, react)
  ⚡ git-pr-reviewer <-> github-pr-ship (47% overlap: commit, diffs, git, github, inspect)

RECOMMENDED DIET PROFILES (run `ctxflame diet --write` to export)
  minimal       824 tok  (-97.6% / saves 34,031 tok)
  devops      7,407 tok  (-78.7% / saves 27,448 tok)
  frontend   11,282 tok  (-67.6% / saves 23,573 tok)
```

---

## Honest Scope, Estimation & Non-Goals

- **100% Local & Safe by Default**: `ctxflame` never makes network requests or invokes LLMs. All scan/audit/flame/card/replay commands are strictly read-only, and `ctxflame apply` runs in dry-run preview mode unless `--yes` is passed (always saving a byte-for-byte backup for `ctxflame restore`).
- **Transparent Token Estimation**: Markdown/instruction files are measured with a deterministic zero-dependency BPE-calibrated estimator (`exact_file`). For MCP servers where only a launch command (not a live `tools/list` schema) exists locally, `ctxflame` clearly labels counts as `~est` (`estimated_mcp_schema`) based on typical tool-schema footprints.
- **Static Analysis Only**: Security rules (`CF-SEC-001` through `CF-SEC-018`) perform deterministic static pattern analysis and do not execute or sandbox MCP servers.

---

## Development & Tests

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install --no-build-isolation -e .
python3 -m unittest discover -s tests -v
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`CONTRIBUTING.md`](CONTRIBUTING.md), and [`SECURITY.md`](SECURITY.md).

## License

MIT — see [`LICENSE`](LICENSE).
