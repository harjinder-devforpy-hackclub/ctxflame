"""Self-contained zero-CDN interactive HTML/SVG Context Flamegraph & Live Diet Workbench."""

from __future__ import annotations

import json

from ctxflame.models import ScanReport


def render_html_flamegraph(report: ScanReport) -> str:
    """Render a standalone, offline-ready HTML file with interactive flamegraph & live diet toggles."""
    payload = json.dumps(report.to_dict(), ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>ctxflame — Context Flamegraph &amp; Security X-Ray</title>
<style>
  :root {{
    --bg: #f8fafc;
    --surface: #ffffff;
    --surface-2: #f1f5f9;
    --border: #e2e8f0;
    --text: #0f172a;
    --muted: #475569;
    --accent: #ea580c;
    --crit: #dc2626;
    --high: #ea580c;
    --med: #d97706;
    --low: #2563eb;
    --good: #059669;
    --shadow: 0 1px 3px rgba(15,23,42,0.08), 0 8px 24px rgba(15,23,42,0.05);
  }}
  [data-theme="dark"] {{
    --bg: #0b1120;
    --surface: #111827;
    --surface-2: #1e293b;
    --border: #334155;
    --text: #f8fafc;
    --muted: #94a3b8;
    --accent: #fb923c;
    --shadow: 0 2px 8px rgba(0,0,0,0.35);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.45;
  }}
  header {{
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 16px 24px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    position: sticky;
    top: 0;
    z-index: 20;
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; }}
  .logo {{
    width: 34px; height: 34px; border-radius: 9px;
    background: linear-gradient(135deg, #f97316, #dc2626);
    color: #fff; font-weight: 800; display: grid; place-items: center;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 16px;
  }}
  .brand h1 {{ margin: 0; font-size: 18px; letter-spacing: -0.02em; }}
  .brand p {{ margin: 0; font-size: 12px; color: var(--muted); }}
  .controls {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
  input[type="search"] {{
    padding: 7px 12px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--surface-2); color: var(--text); font-size: 13px; width: 230px;
  }}
  button {{
    padding: 7px 12px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--surface); color: var(--text); cursor: pointer; font-size: 13px; font-weight: 600;
  }}
  button:hover {{ border-color: var(--accent); }}
  button.primary {{ background: var(--accent); color: #fff; border-color: transparent; }}
  main {{ max-width: 1360px; margin: 0 auto; padding: 20px 24px 48px; }}
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 14px; margin-bottom: 20px;
  }}
  .kpi {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
    padding: 16px; box-shadow: var(--shadow);
  }}
  .kpi .label {{ font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
  .kpi .val {{ font-size: 26px; font-weight: 800; margin: 4px 0; font-variant-numeric: tabular-nums; }}
  .kpi .sub {{ font-size: 12px; color: var(--muted); }}
  .grade {{ display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 13px; font-weight: 800; }}
  .grade-A, .grade-B {{ background: rgba(5,150,105,0.14); color: var(--good); }}
  .grade-C {{ background: rgba(217,119,6,0.16); color: var(--med); }}
  .grade-D, .grade-F {{ background: rgba(220,38,38,0.15); color: var(--crit); }}
  .workspace {{
    display: grid; grid-template-columns: 1fr 340px; gap: 18px; align-items: start;
  }}
  @media (max-width: 980px) {{ .workspace {{ grid-template-columns: 1fr; }} }}
  .card {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    padding: 18px; box-shadow: var(--shadow); margin-bottom: 18px;
  }}
  .card h2 {{ margin: 0 0 6px; font-size: 15px; display: flex; align-items: center; justify-content: space-between; }}
  .card .hint {{ font-size: 12px; color: var(--muted); margin: 0 0 14px; }}
  #flame-wrap {{ width: 100%; overflow-x: auto; }}
  #flame-svg {{ width: 100%; min-width: 640px; display: block; }}
  .frect {{ cursor: pointer; transition: opacity 0.12s; }}
  .frect:hover {{ opacity: 0.86; stroke: var(--text); stroke-width: 1.5; }}
  .frect.dimmed {{ opacity: 0.22; }}
  .tooltip {{
    position: fixed; pointer-events: none; background: #0f172a; color: #f8fafc;
    padding: 10px 12px; border-radius: 9px; font-size: 12px; max-width: 340px;
    box-shadow: 0 12px 28px rgba(0,0,0,0.35); z-index: 99; display: none;
  }}
  .tabs {{ display: flex; gap: 8px; margin-bottom: 12px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
  .tab {{ background: transparent; border: none; padding: 6px 10px; border-radius: 7px; color: var(--muted); }}
  .tab.active {{ background: var(--surface-2); color: var(--text); }}
  .diet-list {{ max-height: 460px; overflow-y: auto; display: flex; flex-direction: column; gap: 6px; }}
  .diet-item {{
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 8px 10px; border-radius: 8px; border: 1px solid var(--border); font-size: 12px;
  }}
  .diet-item label {{ display: flex; align-items: center; gap: 8px; cursor: pointer; flex: 1; min-width: 0; }}
  .diet-item .name {{ font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .diet-item .tok {{ font-family: ui-monospace, monospace; font-weight: 700; color: var(--accent); }}
  .pill {{ display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
  .pill-CRITICAL {{ background: rgba(220,38,38,0.16); color: var(--crit); }}
  .pill-HIGH {{ background: rgba(234,88,12,0.16); color: var(--high); }}
  .pill-MEDIUM {{ background: rgba(217,119,6,0.16); color: var(--med); }}
  .pill-LOW {{ background: rgba(37,99,235,0.14); color: var(--low); }}
  .finding {{ border-top: 1px solid var(--border); padding: 10px 0; font-size: 13px; }}
  .finding:first-child {{ border-top: none; padding-top: 0; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }}
  .snippet {{
    background: var(--surface-2); padding: 6px 9px; border-radius: 6px;
    margin-top: 5px; overflow-x: auto; white-space: nowrap;
  }}
  .preset-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }}
  .preset-btn {{ font-size: 11px; padding: 4px 8px; }}
</style>
</head>
<body>
<header>
  <div class="brand">
    <div class="logo">CF</div>
    <div>
      <h1>ctxflame — Context Flamegraph &amp; Security X-Ray</h1>
      <p id="scan-meta">100% local static scan · zero API calls</p>
    </div>
  </div>
  <div class="controls">
    <input id="search" type="search" placeholder="Filter skills, MCPs, paths..." />
    <button id="reset-zoom">Reset Zoom</button>
    <button id="theme-toggle">Dark Mode</button>
  </div>
</header>

<main>
  <section class="kpi-grid">
    <div class="kpi">
      <div class="label">Pre-Turn Context Tax</div>
      <div class="val" id="kpi-tokens">0</div>
      <div class="sub" id="kpi-window">0% of 200,000 window</div>
    </div>
    <div class="kpi">
      <div class="label">Diet Savings (Live)</div>
      <div class="val" id="kpi-saved" style="color: var(--good)">0 tok</div>
      <div class="sub" id="kpi-cost">$0.00/mo uncached baseline</div>
    </div>
    <div class="kpi">
      <div class="label">Security X-Ray</div>
      <div class="val" id="kpi-sec">0</div>
      <div class="sub" id="kpi-sec-sub">0 critical · 0 high</div>
    </div>
    <div class="kpi">
      <div class="label">Workspace Health</div>
      <div class="val" id="kpi-grade">A</div>
      <div class="sub" id="kpi-coll">0 skill trigger collisions</div>
    </div>
  </section>

  <div class="workspace">
    <div>
      <div class="card">
        <h2>
          <span>Interactive Context Flamegraph</span>
          <span class="mono" id="zoom-label" style="color:var(--muted);font-weight:500;">Root (100%)</span>
        </h2>
        <p class="hint">Click any frame to zoom in. Hover for token breakdown, file path, and section details. Toggle items on the right to simulate a diet live.</p>
        <div id="flame-wrap"><svg id="flame-svg" height="290"></svg></div>
      </div>

      <div class="card">
        <div class="tabs">
          <button class="tab active" data-tab="security">Security X-Ray (<span id="tab-sec-count">0</span>)</button>
          <button class="tab" data-tab="collisions">Trigger Collisions (<span id="tab-col-count">0</span>)</button>
        </div>
        <div id="panel-security"></div>
        <div id="panel-collisions" style="display:none;"></div>
      </div>
    </div>

    <aside class="card">
      <h2>
        <span>Live Diet Simulator</span>
        <button class="primary" id="copy-diet" style="font-size:11px;padding:4px 9px;">Copy Profile JSON</button>
      </h2>
      <p class="hint">Apply a preset or toggle individual skills &amp; MCP servers off to preview instant pre-turn savings.</p>
      <div class="preset-row" id="preset-row"></div>
      <div class="diet-list" id="diet-list"></div>
    </aside>
  </div>
</main>

<div class="tooltip" id="tooltip"></div>

<script>
const REPORT = {payload};
const COLORS = {{
  claude: "#ea580c",
  mcp: "#dc2626",
  cursor: "#0284c7",
  codex: "#059669",
  gemini: "#7c3aed",
  openclaw: "#d97706",
  universal: "#64748b",
  root: "#334155"
}};

let enabledIds = new Set(REPORT.items.map(i => i.id));
let zoomNodeKey = "root";
let searchQuery = "";

const fmt = n => Number(n || 0).toLocaleString("en-US");
const esc = s => String(s || "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));

function activeItems() {{
  return REPORT.items.filter(i => enabledIds.has(i.id));
}}

function renderKPIs() {{
  const items = activeItems();
  const activeTok = items.reduce((a, b) => a + b.tokens, 0);
  const origTok = REPORT.summary.total_tokens || 1;
  const saved = Math.max(0, origTok - activeTok);
  const pctWin = ((activeTok / REPORT.context_window) * 100).toFixed(1);
  const monthly = ((activeTok * 80 * 22) / 1e6 * REPORT.price_per_1m_input).toFixed(2);
  const sev = REPORT.summary.severity_counts;

  document.getElementById("scan-meta").textContent =
    `Scanned ${{REPORT.scanned_at}} · ${{REPORT.items.length}} items across ${{REPORT.roots.length}} root(s)`;
  document.getElementById("kpi-tokens").textContent = `${{fmt(activeTok)}} tok`;
  document.getElementById("kpi-window").textContent = `${{pctWin}}% of ${{fmt(REPORT.context_window)}} context window`;
  document.getElementById("kpi-saved").textContent = saved > 0 ? `-${{fmt(saved)}} tok (-${{((saved/origTok)*100).toFixed(1)}}%)` : "0 tok";
  document.getElementById("kpi-cost").textContent = `$${{monthly}}/mo est. uncached (80 turns/day)`;
  document.getElementById("kpi-sec").textContent = `${{REPORT.findings.length}} findings`;
  document.getElementById("kpi-sec-sub").textContent = `${{sev.CRITICAL || 0}} critical · ${{sev.HIGH || 0}} high · ${{sev.MEDIUM || 0}} med`;
  document.getElementById("kpi-grade").innerHTML = `<span class="grade grade-${{REPORT.summary.health_grade}}">Grade ${{REPORT.summary.health_grade}}</span>`;
  document.getElementById("kpi-coll").textContent = `${{REPORT.collisions.length}} overlapping skill pair(s)`;
}}

function buildTree() {{
  const items = activeItems();
  const root = {{ key: "root", label: "All Pre-Turn Context", tokens: 0, color: COLORS.root, meta: "Total pre-turn prompt footprint", children: [] }};
  const byHarness = new Map();
  for (const item of items) {{
    root.tokens += item.tokens;
    if (!byHarness.has(item.harness)) {{
      byHarness.set(item.harness, {{
        key: "h:" + item.harness,
        label: item.harness.toUpperCase(),
        tokens: 0,
        color: COLORS[item.harness] || COLORS.universal,
        meta: `Harness: ${{item.harness}}`,
        children: []
      }});
    }}
    const hNode = byHarness.get(item.harness);
    hNode.tokens += item.tokens;
    const itemNode = {{
      key: "i:" + item.id,
      label: item.name,
      tokens: item.tokens,
      color: COLORS[item.harness] || COLORS.universal,
      meta: `${{item.path}} · ${{item.category}} (${{item.estimation_mode}})`,
      children: (item.sections || []).filter(s => s.tokens >= 40).slice(0, 12).map((s, idx) => ({{
        key: `s:${{item.id}}:${{idx}}`,
        label: s.title,
        tokens: s.tokens,
        color: COLORS[item.harness] || COLORS.universal,
        meta: `${{item.path}}:${{s.start_line}}-${{s.end_line}}`,
        children: []
      }}))
    }};
    hNode.children.push(itemNode);
  }}
  root.children = Array.from(byHarness.values()).sort((a, b) => b.tokens - a.tokens);
  root.children.forEach(h => h.children.sort((a, b) => b.tokens - a.tokens));
  return root;
}}

function findNode(node, key) {{
  if (node.key === key) return node;
  for (const ch of node.children || []) {{
    const found = findNode(ch, key);
    if (found) return found;
  }}
  return null;
}}

function renderFlamegraph() {{
  const svg = document.getElementById("flame-svg");
  const tree = buildTree();
  const focus = findNode(tree, zoomNodeKey) || tree;
  document.getElementById("zoom-label").textContent = `${{focus.label}} (${{fmt(focus.tokens)}} tok)`;

  const W = Math.max(680, svg.clientWidth || 860);
  const rowH = 38;
  const gap = 4;
  const rows = [];

  function layout(node, depth, x, width) {{
    if (width < 2 || node.tokens <= 0) return;
    rows.push({{ node, depth, x, width }});
    let cx = x;
    const childSum = (node.children || []).reduce((a, b) => a + b.tokens, 0);
    const denom = Math.max(node.tokens, childSum || 1);
    for (const ch of node.children || []) {{
      const cw = (ch.tokens / denom) * width;
      layout(ch, depth + 1, cx, cw);
      cx += cw;
    }}
  }}
  layout(focus, 0, 0, W);

  const maxDepth = rows.reduce((m, r) => Math.max(m, r.depth), 0);
  const H = (maxDepth + 1) * (rowH + gap) + 16;
  svg.setAttribute("viewBox", `0 0 ${{W}} ${{H}}`);
  svg.setAttribute("height", String(H));

  const q = searchQuery.trim().toLowerCase();
  let html = "";
  for (const r of rows) {{
    const y = r.depth * (rowH + gap) + 4;
    const match = !q || r.node.label.toLowerCase().includes(q) || r.node.meta.toLowerCase().includes(q);
    const opacity = Math.max(0.55, 1 - r.depth * 0.12);
    const maxChars = Math.floor((r.width - 10) / 7.2);
    const text = maxChars >= 4 ? (r.node.label.length > maxChars ? r.node.label.slice(0, maxChars - 1) + "…" : r.node.label) : "";
    html += `<g class="frect ${{match ? '' : 'dimmed'}}" data-key="${{esc(r.node.key)}}" data-label="${{esc(r.node.label)}}" data-tok="${{r.node.tokens}}" data-meta="${{esc(r.node.meta)}}">
      <rect x="${{r.x.toFixed(1)}}" y="${{y}}" width="${{Math.max(1, r.width - 1.5).toFixed(1)}}" height="${{rowH}}" rx="6" fill="${{r.node.color}}" fill-opacity="${{opacity}}" />
      ${{text ? `<text x="${{(r.x + 7).toFixed(1)}}" y="${{y + 23}}" fill="#ffffff" font-size="12" font-weight="600" style="pointer-events:none;">${{esc(text)}}</text>` : ""}}
    </g>`;
  }}
  svg.innerHTML = html;

  const tip = document.getElementById("tooltip");
  svg.querySelectorAll(".frect").forEach(el => {{
    el.addEventListener("click", () => {{
      zoomNodeKey = el.dataset.key;
      renderFlamegraph();
    }});
    el.addEventListener("mousemove", e => {{
      const tok = Number(el.dataset.tok);
      const pct = ((tok / REPORT.context_window) * 100).toFixed(2);
      tip.style.display = "block";
      tip.style.left = Math.min(window.innerWidth - 360, e.clientX + 14) + "px";
      tip.style.top = (e.clientY + 14) + "px";
      tip.innerHTML = `<strong>${{esc(el.dataset.label)}}</strong><br/>${{fmt(tok)}} tokens (${{pct}}% of window)<br/><span style="color:#94a3b8">${{esc(el.dataset.meta)}}</span>`;
    }});
    el.addEventListener("mouseleave", () => {{ tip.style.display = "none"; }});
  }});
}}

function renderPanels() {{
  document.getElementById("tab-sec-count").textContent = REPORT.findings.length;
  document.getElementById("tab-col-count").textContent = REPORT.collisions.length;

  const secEl = document.getElementById("panel-security");
  secEl.innerHTML = REPORT.findings.length
    ? REPORT.findings.map(f => `<div class="finding">
        <div><span class="pill pill-${{f.severity}}">${{f.severity}}</span> <strong class="mono">${{esc(f.rule_id)}}</strong> — <strong>${{esc(f.title)}}</strong></div>
        <div style="color:var(--muted);margin-top:3px;">${{esc(f.message)}}</div>
        <div class="mono" style="margin-top:4px;color:var(--muted);">${{esc(f.path)}}:${{f.line}}</div>
        <div class="snippet mono">${{esc(f.snippet)}}</div>
        <div style="margin-top:4px;font-size:12px;"><strong>Fix:</strong> ${{esc(f.remediation)}}</div>
      </div>`).join("")
    : `<p style="color:var(--good);font-weight:600;">No static security findings detected.</p>`;

  const colEl = document.getElementById("panel-collisions");
  colEl.innerHTML = REPORT.collisions.length
    ? REPORT.collisions.map(c => `<div class="finding">
        <strong>${{esc(c.item_a_name)}}</strong> ↔ <strong>${{esc(c.item_b_name)}}</strong>
        <span class="pill pill-MEDIUM" style="margin-left:6px;">${{Math.round(c.similarity * 100)}}% overlap</span>
        <div class="mono" style="color:var(--muted);margin-top:4px;">Shared triggers: ${{esc(c.shared_terms.join(", "))}}</div>
      </div>`).join("")
    : `<p style="color:var(--good);font-weight:600;">No overlapping skill triggers detected.</p>`;
}}

function renderDietSidebar() {{
  const presetRow = document.getElementById("preset-row");
  presetRow.innerHTML = `<button class="preset-btn" data-preset="all">All (${{REPORT.items.length}})</button>` +
    REPORT.profiles.map(p => `<button class="preset-btn" data-preset="${{esc(p.name)}}">${{esc(p.name)}} (-${{p.pct_saved}}%)</button>`).join("");

  presetRow.querySelectorAll("button").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const name = btn.dataset.preset;
      if (name === "all") {{
        enabledIds = new Set(REPORT.items.map(i => i.id));
      }} else {{
        const prof = REPORT.profiles.find(p => p.name === name);
        if (prof) enabledIds = new Set(prof.kept_item_ids);
      }}
      zoomNodeKey = "root";
      syncAll();
    }});
  }});

  const list = document.getElementById("diet-list");
  list.innerHTML = REPORT.items.map(item => `<div class="diet-item">
    <label>
      <input type="checkbox" data-id="${{esc(item.id)}}" ${{enabledIds.has(item.id) ? "checked" : ""}} />
      <span class="name" title="${{esc(item.path)}}">${{esc(item.name)}}</span>
    </label>
    <span class="tok">${{fmt(item.tokens)}}</span>
  </div>`).join("");

  list.querySelectorAll("input[type=checkbox]").forEach(cb => {{
    cb.addEventListener("change", () => {{
      if (cb.checked) enabledIds.add(cb.dataset.id);
      else enabledIds.delete(cb.dataset.id);
      zoomNodeKey = "root";
      renderKPIs();
      renderFlamegraph();
    }});
  }});
}}

function syncAll() {{
  renderKPIs();
  renderFlamegraph();
  renderDietSidebar();
}}

document.getElementById("search").addEventListener("input", e => {{
  searchQuery = e.target.value;
  renderFlamegraph();
}});
document.getElementById("reset-zoom").addEventListener("click", () => {{
  zoomNodeKey = "root";
  renderFlamegraph();
}});
document.getElementById("theme-toggle").addEventListener("click", e => {{
  const dark = document.documentElement.getAttribute("data-theme") === "dark";
  document.documentElement.setAttribute("data-theme", dark ? "light" : "dark");
  e.target.textContent = dark ? "Dark Mode" : "Light Mode";
}});
document.getElementById("copy-diet").addEventListener("click", e => {{
  const kept = REPORT.items.filter(i => enabledIds.has(i.id)).map(i => i.path);
  const disabled = REPORT.items.filter(i => !enabledIds.has(i.id)).map(i => i.path);
  navigator.clipboard?.writeText(JSON.stringify({{ kept, disabled }}, null, 2));
  e.target.textContent = "Copied!";
  setTimeout(() => {{ e.target.textContent = "Copy Profile JSON"; }}, 1400);
}});
document.querySelectorAll(".tab").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("panel-security").style.display = btn.dataset.tab === "security" ? "block" : "none";
    document.getElementById("panel-collisions").style.display = btn.dataset.tab === "collisions" ? "block" : "none";
  }});
}});

renderPanels();
syncAll();
window.addEventListener("resize", renderFlamegraph);
</script>
</body>
</html>
"""
