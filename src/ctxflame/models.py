"""Core data models for ctxflame scan results, security findings, and diet profiles."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SEVERITY_ORDER = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}


@dataclass(slots=True)
class SectionSlice:
    """A subsection within a Markdown instruction or SKILL.md file."""

    title: str
    tokens: int
    start_line: int
    end_line: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ContextItem:
    """A single discovered instruction file, agent skill, rule, or MCP server."""

    id: str
    name: str
    harness: str  # claude, cursor, codex, gemini, openclaw, mcp, universal
    category: str  # instruction, skill, rule, command, agent, mcp_server, config
    path: str
    tokens: int
    bytes_size: int
    lines: int
    estimation_mode: str = "exact_file"  # exact_file | estimated_mcp_schema
    description: str = ""
    triggers: list[str] = field(default_factory=list)
    sections: list[SectionSlice] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SecurityFinding:
    """A static security or prompt-injection finding inside a skill or config."""

    rule_id: str
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    category: str  # shell_exec, credential_access, prompt_injection, exfiltration, supply_chain, permissions
    title: str
    message: str
    remediation: str
    item_id: str
    item_name: str
    path: str
    line: int
    snippet: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CollisionPair:
    """Two skills or rules whose descriptions/triggers overlap significantly."""

    item_a_id: str
    item_a_name: str
    item_b_id: str
    item_b_name: str
    similarity: float
    shared_terms: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class DietProfile:
    """A recommended lean profile keeping only task-relevant skills and MCP servers."""

    name: str
    description: str
    kept_item_ids: list[str]
    disabled_item_ids: list[str]
    tokens_before: int
    tokens_after: int
    tokens_saved: int
    pct_saved: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ScanReport:
    """Complete output of a ctxflame scan."""

    version: str
    scanned_at: str
    roots: list[str]
    context_window: int
    price_per_1m_input: float
    items: list[ContextItem] = field(default_factory=list)
    findings: list[SecurityFinding] = field(default_factory=list)
    collisions: list[CollisionPair] = field(default_factory=list)
    profiles: list[DietProfile] = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return sum(i.tokens for i in self.items)

    @property
    def window_pct(self) -> float:
        if self.context_window <= 0:
            return 0.0
        return round((self.total_tokens / self.context_window) * 100.0, 2)

    @property
    def health_grade(self) -> str:
        crit = sum(1 for f in self.findings if f.severity == "CRITICAL")
        high = sum(1 for f in self.findings if f.severity == "HIGH")
        pct = self.window_pct
        score = 100
        if pct > 30:
            score -= 40
        elif pct > 20:
            score -= 28
        elif pct > 10:
            score -= 15
        elif pct > 5:
            score -= 6
        score -= crit * 18 + high * 9
        score -= min(15, len(self.collisions) * 4)
        if score >= 88:
            return "A"
        if score >= 74:
            return "B"
        if score >= 58:
            return "C"
        if score >= 42:
            return "D"
        return "F"

    def estimated_monthly_cost(self, turns_per_day: int = 80, workdays: int = 22) -> float:
        """Estimate monthly pre-turn input token cost (uncached baseline)."""
        total_input_tokens = self.total_tokens * turns_per_day * workdays
        return round((total_input_tokens / 1_000_000.0) * self.price_per_1m_input, 2)

    def severity_counts(self) -> dict[str, int]:
        counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for f in self.findings:
            counts[f.severity] = counts.get(f.severity, 0) + 1
        return counts

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "scanned_at": self.scanned_at,
            "roots": self.roots,
            "context_window": self.context_window,
            "price_per_1m_input": self.price_per_1m_input,
            "summary": {
                "item_count": len(self.items),
                "total_tokens": self.total_tokens,
                "window_pct": self.window_pct,
                "health_grade": self.health_grade,
                "estimated_monthly_cost_usd": self.estimated_monthly_cost(),
                "severity_counts": self.severity_counts(),
                "collision_count": len(self.collisions),
            },
            "items": [i.to_dict() for i in self.items],
            "findings": [f.to_dict() for f in self.findings],
            "collisions": [c.to_dict() for c in self.collisions],
            "profiles": [p.to_dict() for p in self.profiles],
        }
