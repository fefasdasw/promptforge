from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .compiler import compile_prompt
from .lint import Issue, format_issue, has_errors, lint_prompt, lint_spec
from .model import NAME_RE, TARGETS, PromptSpec, SpecError, load_spec, slugify
from .patterns import PATTERNS


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def _write(path: str | Path, text: str, *, force: bool = False) -> Path:
    target = Path(path)
    if target.exists() and not force:
        raise SpecError(f"文件已存在：{target}（加 --force 覆盖）")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def _print_issues(issues: list[Issue], *, stream=sys.stderr) -> None:
    for issue in issues:
        print(format_issue(issue), file=stream)


def _ask(label: str, *, default: str | None = None, required: bool = False) -> str:
    while True:
        suffix = f" [{default}]" if default else ""
        try:
            value = input(f"{label}{suffix}: ").strip()
        except EOFError as exc:
            raise KeyboardInterrupt from exc
        if value:
            return value
        if default is not None:
            return default
        if not required:
            return ""
        print("此项必填。")


def _ask_list(label: str) -> list[str]:
    print(f"{label}（每行一条，空行结束；可留空）")
    items: list[str] = []
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            break
        if not line:
            break
        items.append(line)
    return items


def _ask_target() -> str:
    while True:
        value = _ask("目标工具 (codex/claude-code/generic)", default="codex")
        if value in TARGETS:
            return value
        print(f"只能是：{', '.join(TARGETS)}")


def _ask_name(goal: str) -> str:
    default = slugify(goal)
    while True:
        value = _ask("名称（小写字母/数字/连字符）", default=default)
        if NAME_RE.fullmatch(value):
            return value
        print("名称不合法，示例：flask-auth-bugfix")


def cmd_build(args: argparse.Namespace) -> int:
    spec = load_spec(args.spec)
    prompt = compile_prompt(spec)

    issues: list[Issue] = []
    if args.check:
        issues = lint_spec(spec)
        _print_issues(issues, stream=sys.stderr)

    print(prompt, end="")

    if args.out:
        target = _write(args.out, prompt, force=args.force)
        print(f"已写入 prompt：{target}", file=sys.stderr)

    if args.check and has_errors(issues):
        return 1
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    path = Path(args.path)
    if path.suffix.lower() == ".json":
        issues = lint_spec(load_spec(path))
    else:
        issues = lint_prompt(path.read_text(encoding="utf-8"))

    if not issues:
        print("OK: 未发现问题")
        return 0

    _print_issues(issues, stream=sys.stdout)
    if has_errors(issues) or args.strict:
        return 1
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    template = {
        "name": "my-prompt",
        "target": "codex",
        "language": "zh",
        "role": "",
        "goal": "修复 {{BUG}}，使 {{EXPECTED_BEHAVIOR}}。",
        "context": [
            "仓库：{{REPO_PATH}}",
            "相关路径：{{PATHS}}",
            "复现：`{{REPRO_COMMAND}}`",
        ],
        "steps": [
            "先阅读相关文件与测试，定位原因。",
            "做最小修改，不扩大范围。",
            "运行验证命令。",
        ],
        "constraints": [
            "只修改 {{ALLOWED_PATHS}}。",
            "不新增依赖，不修改无关文件。",
        ],
        "acceptance": [
            "`{{TEST_COMMAND}}` 通过。",
            "{{EXPECTED_BEHAVIOR}}",
        ],
        "output_format": "先给结论，再给改动、验证结果与剩余风险。",
        "examples": [],
        "stop_conditions": [
            "需要修改允许范围之外的文件时，停止并说明。",
            "同一测试连续失败两次时，停止并报告已尝试的方案。",
        ],
        "variables": {
            "BUG": "要修复的问题",
            "EXPECTED_BEHAVIOR": "可观察的预期行为",
            "REPO_PATH": "仓库根目录",
            "PATHS": "相关路径",
            "REPRO_COMMAND": "复现命令",
            "ALLOWED_PATHS": "允许修改的路径",
            "TEST_COMMAND": "完整测试命令",
        },
    }
    target = _write(
        args.out,
        json.dumps(template, ensure_ascii=False, indent=2) + "\n",
        force=args.force,
    )
    print(f"已写入 spec：{target}")
    print("下一步：编辑 spec 后运行 promptforge build " + str(target))
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    print("PromptForge · 交互生成（直接回车使用默认值）")
    goal = _ask("Goal（一句话，可验证）", required=True)
    target = _ask_target()
    role = _ask("Role（可选）")
    context = _ask_list("Context")
    steps = _ask_list("Task steps")
    constraints = _ask_list("Constraints")
    acceptance = _ask_list("Acceptance criteria")
    output_format = _ask(
        "Output format", default="Markdown；先给结论，再给改动、验证结果与风险。"
    )
    stop_conditions = _ask_list("Stop conditions")
    name = _ask_name(goal)

    spec = PromptSpec(
        name=name,
        target=target,
        role=role,
        goal=goal,
        context=context,
        steps=steps,
        constraints=constraints,
        acceptance=acceptance,
        output_format=output_format,
        stop_conditions=stop_conditions,
    )
    prompt = compile_prompt(spec)

    print()
    print(prompt, end="")

    if args.out:
        target_path = _write(
            args.out,
            json.dumps(spec.to_dict(), ensure_ascii=False, indent=2) + "\n",
            force=args.force,
        )
        print(f"已写入 spec：{target_path}", file=sys.stderr)

    if args.save:
        prompt_path = _write(args.save, prompt, force=args.force)
        print(f"已写入 prompt：{prompt_path}", file=sys.stderr)

    return 0


def cmd_patterns(_: argparse.Namespace) -> int:
    for name, description in PATTERNS:
        print(f"{name:16} {description}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="promptforge",
        description="把结构化 JSON spec 编译成可复制的 prompt，并检查缺项。",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="把 JSON spec 编译成 prompt")
    build.add_argument("spec", help="spec JSON 路径")
    build.add_argument("-o", "--out", help="同时写入 prompt 文件")
    build.add_argument("--check", action="store_true", help="编译后运行 lint")
    build.add_argument("--force", action="store_true", help="允许覆盖输出文件")
    build.set_defaults(func=cmd_build)

    lint = sub.add_parser("lint", help="检查 spec 或 Markdown prompt")
    lint.add_argument("path", help=".json spec 或 .md prompt")
    lint.add_argument("--strict", action="store_true", help="warning 也返回非零")
    lint.set_defaults(func=cmd_lint)

    init = sub.add_parser("init", help="生成一个 spec 模板")
    init.add_argument("-o", "--out", default="prompt-spec.json")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init)

    new = sub.add_parser("new", help="交互式生成 prompt")
    new.add_argument("-o", "--out", help="同时写入 spec JSON")
    new.add_argument("--save", help="同时写入 prompt Markdown")
    new.add_argument("--force", action="store_true")
    new.set_defaults(func=cmd_new)

    patterns = sub.add_parser("patterns", help="列出内置模式")
    patterns.set_defaults(func=cmd_patterns)
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except SpecError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"文件错误：{exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
