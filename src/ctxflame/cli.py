"""Command-line interface for ctxflame v0.2.0."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
import tempfile
from pathlib import Path
from typing import Sequence

from ctxflame import __version__
from ctxflame.card import render_share_card_svg
from ctxflame.collisions import detect_collisions
from ctxflame.demo_fixture import create_demo_workspace
from ctxflame.diet import build_diet_profiles
from ctxflame.html_report import render_html_flamegraph
from ctxflame.models import SEVERITY_ORDER, ScanReport
from ctxflame.replay import (
    create_demo_session_jsonl,
    parse_jsonl_session,
    render_replay_html,
    render_replay_terminal,
)
from ctxflame.scanner import default_home_roots, scan_paths
from ctxflame.security import audit_items, to_sarif
from ctxflame.switcher import apply_profile, restore_backup
from ctxflame.terminal_ui import render_terminal_report, should_use_color

logger = logging.getLogger("ctxflame")


def run_scan(
    roots: list[Path],
    context_window: int = 200_000,
    price_per_1m: float = 3.0,
    collision_threshold: float = 0.28,
) -> ScanReport:
    """Execute a full scan, security audit, collision check, and diet clustering."""
    items = scan_paths(roots)
    findings = audit_items(items)
    collisions = detect_collisions(items, threshold=collision_threshold)
    profiles = build_diet_profiles(items)
    return ScanReport(
        version=__version__,
        scanned_at=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        roots=[str(r.expanduser().resolve()) for r in roots],
        context_window=context_window,
        price_per_1m_input=price_per_1m,
        items=items,
        findings=findings,
        collisions=collisions,
        profiles=profiles,
    )


def _resolve_roots(paths: list[str], include_home: bool) -> list[Path]:
    roots = [Path(p) for p in paths] if paths else [Path.cwd()]
    if include_home:
        for hp in default_home_roots():
            if hp not in roots:
                roots.append(hp)
    return roots


def _render_markdown_summary(report: ScanReport) -> str:
    sev = report.severity_counts()
    lines = [
        f"# ctxflame Report (Grade {report.health_grade})",
        "",
        f"- **Pre-Turn Context Tax:** `{report.total_tokens:,}` tokens (`{report.window_pct:.1f}%` of `{report.context_window:,}` window)",
        f"- **Assets Scanned:** {len(report.items)}",
        f"- **Security Findings:** {sev['CRITICAL']} Critical, {sev['HIGH']} High, {sev['MEDIUM']} Medium, {sev['LOW']} Low",
        f"- **Trigger Collisions:** {len(report.collisions)} pair(s)",
        "",
        "## Top Context Offenders",
        "| Item | Harness | Category | Tokens | % Window | Mode |",
        "|---|---|---|---:|---:|---|",
    ]
    for item in report.items[:15]:
        pct = (item.tokens / max(1, report.context_window)) * 100.0
        lines.append(
            f"| `{item.name}` | {item.harness} | {item.category} | {item.tokens:,} | {pct:.2f}% | {item.estimation_mode} |"
        )
    if report.findings:
        lines.extend(["", "## Security Findings", "| Severity | Rule | Location | Title |", "|---|---|---|---|"])
        for f in report.findings:
            lines.append(f"| **{f.severity}** | `{f.rule_id}` | `{f.path}:{f.line}` | {f.title} |")
    return "\n".join(lines) + "\n"


def _cmd_scan(args: argparse.Namespace) -> int:
    roots = _resolve_roots(args.paths, args.include_home)
    report = run_scan(roots, context_window=args.window, price_per_1m=args.price_per_1m)

    if args.format == "json":
        output = json.dumps(report.to_dict(), indent=2)
    elif args.format == "sarif":
        output = json.dumps(to_sarif(report), indent=2)
    elif args.format == "markdown":
        output = _render_markdown_summary(report)
    else:
        output = render_terminal_report(
            report,
            top_n=args.top,
            use_color=should_use_color(getattr(args, "no_color", False)),
        )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"Wrote {args.format} report to {out_path}")
    else:
        print(output)

    if args.fail_on:
        min_level = SEVERITY_ORDER[args.fail_on.upper()]
        if any(SEVERITY_ORDER.get(f.severity, 0) >= min_level for f in report.findings):
            return 2
    return 0


def _cmd_flame(args: argparse.Namespace) -> int:
    roots = _resolve_roots(args.paths, args.include_home)
    report = run_scan(roots, context_window=args.window, price_per_1m=args.price_per_1m)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_html_flamegraph(report), encoding="utf-8")
    print(
        f"Generated interactive HTML flamegraph: {out_path.resolve()} "
        f"({report.total_tokens:,} tokens across {len(report.items)} items, Grade {report.health_grade})"
    )
    return 0


def _cmd_card(args: argparse.Namespace) -> int:
    roots = _resolve_roots(args.paths, args.include_home)
    report = run_scan(roots, context_window=args.window, price_per_1m=args.price_per_1m)
    svg = render_share_card_svg(report, title=args.title)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    print(f"Generated shareable 1200x630 Context Receipt SVG: {out_path.resolve()} ({report.total_tokens:,} tok, Grade {report.health_grade})")
    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    args.top = 5
    return _cmd_scan(args)


def _cmd_diet(args: argparse.Namespace) -> int:
    roots = _resolve_roots(args.paths, args.include_home)
    report = run_scan(roots, context_window=args.window, price_per_1m=args.price_per_1m)
    item_by_id = {i.id: i for i in report.items}
    payload = {
        "generated_at": report.scanned_at,
        "total_tokens_before": report.total_tokens,
        "profiles": {
            p.name: {
                "description": p.description,
                "tokens_after": p.tokens_after,
                "tokens_saved": p.tokens_saved,
                "pct_saved": p.pct_saved,
                "keep": [item_by_id[iid].path for iid in p.kept_item_ids if iid in item_by_id],
                "disable": [item_by_id[iid].path for iid in p.disabled_item_ids if iid in item_by_id],
            }
            for p in report.profiles
        },
    }
    if args.write:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {len(report.profiles)} diet profiles to {out_path.resolve()}")
    else:
        print(json.dumps(payload, indent=2))
    return 0


def _cmd_apply(args: argparse.Namespace) -> int:
    root = Path(args.path).expanduser().resolve()
    report = run_scan([root], context_window=args.window, price_per_1m=args.price_per_1m)
    try:
        res = apply_profile(root, report, args.profile, execute=args.yes)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    mode = "APPLIED" if not res.dry_run else "DRY-RUN (pass --yes to apply)"
    print(f"ctxflame apply [{res.profile_name}] — {mode}")
    print(f"  Tokens: {res.tokens_before:,} -> {res.tokens_after:,} (saves {res.tokens_saved:,} tok)")
    print(f"  MCP servers to disable ({len(res.disabled_mcps)}): {', '.join(res.disabled_mcps) or 'none'}")
    print(f"  Skills/rules to stash  ({len(res.stashed_files)}): {', '.join(res.stashed_files[:6]) or 'none'}")
    if res.backup_id:
        print(f"  Backup saved: .ctxflame/backups/{res.backup_id}/ (run `ctxflame restore {root}` to undo)")
    return 0


def _cmd_restore(args: argparse.Namespace) -> int:
    root = Path(args.path).expanduser().resolve()
    try:
        info = restore_backup(root, backup_id=args.backup_id)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(
        f"Restored backup {info['backup_id']} (profile '{info['profile']}'): "
        f"{info['restored_mcp_configs']} MCP config(s), {info['restored_files']} stashed file(s)."
    )
    return 0


def _cmd_replay(args: argparse.Namespace) -> int:
    tmp = None
    try:
        if args.demo or not args.session:
            tmp = tempfile.TemporaryDirectory(prefix="ctxflame_replay_")
            sess_path = create_demo_session_jsonl(Path(tmp.name) / "demo_session.jsonl")
        else:
            sess_path = Path(args.session).expanduser().resolve()
            if not sess_path.exists():
                print(f"Error: session log not found: {sess_path}", file=sys.stderr)
                return 1

        report = parse_jsonl_session(sess_path, price_per_1m=args.price_per_1m)
        print(render_replay_terminal(report))
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(render_replay_html(report), encoding="utf-8")
            print(f"Interactive replay scrubber saved to: {out_path.resolve()}")
        return 0
    finally:
        if tmp is not None:
            tmp.cleanup()


def _cmd_diff(args: argparse.Namespace) -> int:
    base_path = Path(args.base)
    head_path = Path(args.head)
    if not base_path.exists() or not head_path.exists():
        print("Error: both --base and --head JSON snapshot files must exist.", file=sys.stderr)
        return 1
    base = json.loads(base_path.read_text(encoding="utf-8"))
    head = json.loads(head_path.read_text(encoding="utf-8"))

    b_tok = int(base.get("summary", {}).get("total_tokens", 0))
    h_tok = int(head.get("summary", {}).get("total_tokens", 0))
    delta = h_tok - b_tok
    sign = "+" if delta >= 0 else ""

    b_items = {i["name"]: i["tokens"] for i in base.get("items", [])}
    h_items = {i["name"]: i["tokens"] for i in head.get("items", [])}
    all_names = sorted(set(b_items) | set(h_items))

    print(f"ctxflame diff: {b_tok:,} -> {h_tok:,} tokens ({sign}{delta:,} tok)")
    changes = []
    for name in all_names:
        d = h_items.get(name, 0) - b_items.get(name, 0)
        if d != 0:
            changes.append((abs(d), d, name))
    for _, d, name in sorted(changes, reverse=True)[:15]:
        s = "+" if d > 0 else ""
        print(f"  {s}{d:>6,} tok  {name}")
    if not changes:
        print("  No token changes detected.")
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    if args.workspace_dir:
        demo_dir = Path(args.workspace_dir)
        create_demo_workspace(demo_dir)
        cleanup = False
    else:
        tmp = tempfile.TemporaryDirectory(prefix="ctxflame_demo_")
        demo_dir = Path(tmp.name)
        create_demo_workspace(demo_dir)
        cleanup = True

    try:
        report = run_scan([demo_dir], context_window=args.window, price_per_1m=args.price_per_1m)
        print(
            render_terminal_report(
                report,
                top_n=12,
                use_color=should_use_color(getattr(args, "no_color", False)),
            )
        )
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(render_html_flamegraph(report), encoding="utf-8")
            print(f"\nInteractive demo flamegraph saved to: {out_path.resolve()}")
        if args.card:
            card_path = Path(args.card)
            card_path.parent.mkdir(parents=True, exist_ok=True)
            card_path.write_text(render_share_card_svg(report), encoding="utf-8")
            print(f"Shareable Context Receipt SVG saved to: {card_path.resolve()}")
        return 0
    finally:
        if cleanup:
            tmp.cleanup()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ctxflame",
        description="Context Flamegraph, Security X-Ray, Session Replay & Profile Switcher for AI Coding Agents.",
    )
    parser.add_argument("--version", action="version", version=f"ctxflame {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose debug logging.")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI colors.")

    def add_common_scan_args(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("paths", nargs="*", help="Directories to scan (defaults to current directory).")
        sp.add_argument("--include-home", action="store_true", help="Also scan ~/.claude, ~/.cursor, ~/.codex, ~/.gemini.")
        sp.add_argument("--window", type=int, default=200_000, help="Target context window size in tokens (default: 200000).")
        sp.add_argument("--price-per-1m", type=float, default=3.0, help="Input token price per 1M tokens in USD (default: 3.0).")
        sp.add_argument("--no-color", action="store_true", default=argparse.SUPPRESS, help="Disable ANSI colors.")

    sub = parser.add_subparsers(dest="command")

    p_scan = sub.add_parser("scan", help="Scan workspace for pre-turn context tax, security risks, and collisions.")
    add_common_scan_args(p_scan)
    p_scan.add_argument("--top", type=int, default=12, help="Max top offenders to display.")
    p_scan.add_argument("--format", choices=["text", "json", "sarif", "markdown"], default="text")
    p_scan.add_argument("-o", "--output", help="Write output to file instead of stdout.")
    p_scan.add_argument("--fail-on", choices=["low", "medium", "high", "critical"], help="Exit with code 2 if finding >= severity.")
    p_scan.set_defaults(func=_cmd_scan)

    p_flame = sub.add_parser("flame", help="Generate self-contained interactive HTML/SVG context flamegraph.")
    add_common_scan_args(p_flame)
    p_flame.add_argument("-o", "--output", default="ctxflame_report.html", help="Output HTML file path.")
    p_flame.set_defaults(func=_cmd_flame)

    p_card = sub.add_parser("card", help="Generate a shareable 1200x630 'Context Receipt' SVG card for X & GitHub.")
    add_common_scan_args(p_card)
    p_card.add_argument("-o", "--output", default="ctxflame_card.svg", help="Output SVG file path.")
    p_card.add_argument("--title", default="AI Coding Agent Context Receipt", help="Custom card subtitle.")
    p_card.set_defaults(func=_cmd_card)

    p_audit = sub.add_parser("audit", help="Run 18-rule static security & prompt-injection audit (supports SARIF).")
    add_common_scan_args(p_audit)
    p_audit.add_argument("--format", choices=["text", "json", "sarif", "markdown"], default="text")
    p_audit.add_argument("-o", "--output", help="Write audit output to file.")
    p_audit.add_argument("--fail-on", choices=["low", "medium", "high", "critical"], default=None)
    p_audit.set_defaults(func=_cmd_audit)

    p_diet = sub.add_parser("diet", help="Generate lean task profiles (minimal, frontend, backend, devops, research).")
    add_common_scan_args(p_diet)
    p_diet.add_argument("--write", action="store_true", help="Write profiles JSON to disk.")
    p_diet.add_argument("-o", "--output", default=".ctxflame/profiles.json", help="Output profiles JSON path.")
    p_diet.set_defaults(func=_cmd_diet)

    p_apply = sub.add_parser("apply", help="Safely apply a lean diet profile (dry-run by default; reversible via `restore`).")
    p_apply.add_argument("profile", help="Profile name: minimal, frontend, backend, devops, research.")
    p_apply.add_argument("path", nargs="?", default=".", help="Workspace directory (default: current directory).")
    p_apply.add_argument("--yes", action="store_true", help="Execute changes after creating a reversible backup.")
    p_apply.add_argument("--window", type=int, default=200_000)
    p_apply.add_argument("--price-per-1m", type=float, default=3.0)
    p_apply.set_defaults(func=_cmd_apply)

    p_restore = sub.add_parser("restore", help="Restore the latest `.ctxflame` backup byte-for-byte.")
    p_restore.add_argument("path", nargs="?", default=".", help="Workspace directory (default: current directory).")
    p_restore.add_argument("--backup-id", default=None, help="Specific backup ID to restore (defaults to latest).")
    p_restore.set_defaults(func=_cmd_restore)

    p_replay = sub.add_parser("replay", help="Time-travel debug a Claude Code / Codex `.jsonl` session & detect doom loops.")
    p_replay.add_argument("session", nargs="?", help="Path to `.jsonl` session transcript (or pass `--demo`).")
    p_replay.add_argument("--demo", action="store_true", help="Run on a built-in realistic 12-turn doom-loop transcript.")
    p_replay.add_argument("--price-per-1m", type=float, default=3.0)
    p_replay.add_argument("-o", "--output", default="ctxflame_replay.html", help="Output interactive HTML scrubber path.")
    p_replay.set_defaults(func=_cmd_replay)

    p_diff = sub.add_parser("diff", help="Compare two `ctxflame scan --format json` snapshots.")
    p_diff.add_argument("--base", required=True, help="Baseline JSON snapshot path.")
    p_diff.add_argument("--head", required=True, help="New JSON snapshot path.")
    p_diff.set_defaults(func=_cmd_diff)

    p_demo = sub.add_parser("demo", help="Run ctxflame on a realistic built-in sample workspace (zero risk).")
    p_demo.add_argument("--window", type=int, default=200_000)
    p_demo.add_argument("--price-per-1m", type=float, default=3.0)
    p_demo.add_argument("-o", "--output", default="ctxflame_demo.html", help="Optional HTML flamegraph output path.")
    p_demo.add_argument("--card", default=None, help="Optional shareable 1200x630 SVG card output path.")
    p_demo.add_argument("--workspace-dir", help="Keep generated demo fixture in this directory.")
    p_demo.add_argument("--no-color", action="store_true", default=argparse.SUPPRESS, help="Disable ANSI colors.")
    p_demo.set_defaults(func=_cmd_demo)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass
    parser = build_parser()
    raw_args = list(argv) if argv is not None else sys.argv[1:]
    if not raw_args or (raw_args[0].startswith("-") and raw_args[0] not in {"-h", "--help", "--version"}):
        raw_args = ["scan", *raw_args]

    args = parser.parse_args(raw_args)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    if getattr(args, "window", 1) <= 0:
        print("Error: --window must be a positive integer.", file=sys.stderr)
        return 1
    if not hasattr(args, "func"):
        parser.print_help()
        return 0
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
