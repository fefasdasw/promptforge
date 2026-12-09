import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "flask-auth-bugfix.json"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "promptforge", *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )


class CliTests(unittest.TestCase):
    def test_build_example_prints_prompt(self):
        result = run_cli("build", str(EXAMPLE))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("# Goal", result.stdout)
        self.assertIn("# Acceptance Criteria", result.stdout)
        self.assertIn("{{AUTH_MODULE_PATH}}", result.stdout)

    def test_lint_example_passes(self):
        result = run_cli("lint", str(EXAMPLE))

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK", result.stdout)

    def test_init_then_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / "spec.json"
            init_result = run_cli("init", "-o", str(spec_path))
            self.assertEqual(init_result.returncode, 0, init_result.stderr)
            self.assertTrue(spec_path.exists())

            build_result = run_cli("build", str(spec_path))
            self.assertEqual(build_result.returncode, 0, build_result.stderr)
            self.assertIn("# Goal", build_result.stdout)

    def test_build_writes_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "prompt.md"
            result = run_cli("build", str(EXAMPLE), "-o", str(out_path))

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(out_path.exists())
            self.assertIn("# Goal", out_path.read_text(encoding="utf-8"))

    def test_missing_spec_returns_error(self):
        result = run_cli("build", "does-not-exist.json")

        self.assertEqual(result.returncode, 1)
        self.assertIn("错误", result.stderr)


if __name__ == "__main__":
    unittest.main()
