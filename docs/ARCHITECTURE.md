# `ctxflame` Architecture

`ctxflame` is structured as a clean, zero-dependency Python 3.10+ pipeline with strict separation between discovery, analysis, and rendering.

```text
Target Directories ──▶ scanner.py ──▶ list[ContextItem]
                                            │
            ┌───────────────────────────────┼───────────────────────────────┐
            ▼                               ▼                               ▼
       security.py                    collisions.py                      diet.py
   (18 rules + SARIF)             (Jaccard trigger overlap)       (5 lean task profiles)
            │                               │                               │
            └───────────────────────────────┴───────────────────────────────┘
                                            ▼
                                       ScanReport
                      ┌─────────────────────┼─────────────────────┐
                      ▼                     ▼                     ▼
               terminal_ui.py        html_report.py         JSON / SARIF / MD
            (ANSI icicle & X-ray)  (Zero-CDN SVG Flamegraph)   (CI / diffing)
```

## Key Modules
- **`tokenizer.py`**: Calibrated BPE-class estimator balancing Latin subword splitting, code/JSON punctuation density, and CJK character weights without requiring `tiktoken` or compiled Rust wheels.
- **`scanner.py`**: Single-pass directory walker pruning VCS/build directories while explicitly traversing agent dot-directories (`.claude`, `.cursor`, `.codex`, `.gemini`, `.openclaw`, `.agents`). Splits Markdown files by `##` headings into `SectionSlice` nodes for flamegraph drill-down.
- **`security.py`**: 18 deterministic regex rules (`CF-SEC-001`..`CF-SEC-018`) scoped by asset category (`mcp_server` vs Markdown skills/instructions) with line-number mapping and SARIF 2.1.0 output.
- **`collisions.py`**: Extracts normalized domain keywords from names, frontmatter descriptions, triggers, and top headings, computing pairwise Jaccard similarity to catch competing skills.
- **`html_report.py`**: Embeds the serialized `ScanReport` JSON safely (escaping `</`) into a single offline HTML document with a pure-SVG recursive flamegraph layout engine and live checkbox diet simulator.
