"""Agent session `.jsonl` time-travel replay & doom-loop detector (`ctxflame replay`).

Parses Claude Code / Codex / generic JSONL agent transcripts, detects repeated
tool-call doom loops and error spirals, computes cumulative token burn, and
renders both an ANSI terminal timeline and an interactive offline HTML scrubber.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ctxflame.tokenizer import estimate_tokens


@dataclass(slots=True)
class ReplayTurn:
    index: int
    role: str  # user, assistant, tool
    tool_name: str
    target: str
    status: str  # ok, error
    input_tokens: int
    output_tokens: int
    cumulative_tokens: int
    summary: str
    in_loop: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class DoomLoop:
    tool_name: str
    target: str
    start_turn: int
    end_turn: int
    repetitions: int
    wasted_tokens: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ReplayReport:
    source: str
    turns: list[ReplayTurn] = field(default_factory=list)
    loops: list[DoomLoop] = field(default_factory=list)
    total_tokens: int = 0
    wasted_loop_tokens: int = 0
    price_per_1m: float = 3.0

    @property
    def total_cost_usd(self) -> float:
        return round((self.total_tokens / 1_000_000.0) * self.price_per_1m, 4)

    @property
    def wasted_cost_usd(self) -> float:
        return round((self.wasted_loop_tokens / 1_000_000.0) * self.price_per_1m, 4)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "total_turns": len(self.turns),
            "total_tokens": self.total_tokens,
            "wasted_loop_tokens": self.wasted_loop_tokens,
            "total_cost_usd": self.total_cost_usd,
            "wasted_cost_usd": self.wasted_cost_usd,
            "loops": [l.to_dict() for l in self.loops],
            "turns": [t.to_dict() for t in self.turns],
        }


def parse_jsonl_session(path: Path, price_per_1m: float = 3.0) -> ReplayReport:
    """Parse a Claude Code / Codex / OpenAI-style `.jsonl` session log."""
    turns: list[ReplayTurn] = []
    cum = 0
    idx = 0

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue

        idx += 1
        role = str(obj.get("role") or obj.get("type") or "assistant").lower()
        tool_name = str(obj.get("tool") or obj.get("tool_name") or "")
        target = str(obj.get("target") or obj.get("file") or obj.get("command") or "")
        status = "error" if (obj.get("is_error") or str(obj.get("status", "")).lower() == "error") else "ok"

        msg = obj.get("message")
        content_text = str(obj.get("summary") or obj.get("content") or "")
        if isinstance(msg, dict):
            role = str(msg.get("role") or role)
            c = msg.get("content")
            if isinstance(c, list):
                parts = []
                for block in c:
                    if isinstance(block, dict):
                        if block.get("type") == "tool_use":
                            tool_name = str(block.get("name") or tool_name)
                            inp = block.get("input") or {}
                            if isinstance(inp, dict):
                                target = str(inp.get("file_path") or inp.get("path") or inp.get("command") or target)
                        elif block.get("type") == "tool_result" and block.get("is_error"):
                            status = "error"
                        parts.append(str(block.get("text") or block.get("content") or ""))
                content_text = " ".join(p for p in parts if p).strip()
            elif isinstance(c, str):
                content_text = c

        usage = obj.get("usage") or (msg.get("usage") if isinstance(msg, dict) else None) or {}
        in_tok = int(obj.get("input_tokens") or usage.get("input_tokens") or 0)
        out_tok = int(obj.get("output_tokens") or usage.get("output_tokens") or 0)
        if in_tok == 0 and out_tok == 0:
            est = estimate_tokens(content_text or json.dumps(obj), kind="code")
            if role == "user":
                in_tok = est
            else:
                out_tok = est

        cum += in_tok + out_tok
        turns.append(
            ReplayTurn(
                index=idx,
                role=role,
                tool_name=tool_name or ("prompt" if role == "user" else "think"),
                target=target[:72],
                status=status,
                input_tokens=in_tok,
                output_tokens=out_tok,
                cumulative_tokens=cum,
                summary=(content_text.replace("\n", " ").strip() or f"{tool_name} {target}".strip())[:110],
            )
        )

    loops: list[DoomLoop] = []
    seen_sig: dict[tuple[str, str], list[ReplayTurn]] = {}
    for t in turns:
        if t.tool_name in {"prompt", "think", ""}:
            continue
        sig = (t.tool_name, t.target)
        bucket = seen_sig.setdefault(sig, [])
        bucket.append(t)

    for (tool_name, target), bucket in seen_sig.items():
        if len(bucket) >= 3:
            wasted = sum(t.input_tokens + t.output_tokens for t in bucket[1:])
            for t in bucket:
                t.in_loop = True
            loops.append(
                DoomLoop(
                    tool_name=tool_name,
                    target=target,
                    start_turn=bucket[0].index,
                    end_turn=bucket[-1].index,
                    repetitions=len(bucket),
                    wasted_tokens=wasted,
                )
            )

    loops.sort(key=lambda l: l.wasted_tokens, reverse=True)
    wasted_total = sum(l.wasted_tokens for l in loops)
    return ReplayReport(
        source=str(path),
        turns=turns,
        loops=loops,
        total_tokens=cum,
        wasted_loop_tokens=wasted_total,
        price_per_1m=price_per_1m,
    )


def create_demo_session_jsonl(path: Path) -> Path:
    """Write a realistic 12-turn coding-agent `.jsonl` log containing a classic test-fix doom loop."""
    events = [
        {"role": "user", "tool": "prompt", "target": "auth/jwt.py", "input_tokens": 34855, "output_tokens": 0, "summary": "Fix flaky JWT refresh token race condition in auth/jwt.py and make pytest pass."},
        {"role": "assistant", "tool": "Read", "target": "auth/jwt.py", "input_tokens": 35200, "output_tokens": 410, "summary": "Reading auth/jwt.py and tests/test_jwt.py to inspect token rotation logic."},
        {"role": "assistant", "tool": "Edit", "target": "auth/jwt.py", "input_tokens": 37400, "output_tokens": 680, "summary": "Added asyncio.Lock around refresh_token()."},
        {"role": "tool", "tool": "Bash", "target": "pytest tests/test_jwt.py", "status": "error", "input_tokens": 38900, "output_tokens": 520, "summary": "FAILED test_concurrent_refresh — RuntimeError: Lock bound to a different event loop."},
        {"role": "assistant", "tool": "Edit", "target": "auth/jwt.py", "input_tokens": 40800, "output_tokens": 710, "summary": "Moved asyncio.Lock into module global (attempt #2)."},
        {"role": "tool", "tool": "Bash", "target": "pytest tests/test_jwt.py", "status": "error", "input_tokens": 42900, "output_tokens": 590, "summary": "FAILED test_concurrent_refresh — same event loop mismatch error."},
        {"role": "assistant", "tool": "Edit", "target": "auth/jwt.py", "input_tokens": 45100, "output_tokens": 760, "summary": "Wrapped Lock creation in try/except (attempt #3 — doom loop)."},
        {"role": "tool", "tool": "Bash", "target": "pytest tests/test_jwt.py", "status": "error", "input_tokens": 47600, "output_tokens": 640, "summary": "FAILED test_concurrent_refresh — deadlock timeout after 10s."},
        {"role": "assistant", "tool": "Edit", "target": "auth/jwt.py", "input_tokens": 50200, "output_tokens": 820, "summary": "Added retry sleep(0.1) around lock (attempt #4 — doom loop)."},
        {"role": "tool", "tool": "Bash", "target": "pytest tests/test_jwt.py", "status": "error", "input_tokens": 53100, "output_tokens": 670, "summary": "FAILED test_concurrent_refresh — still failing under pytest-asyncio."},
        {"role": "assistant", "tool": "Edit", "target": "auth/jwt.py", "input_tokens": 56000, "output_tokens": 790, "summary": "Switched to per-loop WeakKeyDictionary lock registry (root fix)."},
        {"role": "tool", "tool": "Bash", "target": "pytest tests/test_jwt.py", "status": "ok", "input_tokens": 58400, "output_tokens": 310, "summary": "5 passed in 0.42s."},
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
    return path


def render_replay_terminal(report: ReplayReport) -> str:
    lines = [
        "ctxflame replay — Agent Session Time-Travel & Doom-Loop Debugger",
        "─" * 84,
        f"  Source        : {report.source}",
        f"  Total Turns   : {len(report.turns)}   Total Burn: {report.total_tokens:,} tok (${report.total_cost_usd:.2f})",
        f"  Doom Loops    : {len(report.loops)} detected   Wasted in Loops: {report.wasted_loop_tokens:,} tok (${report.wasted_cost_usd:.2f})",
        "",
        "TURN-BY-TURN TIMELINE",
    ]
    max_step = max((t.input_tokens + t.output_tokens for t in report.turns), default=1)
    for t in report.turns:
        step_tok = t.input_tokens + t.output_tokens
        bar_n = max(1, int(round((step_tok / max_step) * 18)))
        bar = ("█" * bar_n).ljust(18, "░")
        flag = " [LOOP!]" if t.in_loop else (" [ERR]" if t.status == "error" else "      ")
        lines.append(
            f"  #{t.index:>2} {t.tool_name[:10].ljust(10)} {t.target[:22].ljust(22)} {bar} {step_tok:>7,} tok{flag}"
        )
    if report.loops:
        lines.extend(["", "DETECTED DOOM LOOPS"])
        for lp in report.loops:
            lines.append(
                f"  ! {lp.tool_name}({lp.target}) repeated {lp.repetitions}x (turns #{lp.start_turn}-#{lp.end_turn}) -> wasted {lp.wasted_tokens:,} tok"
            )
    lines.append("─" * 84)
    return "\n".join(lines)


def render_replay_html(report: ReplayReport) -> str:
    """Generate a self-contained offline interactive HTML time-travel session scrubber."""
    payload = json.dumps(report.to_dict(), ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>ctxflame replay — Agent Session Time-Travel Debugger</title>
<style>
  body {{ margin:0; font-family: ui-sans-serif,-apple-system,Segoe UI,sans-serif; background:#0b1120; color:#f8fafc; }}
  header {{ padding:16px 24px; background:#111827; border-bottom:1px solid #1e293b; display:flex; justify-content:space-between; align-items:center; }}
  main {{ max-width:1100px; margin:0 auto; padding:24px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:12px; margin-bottom:20px; }}
  .kpi {{ background:#111827; border:1px solid #1e293b; border-radius:12px; padding:16px; }}
  .kpi .lbl {{ font-size:11px; text-transform:uppercase; color:#94a3b8; font-weight:700; }}
  .kpi .val {{ font-size:26px; font-weight:800; margin-top:4px; font-variant-numeric:tabular-nums; }}
  .card {{ background:#111827; border:1px solid #1e293b; border-radius:14px; padding:18px; margin-bottom:18px; }}
  .scrub-row {{ display:flex; align-items:center; gap:12px; margin-bottom:14px; }}
  input[type=range] {{ flex:1; accent-color:#f97316; }}
  button {{ background:#ea580c; color:#fff; border:none; padding:7px 14px; border-radius:8px; font-weight:700; cursor:pointer; }}
  .bar-row {{ display:grid; grid-template-columns:44px 110px 1fr 90px 76px; gap:10px; align-items:center; padding:8px 10px; border-radius:8px; margin-bottom:6px; font-size:13px; cursor:pointer; }}
  .bar-row.active {{ background:#1e293b; outline:1px solid #f97316; }}
  .bar-row.loop {{ border-left:3px solid #ef4444; }}
  .track {{ height:14px; background:#1e293b; border-radius:4px; overflow:hidden; }}
  .fill {{ height:100%; border-radius:4px; }}
  .mono {{ font-family: ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px; }}
</style>
</head>
<body>
<header>
  <div><strong>ctxflame replay</strong> <span style="color:#94a3b8;font-size:13px;">· Agent Session Time-Travel Debugger</span></div>
  <div class="mono" style="color:#94a3b8;">100% offline · zero telemetry</div>
</header>
<main>
  <div class="grid">
    <div class="kpi"><div class="lbl">Total Session Burn</div><div class="val" style="color:#fb923c" id="k-tot">0</div></div>
    <div class="kpi"><div class="lbl">Wasted in Doom Loops</div><div class="val" style="color:#f87171" id="k-waste">0</div></div>
    <div class="kpi"><div class="lbl">Estimated Cost</div><div class="val" id="k-cost">$0.00</div></div>
    <div class="kpi"><div class="lbl">Detected Loops</div><div class="val" style="color:#c084fc" id="k-loops">0</div></div>
  </div>
  <div class="card">
    <div class="scrub-row">
      <button id="play-btn">Play</button>
      <input id="scrubber" type="range" min="0" max="0" value="0" />
      <span class="mono" id="turn-lbl">Turn 1 / 1</span>
    </div>
    <div id="turn-detail" style="background:#0f172a;padding:12px 14px;border-radius:10px;margin-bottom:14px;"></div>
    <div id="timeline"></div>
  </div>
</main>
<script>
const R = {payload};
let cur = 0, timer = null;
const fmt = n => Number(n||0).toLocaleString("en-US");
document.getElementById("k-tot").textContent = fmt(R.total_tokens) + " tok";
document.getElementById("k-waste").textContent = fmt(R.wasted_loop_tokens) + " tok";
document.getElementById("k-cost").textContent = "$" + R.total_cost_usd.toFixed(2) + " ($" + R.wasted_cost_usd.toFixed(2) + " wasted)";
document.getElementById("k-loops").textContent = R.loops.length + " loop(s)";
const scrub = document.getElementById("scrubber");
scrub.max = Math.max(0, R.turns.length - 1);
const maxTok = Math.max(1, ...R.turns.map(t => t.input_tokens + t.output_tokens));

function render() {{
  const t = R.turns[cur];
  if (!t) return;
  scrub.value = cur;
  document.getElementById("turn-lbl").textContent = `Turn ${{t.index}} / ${{R.turns.length}}`;
  document.getElementById("turn-detail").innerHTML =
    `<div class="mono" style="color:${{t.in_loop ? '#f87171' : '#34d399'}}"><strong>#${{t.index}} [${{t.role}}] ${{t.tool_name}}</strong> ${{t.target}} · ${{t.status.toUpperCase()}} ${{t.in_loop ? '· DOOM LOOP DETECTED' : ''}}</div>` +
    `<div style="margin-top:6px;">${{t.summary}}</div>` +
    `<div class="mono" style="color:#94a3b8;margin-top:6px;">Step: ${{fmt(t.input_tokens + t.output_tokens)}} tok (in: ${{fmt(t.input_tokens)}} / out: ${{fmt(t.output_tokens)}}) · Cumulative: ${{fmt(t.cumulative_tokens)}} tok</div>`;

  document.getElementById("timeline").innerHTML = R.turns.map((row, i) => {{
    const st = row.input_tokens + row.output_tokens;
    const pct = Math.max(2, (st / maxTok) * 100);
    const col = row.in_loop ? "#ef4444" : (row.status === "error" ? "#f59e0b" : "#38bdf8");
    return `<div class="bar-row ${{i === cur ? 'active' : ''}} ${{row.in_loop ? 'loop' : ''}}" data-i="${{i}}">
      <span class="mono">#${{row.index}}</span>
      <span class="mono">${{row.tool_name}}</span>
      <div class="track"><div class="fill" style="width:${{pct.toFixed(1)}}%;background:${{col}}"></div></div>
      <span class="mono" style="text-align:right">${{fmt(st)}}</span>
      <span class="mono" style="color:${{col}}">${{row.in_loop ? 'LOOP' : row.status.toUpperCase()}}</span>
    </div>`;
  }}).join("");

  document.querySelectorAll(".bar-row").forEach(el => {{
    el.addEventListener("click", () => {{ cur = Number(el.dataset.i); render(); }});
  }});
}}

scrub.addEventListener("input", e => {{ cur = Number(e.target.value); render(); }});
document.getElementById("play-btn").addEventListener("click", e => {{
  if (timer) {{ clearInterval(timer); timer = null; e.target.textContent = "Play"; return; }}
  e.target.textContent = "Pause";
  timer = setInterval(() => {{ cur = (cur + 1) % Math.max(1, R.turns.length); render(); }}, 700);
}});
render();
</script>
</body>
</html>
"""
