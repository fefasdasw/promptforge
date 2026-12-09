import unittest

from promptforge.compiler import compile_prompt
from promptforge.lint import has_errors, lint_prompt, lint_spec
from promptforge.model import PromptSpec


class LintTests(unittest.TestCase):
    def test_complete_agent_spec_has_no_errors(self):
        spec = PromptSpec(
            name="good",
            target="codex",
            goal="修复 {{BUG}}，使测试通过。",
            context=["仓库：{{REPO}}"],
            constraints=["只改 auth 模块。"],
            acceptance=["`pytest` 通过。"],
            output_format="先结论，再给 diff。",
            stop_conditions=["需要改 schema 时停止。"],
            variables={"BUG": "登录问题", "REPO": "仓库根目录"},
        )

        issues = lint_spec(spec)

        self.assertFalse(has_errors(issues), [issue.to_dict() for issue in issues])

    def test_missing_goal_is_error(self):
        issues = lint_prompt("# Output Format\n\n只输出 JSON。")

        self.assertTrue(has_errors(issues))
        self.assertIn("MISSING_GOAL", {issue.code for issue in issues})

    def test_undeclared_placeholder_is_error(self):
        spec = PromptSpec(
            name="bad-variable",
            target="codex",
            goal="修复 {{MISSING_VAR}}。",
            acceptance=["测试通过。"],
            output_format="只输出结论。",
            stop_conditions=["无法复现时停止。"],
        )

        issues = lint_spec(spec)

        self.assertTrue(has_errors(issues))
        self.assertIn("UNDECLARED_VARIABLE", {issue.code for issue in issues})

    def test_vague_phrase_is_warning(self):
        issues = lint_prompt(
            "# Goal\n\n优化一下登录体验。\n\n# Output Format\n\n给结论。"
        )

        self.assertFalse(has_errors(issues))
        self.assertIn("VAGUE_PHRASE", {issue.code for issue in issues})

    def test_agent_without_acceptance_is_error(self):
        spec = PromptSpec(
            name="no-acceptance",
            target="codex",
            goal="修复登录问题。",
            output_format="给结论。",
            stop_conditions=["无法复现时停止。"],
        )

        issues = lint_spec(spec)

        self.assertTrue(has_errors(issues))
        self.assertIn("MISSING_ACCEPTANCE", {issue.code for issue in issues})

    def test_markdown_variables_section_is_respected(self):
        spec = PromptSpec(
            name="markdown-vars",
            target="codex",
            goal="修复 {{BUG}}，使测试通过。",
            acceptance=["测试通过。"],
            output_format="先结论，再给 diff。",
            stop_conditions=["无法复现时停止。"],
            variables={"BUG": "登录问题"},
        )

        issues = lint_prompt(compile_prompt(spec))

        codes = {issue.code for issue in issues}
        self.assertNotIn("UNDECLARED_VARIABLE", codes)
        self.assertNotIn("UNCHECKED_VARIABLES", codes)

    def test_markdown_undeclared_placeholder_is_error(self):
        text = (
            "# Goal\n\n修复 {{BUG}}。\n\n"
            "# Output Format\n\n给结论。\n\n"
            "## Variables\n\n- `{{OTHER}}`：另一个变量\n"
        )

        issues = lint_prompt(text)

        self.assertIn("UNDECLARED_VARIABLE", {issue.code for issue in issues})

    def test_unused_variable_is_warning(self):
        spec = PromptSpec(
            name="unused-variable",
            target="codex",
            goal="修复登录问题。",
            acceptance=["测试通过。"],
            output_format="给结论。",
            stop_conditions=["无法复现时停止。"],
            variables={"UNUSED": "没有被引用的变量"},
        )

        issues = lint_spec(spec)

        self.assertIn("UNUSED_VARIABLE", {issue.code for issue in issues})


if __name__ == "__main__":
    unittest.main()
