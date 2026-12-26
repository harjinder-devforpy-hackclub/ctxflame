"""Rich zero-dependency ANSI terminal renderer for ctxflame reports."""

from __future__ import annotations

import collections
import os
import sys

from ctxflame.models import ScanReport


class Palette:
    """ANSI escape helpers respecting NO_COLOR and non-TTY streams."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    def wrap(self, code: str, text: str) -> str:
        if not self.enabled:
            return text
        return f"\033[{code}m{text}\033[0m"

    def bold(self, t: str) -> str:
        return self.wrap("1", t)

    def dim(self, t: str) -> str:
        return self.wrap("2", t)

    def red(self, t: str) -> str:
        return self.wrap("1;31", t)

    def orange(self, t: str) -> str:
        return self.wrap("38;5;208", t)

    def yellow(self, t: str) -> str:
        return self.wrap("1;33", t)

    def green(self, t: str) -> str:
        return self.wrap("1;32", t)

    def cyan(self, t: str) -> str:
        return self.wrap("1;36", t)

    def magenta(self, t: str) -> str:
        return self.wrap("1;35", t)

    def blue(self, t: str) -> str:
        return self.wrap("1;34", t)


HARNESS_COLORS = {
    "claude": "38;5;208",   # warm orange
    "mcp": "38;5;196",      # crimson
    "cursor": "38;5;39",    # sky blue
    "codex": "38;5;42",     # emerald
    "gemini": "38;5;141",   # violet
    "openclaw": "38;5;214", # gold
    "universal": "38;5;246",
}


def should_use_color(no_color_flag: bool = False) -> bool:
    if no_color_flag or os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return sys.stdout.isatty()


def _fmt_k(tokens: int) -> str:
    if tokens >= 1000:
        return f"{tokens:,} tok"
    return f"{tokens} tok"


def render_terminal_report(
    report: ScanReport,
    top_n: int = 12,
    use_color: bool = True,
    width: int = 86,
) -> str:
    """Render a full ANSI icicle chart, top offenders, security X-ray, collisions, and diet summary."""
    p = Palette(enabled=use_color)
    out: list[str] = []

    grade = report.health_grade
    grade_styled = (
        p.green(f"GRADE {grade}")
        if grade in {"A", "B"}
        else (p.yellow(f"GRADE {grade}") if grade == "C" else p.red(f"GRADE {grade}"))
    )

    out.append(p.bold(f"ctxflame v{report.version}") + p.dim(" — AI Coding Agent Context Flamegraph & Security X-Ray"))
    out.append(p.dim("─" * width))

    if not report.items:
        out.append(p.yellow("No AI coding-agent configs, SKILL.md files, or MCP servers found in target roots."))
        out.append(p.dim("Tip: run `ctxflame demo` to inspect a realistic multi-harness workspace, or pass `--include-home`."))
        return "\n".join(out)

    # Executive Metrics Row
    sev = report.severity_counts()
    monthly = report.estimated_monthly_cost()
    out.append(
        f"  Pre-Turn Tax : {p.bold(p.orange(f'{report.total_tokens:,} tokens'))} "
        f"({p.bold(f'{report.window_pct:.1f}%')} of {report.context_window:,} window)   {grade_styled}"
    )
    out.append(
        f"  Assets Found : {p.bold(str(len(report.items)))} items   "
        f"Est. Uncached Burn: {p.bold(f'${monthly:,.2f}/mo')} (80 turns/day @ ${report.price_per_1m_input:.2f}/1M)"
    )
    out.append(
        f"  Security     : {p.red(str(sev['CRITICAL']) + ' CRIT')}  "
        f"{p.orange(str(sev['HIGH']) + ' HIGH')}  "
        f"{p.yellow(str(sev['MEDIUM']) + ' MED')}  "
        f"{p.dim(str(sev['LOW']) + ' LOW')}   |  "
        f"Collisions: {p.magenta(str(len(report.collisions)) + ' pairs')}"
    )
    out.append("")

    # Proportional ANSI Icicle Bar by Harness
    out.append(p.bold("CONTEXT BUDGET ICICLE (by Harness)"))
    by_harness: dict[str, int] = collections.Counter()
    for item in report.items:
        by_harness[item.harness] += item.tokens

    bar_width = max(40, width - 4)
    total = max(1, report.total_tokens)
    bar_segments: list[str] = []
    legend_parts: list[str] = []
    for harness, toks in by_harness.most_common():
        seg_len = max(1, int(round((toks / total) * bar_width)))
        color_code = HARNESS_COLORS.get(harness, "38;5;246")
        label = f" {harness} " if seg_len >= len(harness) + 2 else ""
        fill = (label + "█" * max(0, seg_len - len(label)))[:seg_len]
        bar_segments.append(p.wrap(color_code, fill))
        pct = (toks / total) * 100.0
        legend_parts.append(p.wrap(color_code, f"■ {harness}") + f" {toks:,} ({pct:.0f}%)")

    out.append("  " + "".join(bar_segments))
    out.append("  " + "  ".join(legend_parts))
    out.append("")

    # Top Context Offenders
    out.append(p.bold(f"TOP {min(top_n, len(report.items))} CONTEXT OFFENDERS"))
    max_tok = max((i.tokens for i in report.items), default=1)
    for idx, item in enumerate(report.items[:top_n], start=1):
        bar_n = max(1, int(round((item.tokens / max_tok) * 20)))
        bar = p.wrap(HARNESS_COLORS.get(item.harness, "38;5;208"), "▓" * bar_n) + p.dim("░" * (20 - bar_n))
        est_tag = p.dim("~est") if item.estimation_mode != "exact_file" else "    "
        name_col = item.name[:26].ljust(26)
        harness_col = f"[{item.harness}:{item.category[:5]}]".ljust(16)
        tok_col = f"{item.tokens:>6,} tok"
        pct_col = f"{(item.tokens / report.context_window) * 100:4.1f}%"
        out.append(f"  {idx:>2}. {p.bold(name_col)} {p.dim(harness_col)} {bar} {p.bold(tok_col)} {p.dim(pct_col)} {est_tag}")
    out.append("")

    # Security X-Ray
    if report.findings:
        out.append(p.bold(f"SECURITY & PROMPT-INJECTION X-RAY ({len(report.findings)} findings)"))
        for f in report.findings[:10]:
            sev_badge = {
                "CRITICAL": p.red("[CRIT]"),
                "HIGH": p.orange("[HIGH]"),
                "MEDIUM": p.yellow("[MED ]"),
                "LOW": p.dim("[LOW ]"),
            }.get(f.severity, f.severity)
            out.append(f"  {sev_badge} {p.bold(f.rule_id)} {f.title}")
            out.append(f"         {p.dim(f'{f.path}:{f.line} ({f.item_name})')}  {p.dim('->')} {f.snippet[:62]}")
        if len(report.findings) > 10:
            out.append(p.dim(f"  ... and {len(report.findings) - 10} more findings (run `ctxflame audit` for full list)."))
        out.append("")

    # Trigger Collisions
    if report.collisions:
        out.append(p.bold(f"SKILL TRIGGER COLLISIONS ({len(report.collisions)} overlapping pairs)"))
        for c in report.collisions[:5]:
            shared = ", ".join(c.shared_terms[:5])
            out.append(
                f"  {p.magenta('⚡')} {p.bold(c.item_a_name)} <-> {p.bold(c.item_b_name)} "
                f"({p.yellow(f'{int(c.similarity * 100)}% overlap')}: {p.dim(shared)})"
            )
        out.append("")

    # Diet Profiles
    if report.profiles:
        out.append(p.bold("RECOMMENDED DIET PROFILES (run `ctxflame diet --write` to export)"))
        for prof in report.profiles:
            out.append(
                f"  {p.cyan(prof.name.ljust(10))} "
                f"{prof.tokens_after:>6,} tok  "
                f"{p.green(f'(-{prof.pct_saved:4.1f}% / saves {prof.tokens_saved:,} tok)')}  "
                f"{p.dim(prof.description[:44])}"
            )

    out.append(p.dim("─" * width))
    return "\n".join(out)
