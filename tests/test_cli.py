import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from quizcsv.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def run(argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class CliTests(unittest.TestCase):
    def test_validate_ok(self):
        code, output, _ = run(["validate", str(EXAMPLES / "sample_bank.csv"), "--no-color"])
        self.assertEqual(code, 0)
        self.assertIn("Вопросов: 12", output)

    def test_validate_broken(self):
        code, output, _ = run(["validate", str(EXAMPLES / "broken_bank.csv"), "--no-color"])
        self.assertEqual(code, 1)
        self.assertIn("E_DUPLICATE_ID", output)
        self.assertIn("E_GROUP_FORMAT", output)

    def test_validate_parse_error(self):
        code, output, _ = run(
            ["validate", str(EXAMPLES / "broken_parse.csv"), "--no-color"]
        )
        self.assertEqual(code, 1)
        self.assertIn("E_UNCLOSED_QUOTE", output)

    def test_validate_json(self):
        code, output, _ = run(
            ["validate", str(EXAMPLES / "sample_bank.csv"), "--json", "--no-color"]
        )
        self.assertEqual(code, 0)
        payload = json.loads(output)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["stats"]["questions"], 12)
        self.assertEqual(len(payload["questions"]), 12)

    def test_validate_fail_on_warning(self):
        code, _, _ = run(
            [
                "validate",
                str(EXAMPLES / "sample_bank.csv"),
                "--fail-on-warning",
                "--no-color",
            ]
        )
        self.assertEqual(code, 1)

    def test_stats(self):
        code, output, _ = run(["stats", str(EXAMPLES / "sample_bank.csv"), "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(output)
        self.assertEqual(payload["questions"], 12)
        self.assertEqual(payload["unique_questions"], 11)

    def test_convert_jsonl(self):
        output_path = Path(__file__).resolve().parent / "_convert_test.jsonl"
        try:
            code, _, _ = run(
                [
                    "convert",
                    str(EXAMPLES / "sample_bank.csv"),
                    "--format",
                    "jsonl",
                    "--output",
                    str(output_path),
                ]
            )
            self.assertEqual(code, 0)
            lines = output_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 12)
            self.assertEqual(json.loads(lines[0])["id"], "1")
        finally:
            if output_path.exists():
                output_path.unlink()

    def test_convert_refuses_broken(self):
        code, _, stderr = run(["convert", str(EXAMPLES / "broken_bank.csv")])
        self.assertEqual(code, 1)
        self.assertIn("конвертация отменена", stderr)

    def test_missing_file(self):
        code, output, _ = run(["validate", "no-such-file.csv", "--no-color"])
        self.assertEqual(code, 1)
        self.assertIn("E_IO", output)

    def test_invalid_group_regex(self):
        code, _, stderr = run(
            ["validate", str(EXAMPLES / "sample_bank.csv"), "--group-regex", "["]
        )
        self.assertEqual(code, 2)
        self.assertIn("регулярное выражение", stderr)


if __name__ == "__main__":
    unittest.main()
