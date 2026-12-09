from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from .compiler import compile_prompt
from .model import PromptSpec

HEADING_RE = re.compile(r"^#{1,3}\s+(.+?)\s*$")
PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")

SECTION_ALIASES = {
    "goal": {"goal", "目标"},
    "output": {"output format", "output", "输出格式"},
    "acceptance": {"acceptance criteria", "acceptance", "验收标准"},
    "stop": {"stop conditions", "stop condition", "停止条件"},
    "constraints": {"constraints", "constraint", "约束"},
    "context": {"context", "上下文"},
}

VAGUE_PHRASES = (
    "优化一下",
    "处理一下",
    "更好",
    "尽量",
    "合适",
    "等等",
    "as needed",
    "etc.",
)


@dataclass(frozen=True)
class Issue:
    level: str
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"level": self.level, "code": self.code, "message": self.message}


def parse_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        match = HEADING_RE.match(line)
        if match:
            current = match.group(1).strip().lower()
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)
    return {key: "\n".join(lines).strip() for key, lines in sections.items()}


def _find(sections: dict[str, str], name: str) -> str:
    for alias in SECTION_ALIASES[name]:
        if alias in sections:
            return sections[alias]
    return ""


def _strip_variables_section(text: str) -> str:
    lines: list[str] = []
    in_variables = False
    for line in text.splitlines():
        match = HEADING_RE.match(line)
        if match:
            in_variables = match.group(1).strip().lower() in {"variables", "变量"}
            if in_variables:
                continue
        if not in_variables:
            lines.append(line)
    return "\n".join(lines)


def _declared_variables(sections: dict[str, str]) -> set[str] | None:
    for name in ("variables", "变量"):
        if name in sections:
            return set(PLACEHOLDER_RE.findall(sections[name]))
    return None


def _dedupe(issues: Iterable[Issue]) -> list[Issue]:
    seen: set[tuple[str, str, str]] = set()
    result: list[Issue] = []
    for issue in issues:
        key = (issue.level, issue.code, issue.message)
        if key not in seen:
            seen.add(key)
            result.append(issue)
    return result


def lint_prompt(text: str, spec: PromptSpec | None = None) -> list[Issue]:
    sections = parse_sections(text)
    issues: list[Issue] = []
    target = spec.target if spec else "generic"
    agent_target = target in {"codex", "claude-code"}

    goal = _find(sections, "goal")
    output = _find(sections, "output")
    acceptance = _find(sections, "acceptance")
    constraints = _find(sections, "constraints")
    stop = _find(sections, "stop")

    if not goal:
        issues.append(Issue("error", "MISSING_GOAL", "缺少 # Goal 段，或内容为空"))
    elif len(goal) > 240:
        issues.append(Issue("warning", "LONG_GOAL", "Goal 超过 240 字符，可能不够聚焦"))

    if not output:
        issues.append(Issue("error", "MISSING_OUTPUT", "缺少 # Output Format 段"))

    if not acceptance:
        level = "error" if agent_target else "warning"
        issues.append(Issue(level, "MISSING_ACCEPTANCE", "缺少验收标准，无法判断何时完成"))

    if agent_target and not constraints:
        issues.append(Issue("warning", "MISSING_CONSTRAINTS", "Agent 任务缺少约束/范围"))

    if agent_target and not stop:
        issues.append(Issue("warning", "MISSING_STOP", "Agent 任务缺少停止条件"))

    lowered = text.lower()
    for phrase in VAGUE_PHRASES:
        if phrase.lower() in lowered:
            issues.append(
                Issue("warning", "VAGUE_PHRASE", f"出现模糊表述：{phrase}")
            )

    for marker in ("TODO", "FIXME"):
        if marker in text:
            issues.append(Issue("error", "UNFINISHED", f"残留 {marker} 标记"))

    placeholders = set(PLACEHOLDER_RE.findall(_strip_variables_section(text)))
    if spec is not None:
        declared: set[str] | None = set(spec.variables)
    else:
        declared = _declared_variables(sections)

    if declared is not None:
        for name in sorted(placeholders - declared):
            issues.append(
                Issue("error", "UNDECLARED_VARIABLE", f"变量 {{{{{name}}}}} 未在 variables 中声明")
            )
        for name in sorted(declared - placeholders):
            issues.append(
                Issue("warning", "UNUSED_VARIABLE", f"变量 {name} 已声明但 prompt 未使用")
            )
    elif placeholders:
        names = "、".join(sorted(placeholders))
        issues.append(
            Issue("warning", "UNCHECKED_VARIABLES", f"存在占位符但未提供 spec，无法确认：{names}")
        )

    return _dedupe(issues)


def lint_spec(spec: PromptSpec) -> list[Issue]:
    return lint_prompt(compile_prompt(spec), spec)


def has_errors(issues: Iterable[Issue]) -> bool:
    return any(issue.level == "error" for issue in issues)


def format_issue(issue: Issue) -> str:
    return f"[{issue.level.upper()}] {issue.code}: {issue.message}"
