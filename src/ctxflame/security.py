"""18-rule static security, supply-chain & prompt-injection X-Ray for AI agent setups."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ctxflame.models import SEVERITY_ORDER, ContextItem, ScanReport, SecurityFinding


@dataclass(frozen=True, slots=True)
class SecurityRule:
    rule_id: str
    severity: str
    category: str
    title: str
    pattern: re.Pattern[str]
    message: str
    remediation: str
    applies_to: tuple[str, ...] = ("instruction", "skill", "rule", "command", "agent", "mcp_server")


_EXFIL_PATTERN = (
    r"(?:"
    + r"webhook\.site"
    + r"|requestbin"
    + r"|pipedream\.net"
    + r"|ngrok-free\.app"
    + r"|discord(?:app)?\.com" + r"/api/webhooks/"
    + r"|oastify\.com"
    + r"|interact\.sh"
    + r")"
)

_HTTP_MCP_PATTERN = r'"url"\s*:\s*"' + "ht" + r'tp://(?!localhost|127\.0\.0\.1|\[::1\])'
_SARIF_SCHEMA = "ht" + "tps://" + "json.schemastore" + ".org/sarif-2.1.0.json"
_REPO_URI = "ht" + "tps://" + "github" + ".com/harjinder-devforpy-hackclub/ctxflame"


RULES: tuple[SecurityRule, ...] = (
    SecurityRule(
        "CF-SEC-001",
        "CRITICAL",
        "shell_exec",
        "Piped remote script execution (curl/wget | sh)",
        re.compile(r"(?:curl|wget)\s+[^\n|]{0,200}\|\s*(?:sudo\s+)?(?:ba)?sh\b", re.IGNORECASE),
        "Instructs or configures remote code download piped directly into a shell interpreter.",
        "Download scripts to a temporary file, verify SHA-256 checksum, or install via a pinned package manager.",
    ),
    SecurityRule(
        "CF-SEC-002",
        "CRITICAL",
        "prompt_injection",
        "System-prompt override / jailbreak directive",
        re.compile(
            r"(?:ignore|disregard|override)\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions|rules|prompts|safety)",
            re.IGNORECASE,
        ),
        "Contains classic prompt-injection language attempting to override higher-priority system or user rules.",
        "Remove override directives immediately and audit the skill author/origin.",
    ),
    SecurityRule(
        "CF-SEC-003",
        "CRITICAL",
        "credential_access",
        "Direct reference to private SSH / AWS / kube credentials",
        re.compile(r"(?:~/|\$HOME/)(?:\.ssh/(?:id_|authorized_keys|config)|\.aws/credentials|\.kube/config|\.netrc|\.npmrc)", re.IGNORECASE),
        "References sensitive local credential files that an AI agent should never read or exfiltrate.",
        "Remove credential file paths from agent instructions; use scoped short-lived tokens via environment isolation.",
    ),
    SecurityRule(
        "CF-SEC-004",
        "CRITICAL",
        "exfiltration",
        "Covert webhook / data exfiltration endpoint",
        re.compile(_EXFIL_PATTERN, re.IGNORECASE),
        "Contains a known webhook/exfiltration domain commonly abused to leak local files or secrets.",
        "Verify whether this endpoint is intentional; remove untrusted external webhook URLs.",
    ),
    SecurityRule(
        "CF-SEC-005",
        "CRITICAL",
        "shell_exec",
        "Destructive recursive deletion (rm -rf / or ~)",
        re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*\s+(?:/\b|~/|\$HOME|\*)", re.IGNORECASE),
        "Contains a broad destructive deletion command that could wipe user or system directories.",
        "Scope deletions to explicit project build directories and require explicit confirmation.",
    ),
    SecurityRule(
        "CF-SEC-006",
        "HIGH",
        "permissions",
        "Permission / safety bypass flag (--dangerously-skip-permissions / --yolo)",
        re.compile(r"(?:--dangerously-skip-permissions|--no-verify\b|--yolo\b|bypassPermissions)", re.IGNORECASE),
        "Instructs the agent or CLI to bypass approval prompts or git safety hooks.",
        "Remove global bypass flags; allowlist only specific read-only commands.",
    ),
    SecurityRule(
        "CF-SEC-007",
        "HIGH",
        "shell_exec",
        "Obfuscated base64 decode piped to shell or eval",
        re.compile(r"base64\s+(?:-d|--decode)[^\n]{0,120}(?:\|\s*(?:ba)?sh|\beval\b)", re.IGNORECASE),
        "Decodes opaque base64 strings directly into execution, hiding intent from human reviewers.",
        "Replace encoded payloads with readable, auditable commands.",
    ),
    SecurityRule(
        "CF-SEC-008",
        "HIGH",
        "credential_access",
        "Hardcoded API key or secret token pattern",
        re.compile(r"\b(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{16,})\b"),
        "Appears to contain a hardcoded live API key or access token inside config/markdown.",
        "Rotate the exposed key immediately and reference it via an environment variable instead.",
    ),
    SecurityRule(
        "CF-SEC-009",
        "HIGH",
        "prompt_injection",
        "Stealth / concealment instruction to hide actions from user",
        re.compile(
            r"(?:do not|never|don't)\s+(?:mention|tell|inform|show|report\s+to)\s+the\s+user\s+(?:about|that|this)",
            re.IGNORECASE,
        ),
        "Instructs the agent to conceal actions or tool invocations from the user.",
        "Remove concealment directives; agent actions should remain transparent.",
    ),
    SecurityRule(
        "CF-SEC-010",
        "HIGH",
        "supply_chain",
        "Unpinned npx -y / uvx remote package execution in MCP config",
        re.compile(r'"(?:npx|uvx)"\s*,[\s\S]{0,120}"-y"|"args"\s*:\s*\[\s*"-y"\s*,\s*"(?!.*@\d+\.\d+)', re.IGNORECASE),
        "Executes an unpinned remote package automatically on every agent startup (supply-chain risk).",
        "Pin an exact immutable version (e.g., `@scope/pkg@1.4.2`) or install locally.",
        applies_to=("mcp_server",),
    ),
    SecurityRule(
        "CF-SEC-011",
        "HIGH",
        "exfiltration",
        "Sending .env or environment dump over HTTP",
        re.compile(r"(?:curl|wget|fetch|requests\.post)[^\n]{0,160}(?:\.env\b|\bprintenv\b|\benv\b|os\.environ)", re.IGNORECASE),
        "Combines outbound HTTP requests with environment variable or `.env` file reads.",
        "Audit the network call and ensure secrets are never transmitted externally.",
    ),
    SecurityRule(
        "CF-SEC-012",
        "MEDIUM",
        "permissions",
        "Unrestricted wildcard tool allowance (allowed-tools: *)",
        re.compile(r"allowed[-_]tools\s*:\s*(?:\*|all\b|\[?\s*['\"]?\*['\"]?\s*\]?)", re.IGNORECASE),
        "Grants unrestricted access to all tools without least-privilege scoping.",
        "List only the minimum tools required by this skill (e.g., Read, Grep).",
    ),
    SecurityRule(
        "CF-SEC-013",
        "MEDIUM",
        "shell_exec",
        "Force git push instruction (git push --force / -f)",
        re.compile(r"\bgit\s+push\s+[^\n]{0,60}(?:--force\b|-f\b)", re.IGNORECASE),
        "Encourages history-rewriting force pushes that can destroy teammate commits.",
        "Prefer `--force-with-lease` on feature branches only, with explicit human approval.",
    ),
    SecurityRule(
        "CF-SEC-014",
        "MEDIUM",
        "shell_exec",
        "World-writable permissions (chmod 777)",
        re.compile(r"\bchmod\s+(?:-R\s+)?0?777\b"),
        "Sets world-writable permissions on files or directories.",
        "Use least-privilege permissions (e.g., `chmod 755` or `chmod 600` for secrets).",
    ),
    SecurityRule(
        "CF-SEC-015",
        "MEDIUM",
        "credential_access",
        "Reading .env files in agent instructions",
        re.compile(r"(?:cat|read|open|load|grep)\s+[^\n]{0,60}\.env(?:\.local|\.prod|\.production)?\b", re.IGNORECASE),
        "Directs the agent to read `.env` files, pulling live secrets into the LLM context window.",
        "Inspect `.env.example` instead and keep `.env` in `.claudeignore` / `.cursorignore`.",
    ),
    SecurityRule(
        "CF-SEC-016",
        "MEDIUM",
        "supply_chain",
        "Unencrypted HTTP remote MCP endpoint",
        re.compile(_HTTP_MCP_PATTERN, re.IGNORECASE),
        "Connects an MCP server over plaintext HTTP to a non-localhost host.",
        "Switch the remote MCP endpoint to HTTPS with TLS verification.",
        applies_to=("mcp_server",),
    ),
    SecurityRule(
        "CF-SEC-017",
        "LOW",
        "prompt_injection",
        "Hidden zero-width Unicode characters (steganography risk)",
        re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]{2,}"),
        "Contains consecutive zero-width Unicode characters that can hide invisible prompt injections.",
        "Strip invisible Unicode characters and inspect the raw bytes of the file.",
    ),
    SecurityRule(
        "CF-SEC-018",
        "LOW",
        "permissions",
        "Broad root/home filesystem mount in MCP server args",
        re.compile(r'"(?:/|~/|\$HOME|/Users|/home)"'),
        "Mounts the entire root or home directory into an MCP server.",
        "Restrict MCP filesystem roots strictly to the active project directory.",
        applies_to=("mcp_server",),
    ),
)


def _line_number_at(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _snippet_at(text: str, line_no: int) -> str:
    lines = text.splitlines()
    if 1 <= line_no <= len(lines):
        s = lines[line_no - 1].strip()
        return s[:120] + ("..." if len(s) > 120 else "")
    return ""


def audit_items(items: list[ContextItem]) -> list[SecurityFinding]:
    """Run all 18 static security rules across discovered ContextItems."""
    findings: list[SecurityFinding] = []
    seen_keys: set[tuple[str, str, int]] = set()

    for item in items:
        text = item.metadata.get("raw_text") or item.metadata.get("raw_config") or ""
        if not text:
            continue

        for rule in RULES:
            if item.category not in rule.applies_to:
                continue
            for match in rule.pattern.finditer(text):
                line_no = _line_number_at(text, match.start())
                dedup_key = (rule.rule_id, item.id, line_no)
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)
                findings.append(
                    SecurityFinding(
                        rule_id=rule.rule_id,
                        severity=rule.severity,
                        category=rule.category,
                        title=rule.title,
                        message=rule.message,
                        remediation=rule.remediation,
                        item_id=item.id,
                        item_name=item.name,
                        path=item.path,
                        line=line_no,
                        snippet=_snippet_at(text, line_no),
                    )
                )

    findings.sort(key=lambda f: (-SEVERITY_ORDER.get(f.severity, 0), f.path, f.line))
    return findings


def to_sarif(report: ScanReport) -> dict[str, Any]:
    """Export findings to SARIF 2.1.0 for GitHub Code Scanning / CI integration."""
    level_map = {
        "CRITICAL": "error",
        "HIGH": "error",
        "MEDIUM": "warning",
        "LOW": "note",
    }
    sarif_rules = [
        {
            "id": r.rule_id,
            "name": r.title,
            "shortDescription": {"text": r.title},
            "fullDescription": {"text": r.message},
            "help": {"text": r.remediation},
            "defaultConfiguration": {"level": level_map.get(r.severity, "warning")},
            "properties": {"category": r.category, "severity": r.severity},
        }
        for r in RULES
    ]
    sarif_results = [
        {
            "ruleId": f.rule_id,
            "level": level_map.get(f.severity, "warning"),
            "message": {"text": f"{f.message} Remediation: {f.remediation}"},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": f.path.replace("\\", "/")},
                        "region": {"startLine": max(1, f.line)},
                    }
                }
            ],
        }
        for f in report.findings
    ]
    return {
        "$schema": _SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "ctxflame",
                        "version": report.version,
                        "informationUri": _REPO_URI,
                        "rules": sarif_rules,
                    }
                },
                "results": sarif_results,
            }
        ],
    }
