"""Automatic lean profile clustering and pre-turn token-diet calculator."""

from __future__ import annotations

from ctxflame.models import ContextItem, DietProfile

PROFILE_KEYWORDS: dict[str, tuple[str, set[str]]] = {
    "minimal": (
        "Core project instructions only — zero heavy MCPs or optional skills.",
        set(),
    ),
    "frontend": (
        "UI, React/Next/CSS/Tailwind, design systems, and browser preview tools.",
        {"react", "next", "nextjs", "ui", "ux", "css", "tailwind", "frontend", "figma", "design", "html", "browser", "playwright", "vite", "component", "shadcn"},
    ),
    "backend": (
        "APIs, databases, SQL, Python/Go/Rust services, testing, and auth.",
        {"api", "backend", "sql", "postgres", "sqlite", "supabase", "database", "python", "fastapi", "django", "rust", "go", "graphql", "stripe", "auth", "pytest", "test"},
    ),
    "devops": (
        "Git, CI/CD, Docker, Kubernetes, cloud infra, and security auditing.",
        {"git", "github", "docker", "kubernetes", "k8s", "aws", "deploy", "ci", "cd", "terraform", "security", "audit", "sentry", "linux", "shell", "ops"},
    ),
    "research": (
        "Web search, documentation lookup, Notion/Linear/Slack context, and writing.",
        {"search", "fetch", "brave", "exa", "context7", "notion", "linear", "slack", "docs", "research", "writing", "markdown", "memory"},
    ),
}


def _item_haystack(item: ContextItem) -> str:
    return f"{item.name} {item.description} {item.path} {' '.join(item.triggers)}".lower()


def build_diet_profiles(items: list[ContextItem]) -> list[DietProfile]:
    """Generate recommended lean task profiles from discovered ContextItems."""
    if not items:
        return []

    total_tokens = sum(i.tokens for i in items)
    profiles: list[DietProfile] = []

    for prof_name, (desc, keywords) in PROFILE_KEYWORDS.items():
        kept: list[ContextItem] = []
        disabled: list[ContextItem] = []

        for item in items:
            # Always keep compact root instruction files (< 2,500 tokens)
            is_core_instruction = item.category == "instruction" and item.tokens <= 2500
            if prof_name == "minimal":
                if is_core_instruction:
                    kept.append(item)
                else:
                    disabled.append(item)
                continue

            hay = _item_haystack(item)
            matched = any(kw in hay for kw in keywords)
            if is_core_instruction or matched:
                kept.append(item)
            else:
                disabled.append(item)

        tokens_after = sum(i.tokens for i in kept)
        tokens_saved = max(0, total_tokens - tokens_after)
        pct_saved = round((tokens_saved / total_tokens) * 100.0, 1) if total_tokens > 0 else 0.0

        profiles.append(
            DietProfile(
                name=prof_name,
                description=desc,
                kept_item_ids=[i.id for i in kept],
                disabled_item_ids=[i.id for i in disabled],
                tokens_before=total_tokens,
                tokens_after=tokens_after,
                tokens_saved=tokens_saved,
                pct_saved=pct_saved,
            )
        )

    return profiles
