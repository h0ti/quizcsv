import csv
import io
import unittest
from pathlib import Path

from quizcsv.model import REQUIRED_COLUMNS
from quizcsv.validator import load_file, validate_text

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def make_row(qid="1", question="Вопрос?", answers=("A", "B"), correct="0", group="ITR_Section1", hint="Пояснение"):
    answers = list(answers) + [""] * (10 - len(answers))
    return [qid, question] + answers + [correct, group, hint]


def make_csv(rows, header=None):
    header = list(header or REQUIRED_COLUMNS)
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()


def codes(report):
    return [issue.code for issue in report.issues]


class SampleBankTests(unittest.TestCase):
    def test_sample_bank(self):
        report = load_file(str(EXAMPLES / "sample_bank.csv"))
        self.assertTrue(report.ok, [issue.message for issue in report.errors])
        self.assertEqual(len(report.questions), 12)
        self.assertEqual(report.stats.rows, 12)
        self.assertEqual(report.stats.unique_questions, 11)
        self.assertEqual(report.stats.shared_questions, 1)
        self.assertEqual(report.stats.empty_hints, 1)
        self.assertIn("W_ANSWER_GAP", codes(report))
        self.assertIn("W_EMPTY_HINT", codes(report))

    def test_sample_questions_preserve_quotes_and_semicolons(self):
        report = load_file(str(EXAMPLES / "sample_bank.csv"))
        by_id = {question.id: question for question in report.questions}
        self.assertEqual(by_id["2"].answers[0], "Точка с запятой ;")
        self.assertEqual(by_id["3"].text, 'Что означает "ПУЭ"?')
        self.assertEqual(by_id["5"].text, "Многострочный вопрос:\nвторая строка")
        self.assertEqual(by_id["4"].correct, (0, 2))


class HeaderTests(unittest.TestCase):
    def test_missing_column(self):
        header = [column for column in REQUIRED_COLUMNS if column != "hint"]
        report = validate_text(make_csv([make_row()], header=header))
        self.assertFalse(report.ok)
        self.assertIn("E_MISSING_COLUMN", codes(report))

    def test_extra_column(self):
        header = list(REQUIRED_COLUMNS) + ["comment"]
        row = make_row() + ["x"]
        report = validate_text(make_csv([row], header=header))
        self.assertIn("E_EXTRA_COLUMN", codes(report))

    def test_extra_column_allowed(self):
        header = list(REQUIRED_COLUMNS) + ["comment"]
        row = make_row() + ["x"]
        report = validate_text(
            make_csv([row], header=header), allow_extra_columns=True
        )
        self.assertTrue(report.ok)

    def test_duplicate_column(self):
        header = list(REQUIRED_COLUMNS)
        header[1] = "id"
        report = validate_text(make_csv([make_row()], header=header))
        self.assertIn("E_DUPLICATE_COLUMN", codes(report))

    def test_bom_is_stripped(self):
        text = "\ufeff" + make_csv([make_row()])
        report = validate_text(text)
        self.assertTrue(report.ok)

    def test_empty_file(self):
        report = validate_text("\n\n")
        self.assertIn("E_EMPTY_FILE", codes(report))


class RowTests(unittest.TestCase):
    def test_column_count(self):
        text = make_csv([make_row()]) + "2;A;B\n"
        report = validate_text(text)
        self.assertIn("E_COLUMN_COUNT", codes(report))

    def test_duplicate_id(self):
        report = validate_text(make_csv([make_row("1"), make_row("1", "Другой")]))
        self.assertIn("E_DUPLICATE_ID", codes(report))

    def test_empty_id(self):
        report = validate_text(make_csv([make_row("")]))
        self.assertIn("E_EMPTY_ID", codes(report))

    def test_non_numeric_id_warning(self):
        report = validate_text(make_csv([make_row("q-1")]))
        self.assertTrue(report.ok)
        self.assertIn("W_NON_NUMERIC_ID", codes(report))

    def test_duplicate_question_in_same_group(self):
        report = validate_text(
            make_csv([make_row("1", "Один вопрос"), make_row("2", "Один вопрос")])
        )
        self.assertIn("E_DUPLICATE_QUESTION", codes(report))

    def test_shared_question_across_groups(self):
        report = validate_text(
            make_csv(
                [
                    make_row("1", "Общий вопрос", group="ITR_Section1"),
                    make_row("2", "Общий вопрос", group="RZA_Section1"),
                ]
            )
        )
        self.assertTrue(report.ok)
        self.assertEqual(report.stats.shared_questions, 1)
        self.assertIn("I_SHARED_QUESTIONS", codes(report))

    def test_empty_question(self):
        report = validate_text(make_csv([make_row(question="")]))
        self.assertIn("E_EMPTY_QUESTION", codes(report))


class AnswerTests(unittest.TestCase):
    def test_too_few_answers(self):
        report = validate_text(make_csv([make_row(answers=("A",))]))
        self.assertIn("E_TOO_FEW_ANSWERS", codes(report))

    def test_min_answers_can_be_lowered(self):
        report = validate_text(make_csv([make_row(answers=("A",))]), min_answers=1)
        self.assertTrue(report.ok)

    def test_answer_gap(self):
        report = validate_text(make_csv([make_row(answers=("A", "", "C"))]))
        self.assertIn("W_ANSWER_GAP", codes(report))

    def test_correct_empty(self):
        report = validate_text(make_csv([make_row(correct="")]))
        self.assertIn("E_CORRECT_EMPTY", codes(report))

    def test_correct_format(self):
        report = validate_text(make_csv([make_row(correct="0,x")]))
        self.assertIn("E_CORRECT_FORMAT", codes(report))

    def test_correct_range(self):
        report = validate_text(make_csv([make_row(correct="10")]))
        self.assertIn("E_CORRECT_RANGE", codes(report))

    def test_correct_duplicate(self):
        report = validate_text(make_csv([make_row(correct="0,0")]))
        self.assertIn("E_CORRECT_DUPLICATE", codes(report))

    def test_correct_points_to_empty_answer(self):
        report = validate_text(make_csv([make_row(answers=("A", ""), correct="1")]))
        self.assertIn("E_CORRECT_EMPTY_ANSWER", codes(report))

    def test_multiple_correct(self):
        report = validate_text(make_csv([make_row(correct="0, 1")]))
        self.assertTrue(report.ok)
        self.assertEqual(report.questions[0].correct, (0, 1))
        self.assertTrue(report.questions[0].is_multiple_choice)


class GroupTests(unittest.TestCase):
    def test_invalid_group(self):
        report = validate_text(make_csv([make_row(group="OTHER")]))
        self.assertIn("E_GROUP_FORMAT", codes(report))

    def test_any_group(self):
        report = validate_text(
            make_csv([make_row(group="OTHER")]), group_pattern=None
        )
        self.assertTrue(report.ok)

    def test_invalid_group_regex(self):
        with self.assertRaises(ValueError):
            validate_text(make_csv([make_row()]), group_pattern="[")


class HintTests(unittest.TestCase):
    def test_empty_hint_warning(self):
        report = validate_text(make_csv([make_row(hint="")]))
        self.assertTrue(report.ok)
        self.assertIn("W_EMPTY_HINT", codes(report))

    def test_hint_quote_warning(self):
        report = validate_text(make_csv([make_row(hint='"Правила')]))
        self.assertIn("W_HINT_QUOTE", codes(report))

    def test_service_tail_warning(self):
        report = validate_text(make_csv([make_row(question="Вопрос? Всего ответов")]))
        self.assertIn("W_SERVICE_TAIL", codes(report))

    def test_normative_tail_warning(self):
        report = validate_text(
            make_csv([make_row(question="Вопрос? (ПУЭ, п. 1.1)")])
        )
        self.assertIn("W_HINT_IN_QUESTION", codes(report))

    def test_hint_tails_can_be_disabled(self):
        report = validate_text(
            make_csv([make_row(question="Вопрос? (ПУЭ, п. 1.1)")]),
            check_hint_tails=False,
        )
        self.assertNotIn("W_HINT_IN_QUESTION", codes(report))


class StatsTests(unittest.TestCase):
    def test_stats(self):
        report = validate_text(
            make_csv(
                [
                    make_row("1", "A", ("A", "B"), "0", "ITR_Section1", "h"),
                    make_row("2", "B", ("A", "B", "C"), "1", "ITR_Section2", ""),
                ]
            )
        )
        self.assertEqual(report.stats.questions, 2)
        self.assertEqual(report.stats.groups["ITR_Section1"], 1)
        self.assertEqual(report.stats.answers[2], 1)
        self.assertEqual(report.stats.answers[3], 1)
        self.assertEqual(report.stats.empty_hints, 1)
        self.assertIn("answers_distribution", report.stats.to_dict())


if __name__ == "__main__":
    unittest.main()
