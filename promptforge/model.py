from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

TARGETS = ("codex", "claude-code", "generic")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class SpecError(ValueError):
    """Raised when a prompt spec is missing or malformed."""


def slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    slug = slug[:48]
    if len(slug) < 4:
        return f"prompt-{datetime.now():%Y%m%d-%H%M}"
    return slug


def _string(data: dict[str, Any], key: str, *, required: bool = False) -> str:
    value = data.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise SpecError(f"{key} 必须是字符串")
    value = value.strip()
    if required and not value:
        raise SpecError(f"缺少必填字段：{key}")
    return value


def _string_list(data: dict[str, Any], key: str) -> list[str]:
    value = data.get(key, [])
    if value is None:
        return []
    if not isinstance(value, list):
        raise SpecError(f"{key} 必须是字符串数组")
    items: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            raise SpecError(f"{key}[{index}] 必须是字符串")
        item = item.strip()
        if item:
            items.append(item)
    return items


@dataclass
class PromptSpec:
    name: str
    goal: str
    output_format: str
    target: str = "codex"
    language: str = "zh"
    role: str = ""
    context: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    acceptance: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)
    stop_conditions: list[str] = field(default_factory=list)
    variables: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PromptSpec":
        if not isinstance(data, dict):
            raise SpecError("spec 必须是 JSON 对象")

        name = _string(data, "name", required=True)
        if not NAME_RE.fullmatch(name):
            raise SpecError("name 只能包含小写字母、数字和连字符，且以字母或数字开头")

        target = _string(data, "target") or "codex"
        if target not in TARGETS:
            raise SpecError(f"target 必须是：{', '.join(TARGETS)}")

        variables = data.get("variables", {})
        if variables is None:
            variables = {}
        if not isinstance(variables, dict):
            raise SpecError("variables 必须是字符串到字符串的对象")
        clean_variables: dict[str, str] = {}
        for key, value in variables.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise SpecError("variables 的键和值都必须是字符串")
            key = key.strip()
            if key:
                clean_variables[key] = value.strip()

        return cls(
            name=name,
            target=target,
            language=_string(data, "language") or "zh",
            role=_string(data, "role"),
            goal=_string(data, "goal", required=True),
            context=_string_list(data, "context"),
            steps=_string_list(data, "steps"),
            constraints=_string_list(data, "constraints"),
            acceptance=_string_list(data, "acceptance"),
            output_format=_string(data, "output_format", required=True),
            examples=_string_list(data, "examples"),
            stop_conditions=_string_list(data, "stop_conditions"),
            variables=clean_variables,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_spec(path: str | Path) -> PromptSpec:
    spec_path = Path(path)
    try:
        raw = spec_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SpecError(f"无法读取 spec：{spec_path}（{exc}）") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SpecError(
            f"spec JSON 解析失败：{spec_path}:{exc.lineno}:{exc.colno}：{exc.msg}"
        ) from exc
    return PromptSpec.from_dict(data)
