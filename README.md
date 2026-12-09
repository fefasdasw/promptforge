# PromptForge CLI

把结构化 JSON spec 编译成可复制的 prompt，并检查缺项。它是 `pp` Codex Skill 的命令行版本：Skill 负责在对话里澄清和起草，CLI 负责可重复、可版本管理的编译与检查。

## 为什么做这个

对话里生成的 prompt 好用，但很难复用和回归检查。PromptForge 把 prompt 拆成固定字段（目标、上下文、约束、验收、输出、停止条件），用编译器生成统一格式，再用 lint 检查：

- 缺少目标、输出格式或验收标准；
- 出现 `优化一下`、`等等` 这类模糊表述；
- 占位符没有在 `variables` 中声明；
- 声明了变量但 prompt 没使用；
- Agent 任务没有停止条件。

它不调用模型、不需要 API key，输出是确定性的。

检查 Markdown prompt 时，`## Variables` 段里列出的 `{{变量}}` 会被当作声明，不会误报；未声明的占位符仍会报错。

## 快速开始

需要 Python 3.10+，无第三方依赖。

```bash
# 直接运行（在项目根目录）
python -m promptforge build examples/flask-auth-bugfix.json

# 检查
python -m promptforge lint examples/flask-auth-bugfix.json

# 交互生成：先问字段，再把完整 prompt 打到终端
python -m promptforge new

# 生成一个 spec 模板
python -m promptforge init -o prompt-spec.json
```

也可以安装成命令：

```bash
pip install -e .
promptforge build examples/flask-auth-bugfix.json
pf lint examples/flask-auth-bugfix.json
```

## 命令

| 命令 | 作用 |
| --- | --- |
| `promptforge build SPEC [-o OUT] [--check]` | 编译 spec，输出 prompt；`--check` 同时 lint |
| `promptforge lint PATH [--strict]` | 检查 `.json` spec 或 `.md` prompt |
| `promptforge new [-o SPEC] [--save PROMPT]` | 交互式生成，默认只打印，不写文件 |
| `promptforge init [-o SPEC]` | 写一个 spec 模板 |
| `promptforge patterns` | 列出 5 类内置模式 |

`build` 默认把 prompt 打到 stdout，方便直接复制或重定向；状态信息写到 stderr。`--out` 已存在时不会覆盖，需加 `--force`。

## Spec 字段

```json
{
  "name": "flask-auth-bugfix",
  "target": "codex",
  "language": "zh",
  "role": "你是负责修复 Flask 登录问题的 Coding Agent。",
  "goal": "只修改 {{AUTH_MODULE_PATH}}，修复登录 bug，使 {{PYTEST_COMMAND}} 通过。",
  "context": ["仓库：{{REPO_PATH}}"],
  "steps": ["阅读相关代码。", "做最小修复。", "运行测试。"],
  "constraints": ["只改 {{AUTH_MODULE_PATH}}。"],
  "acceptance": ["{{PYTEST_COMMAND}} 通过。"],
  "output_format": "先结论，再给 diff、测试结果与风险。",
  "examples": [],
  "stop_conditions": ["需要改 schema 时停止。"],
  "variables": {
    "AUTH_MODULE_PATH": "app/auth/",
    "PYTEST_COMMAND": "python -m pytest",
    "REPO_PATH": "仓库根目录"
  }
}
```

必填：`name`、`goal`、`output_format`。`target` 取 `codex`、`claude-code` 或 `generic`。空数组/空字符串对应的章节不会输出。

## 示例

[`examples/flask-auth-bugfix.json`](examples/flask-auth-bugfix.json) 是一个完整的 Coding Agent 修 bug spec，包含：

- 只允许修改 `app/auth/`；
- 复现命令与完整 pytest 命令；
- 可观察的验收标准；
- 根因在范围外、需要改 schema、连续失败两次等停止条件。

生成结果：

```text
# Goal
只修改 {{AUTH_MODULE_PATH}}，定位并修复登录 bug ...

# Constraints
- 允许修改：`{{AUTH_MODULE_PATH}}` 下的实现文件。
- 禁止修改：测试、配置、模板、数据库 schema、迁移、依赖清单。
...
```

## 设计取舍

- **确定性编译**：不调用 LLM，同样的 spec 永远得到同样的 prompt，便于 code review 和 CI。
- **纯标准库**：无第三方依赖，`python -m promptforge` 即可运行。
- **聊天与 CLI 分工**：`pp` Skill 负责澄清和自由起草；CLI 负责把确认过的内容固化成 spec、批量生成和 lint。
- **默认不写文件**：`new` 只打印 prompt；要文件时显式 `--save` 或 `--out`。

## 测试

```bash
python -m unittest discover -s tests -v
```

15 个测试，覆盖：

- 编译器章节输出与空章节省略；
- 缺少目标、缺验收标准、未声明/未使用变量、Markdown 变量段、模糊表述；
- CLI `build / lint / init / 输出文件 / 缺失文件`。

## 局限与后续

- 不生成自由文本内容；它编译用户确认过的字段，不替代 `pp` Skill。
- 不做 A/B 评测、pass@1 或 token/时延统计；这些需要接一个 agent runner，属于下一阶段。
- 目前只支持 JSON spec；YAML/TOML 和更多模板可以后续加。
- 仅在 Windows + Python 3.13 上验证；其他平台理论上可用，但未测试。

## 项目结构

```text
promptforge-cli/
├── promptforge/
│   ├── model.py       # PromptSpec、校验、JSON 读取
│   ├── compiler.py    # spec -> Markdown prompt
│   ├── lint.py        # 章节/变量/模糊表述检查
│   ├── cli.py         # build/lint/new/init/patterns
│   └── patterns.py
├── examples/
│   └── flask-auth-bugfix.json
├── tests/
└── pyproject.toml
```

## 简历摘要（可核验版）

- 开发 PromptForge CLI：把结构化 JSON spec 编译为统一 Markdown prompt，支持 `build / lint / new / init` 四个命令，纯标准库实现。
- 设计 5 类 prompt 模式与 8 项检查规则，覆盖缺失验收标准、未声明变量、模糊表述与缺失停止条件。
- 编写 15 个单元测试，覆盖编译器、lint 规则与 CLI 主路径；无第三方运行时依赖。
