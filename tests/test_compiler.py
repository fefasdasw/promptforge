import unittest

from promptforge.compiler import compile_prompt
from promptforge.model import PromptSpec


class CompilerTests(unittest.TestCase):
    def test_renders_all_sections(self):
        spec = PromptSpec(
            name="all-sections",
            target="codex",
            role="你是资深工程师。",
            goal="修复登录 bug，使测试通过。",
            context=["仓库：{{REPO}}"],
            steps=["阅读代码。", "做最小修复。"],
            constraints=["只改 auth 模块。"],
            acceptance=["pytest 通过。"],
            output_format="先结论，再给 diff。",
            examples=["输入：A\n输出：B"],
            stop_conditions=["需要改 schema 时停止。"],
            variables={"REPO": "仓库根目录"},
        )

        text = compile_prompt(spec)

        self.assertIn("# Role", text)
        self.assertIn("# Goal", text)
        self.assertIn("# Context", text)
        self.assertIn("# Task", text)
        self.assertIn("1. 阅读代码。", text)
        self.assertIn("# Constraints", text)
        self.assertIn("# Acceptance Criteria", text)
        self.assertIn("- [ ] pytest 通过。", text)
        self.assertIn("# Output Format", text)
        self.assertIn("# Examples", text)
        self.assertIn("# Stop Conditions", text)
        self.assertIn("`{{REPO}}`：仓库根目录", text)

    def test_omits_empty_sections(self):
        spec = PromptSpec(
            name="minimal",
            goal="输出一个 JSON。",
            output_format="只输出 JSON。",
        )

        text = compile_prompt(spec)

        self.assertIn("# Goal", text)
        self.assertIn("# Output Format", text)
        for heading in ("# Role", "# Context", "# Task", "# Constraints", "# Stop Conditions"):
            self.assertNotIn(heading, text)


if __name__ == "__main__":
    unittest.main()
