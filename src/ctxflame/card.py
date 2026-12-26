"""Zero-dependency shareable 1200x630 SVG 'Context Receipt' card generator for X & GitHub."""

from __future__ import annotations

import collections
import html

from ctxflame.models import ScanReport

HARNESS_HEX = {
    "mcp": "#dc2626",
    "claude": "#ea580c",
    "cursor": "#0284c7",
    "codex": "#059669",
    "gemini": "#7c3aed",
    "openclaw": "#d97706",
    "universal": "#64748b",
}

GRADE_HEX = {
    "A": "#10b981",
    "B": "#10b981",
    "C": "#f59e0b",
    "D": "#ef4444",
    "F": "#ef4444",
}


def render_share_card_svg(report: ScanReport, title: str = "AI Coding Agent Context Receipt") -> str:
    """Render a crisp, high-contrast 1200x630 SVG card designed for X/Twitter & README embeds."""
    esc = html.escape
    sev = report.severity_counts()
    grade = report.health_grade
    grade_col = GRADE_HEX.get(grade, "#ef4444")
    monthly = report.estimated_monthly_cost()
    best_diet = report.profiles[0] if report.profiles else None
    best_saved = f"-{best_diet.pct_saved:.1f}% ({best_diet.tokens_saved:,} tok)" if best_diet else "N/A"

    # Harness proportional bar
    by_h: dict[str, int] = collections.Counter()
    for it in report.items:
        by_h[it.harness] += it.tokens

    bar_x, bar_y, bar_w, bar_h = 56, 232, 1088, 34
    total = max(1, report.total_tokens)
    bar_rects: list[str] = []
    legend_items: list[str] = []
    cx = float(bar_x)
    lx = 56
    for h, tok in by_h.most_common():
        seg_w = max(8.0, (tok / total) * bar_w)
        if cx + seg_w > bar_x + bar_w:
            seg_w = max(2.0, bar_x + bar_w - cx)
        col = HARNESS_HEX.get(h, "#64748b")
        bar_rects.append(
            f'<rect x="{cx:.1f}" y="{bar_y}" width="{max(2.0, seg_w - 2):.1f}" height="{bar_h}" rx="6" fill="{col}" />'
        )
        if seg_w > 78:
            bar_rects.append(
                f'<text x="{cx + 8:.1f}" y="{bar_y + 22}" fill="#ffffff" font-size="13" font-weight="700" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{esc(h.upper())}</text>'
            )
        cx += seg_w
        pct = (tok / total) * 100.0
        legend_items.append(
            f'<rect x="{lx}" y="278" width="12" height="12" rx="3" fill="{col}" />'
            f'<text x="{lx + 18}" y="289" fill="#cbd5e1" font-size="13" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{esc(h)} {tok:,} ({pct:.0f}%)</text>'
        )
        lx += 190

    # Top 5 offenders rows
    top_rows: list[str] = []
    max_tok = max((i.tokens for i in report.items), default=1)
    ry = 344
    for idx, item in enumerate(report.items[:5], start=1):
        col = HARNESS_HEX.get(item.harness, "#ea580c")
        fw = max(12, int((item.tokens / max_tok) * 260))
        top_rows.append(
            f'<text x="56" y="{ry}" fill="#94a3b8" font-size="14" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{idx}.</text>'
            f'<text x="82" y="{ry}" fill="#f8fafc" font-size="15" font-weight="700" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{esc(item.name[:24])}</text>'
            f'<rect x="340" y="{ry - 13}" width="260" height="14" rx="4" fill="#1e293b" />'
            f'<rect x="340" y="{ry - 13}" width="{fw}" height="14" rx="4" fill="{col}" />'
            f'<text x="615" y="{ry}" fill="#fb923c" font-size="14" font-weight="700" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{item.tokens:,} tok</text>'
        )
        ry += 38

    sec_lines = [
        f"{sev['CRITICAL']} Critical  ·  {sev['HIGH']} High",
        f"{sev['MEDIUM']} Medium   ·  {sev['LOW']} Low",
    ]
    svg_ns = "http:" + "//www.w3.org/2000/svg"
    return f"""<svg xmlns="{svg_ns}" width="1200" height="630" viewBox="0 0 1200 630">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0b1120"/>
      <stop offset="100%" stop-color="#111827"/>
    </linearGradient>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#f97316"/>
      <stop offset="100%" stop-color="#dc2626"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)" rx="20"/>
  <rect x="0" y="0" width="1200" height="8" fill="url(#accent)"/>

  <!-- Header -->
  <rect x="56" y="40" width="44" height="44" rx="11" fill="url(#accent)"/>
  <text x="66" y="69" fill="#ffffff" font-size="20" font-weight="800" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">CF</text>
  <text x="114" y="62" fill="#f8fafc" font-size="26" font-weight="800" font-family="ui-sans-serif,-apple-system,Segoe UI,sans-serif">ctxflame</text>
  <text x="114" y="83" fill="#94a3b8" font-size="14" font-family="ui-sans-serif,-apple-system,Segoe UI,sans-serif">{esc(title)}  ·  100% Local Static Scan</text>

  <!-- Grade Badge -->
  <rect x="976" y="38" width="168" height="58" rx="14" fill="#1e293b" stroke="{grade_col}" stroke-width="2"/>
  <text x="1060" y="61" text-anchor="middle" fill="#94a3b8" font-size="11" font-weight="700" font-family="ui-sans-serif,sans-serif">HEALTH GRADE</text>
  <text x="1060" y="86" text-anchor="middle" fill="{grade_col}" font-size="24" font-weight="800" font-family="ui-sans-serif,sans-serif">GRADE {esc(grade)}</text>

  <!-- Hero Stat Strip -->
  <rect x="56" y="114" width="346" height="96" rx="14" fill="#1e293b" stroke="#334155"/>
  <text x="76" y="140" fill="#94a3b8" font-size="12" font-weight="700" font-family="ui-sans-serif,sans-serif">PRE-TURN CONTEXT TAX</text>
  <text x="76" y="178" fill="#fb923c" font-size="34" font-weight="800" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{report.total_tokens:,} tok</text>
  <text x="76" y="198" fill="#cbd5e1" font-size="13" font-family="ui-sans-serif,sans-serif">{report.window_pct:.1f}% of {report.context_window:,} window ({len(report.items)} assets)</text>

  <rect x="426" y="114" width="346" height="96" rx="14" fill="#1e293b" stroke="#334155"/>
  <text x="446" y="140" fill="#94a3b8" font-size="12" font-weight="700" font-family="ui-sans-serif,sans-serif">EST. MONTHLY UNCACHED BURN</text>
  <text x="446" y="178" fill="#f8fafc" font-size="34" font-weight="800" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">${monthly:,.2f}/mo</text>
  <text x="446" y="198" fill="#cbd5e1" font-size="13" font-family="ui-sans-serif,sans-serif">80 turns/day @ ${report.price_per_1m_input:.2f}/1M input tokens</text>

  <rect x="796" y="114" width="348" height="96" rx="14" fill="#1e293b" stroke="#334155"/>
  <text x="816" y="140" fill="#94a3b8" font-size="12" font-weight="700" font-family="ui-sans-serif,sans-serif">MAX DIET SAVINGS</text>
  <text x="816" y="178" fill="#34d399" font-size="28" font-weight="800" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{esc(best_saved)}</text>
  <text x="816" y="198" fill="#cbd5e1" font-size="13" font-family="ui-sans-serif,sans-serif">Switch profiles with `ctxflame apply`</text>

  <!-- Icicle Bar -->
  {''.join(bar_rects)}
  {''.join(legend_items)}

  <!-- Top 5 Offenders -->
  <text x="56" y="318" fill="#94a3b8" font-size="12" font-weight="700" font-family="ui-sans-serif,sans-serif">HEAVIEST PRE-TURN OFFENDERS</text>
  {''.join(top_rows)}

  <!-- Security & Collisions Summary Card -->
  <rect x="756" y="314" width="388" height="222" rx="14" fill="#1e293b" stroke="#334155"/>
  <text x="780" y="346" fill="#94a3b8" font-size="12" font-weight="700" font-family="ui-sans-serif,sans-serif">SECURITY X-RAY (18 STATIC RULES)</text>
  <text x="780" y="382" fill="#f87171" font-size="24" font-weight="800" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{esc(sec_lines[0])}</text>
  <text x="780" y="408" fill="#fbbf24" font-size="16" font-weight="700" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{esc(sec_lines[1])}</text>
  <line x1="780" y1="432" x2="1120" y2="432" stroke="#334155" stroke-width="1"/>
  <text x="780" y="460" fill="#94a3b8" font-size="12" font-weight="700" font-family="ui-sans-serif,sans-serif">SKILL TRIGGER COLLISIONS</text>
  <text x="780" y="492" fill="#c084fc" font-size="24" font-weight="800" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">{len(report.collisions)} overlapping pair(s)</text>
  <text x="780" y="518" fill="#94a3b8" font-size="12" font-family="ui-sans-serif,sans-serif">Run `ctxflame audit --format sarif` for CI</text>

  <!-- Footer -->
  <line x1="56" y1="566" x2="1144" y2="566" stroke="#1e293b" stroke-width="2"/>
  <text x="56" y="598" fill="#94a3b8" font-size="14" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">$ pip install ctxflame &amp;&amp; ctxflame scan --include-home</text>
  <text x="1144" y="598" text-anchor="end" fill="#64748b" font-size="13" font-family="ui-monospace,SFMono-Regular,Menlo,monospace">ctxflame v{esc(report.version)} · MIT License · Zero Dependencies</text>
</svg>
"""
