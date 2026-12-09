from __future__ import annotations

from .model import PromptSpec


def _bullet(text: str) -> str:
    return "- " + text.replace("\n", "\n  ")


def _checkbox(text: str) -> str:
    return "- [ ] " + text.replace("\n", "\n  ")


def _numbered(items: list[str]) -> str:
    lines = []
    for index, item in enumerate(items, start=1):
        lines.append(f"{index}. " + item.replace("\n", "\n   "))
    return "\n".join(lines)


def compile_prompt(spec: PromptSpec) -> str:
    """Render a PromptSpec as a copyable Markdown prompt."""
    parts: list[str] = []

    if spec.role:
        parts.append("# Role\n\n" + spec.role)

    parts.append("# Goal\n\n" + spec.goal)

    if spec.context:
        parts.append("# Context\n\n" + "\n".join(_bullet(item) for item in spec.context))

    if spec.steps:
        parts.append("# Task\n\n" + _numbered(spec.steps))

    if spec.constraints:
        parts.append("# Constraints\n\n" + "\n".join(_bullet(item) for item in spec.constraints))

    if spec.acceptance:
        parts.append(
            "# Acceptance Criteria\n\n"
            + "\n".join(_checkbox(item) for item in spec.acceptance)
        )

    parts.append("# Output Format\n\n" + spec.output_format)

    if spec.examples:
        parts.append("# Examples\n\n" + "\n\n".join(spec.examples))

    if spec.stop_conditions:
        parts.append(
            "# Stop Conditions\n\n"
            + "\n".join(_bullet(item) for item in spec.stop_conditions)
        )

    if spec.variables:
        variables = "\n".join(
            f"- `{{{{{key}}}}}`：{value}" for key, value in spec.variables.items()
        )
        parts.append("## Variables\n\n" + variables)

    return "\n\n".join(parts).strip() + "\n"
