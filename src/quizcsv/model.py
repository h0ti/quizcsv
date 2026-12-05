"""Модель банка тестовых вопросов и отчёт о проверке."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

ANSWER_COUNT = 10
ID_COLUMN = "id"
QUESTION_COLUMN = "question"
ANSWER_COLUMNS = tuple("answer{}".format(i) for i in range(1, ANSWER_COUNT + 1))
CORRECT_COLUMN = "correct"
GROUP_COLUMN = "group"
HINT_COLUMN = "hint"

REQUIRED_COLUMNS: Tuple[str, ...] = (
    ID_COLUMN,
    QUESTION_COLUMN,
) + ANSWER_COLUMNS + (
    CORRECT_COLUMN,
    GROUP_COLUMN,
    HINT_COLUMN,
)

DEFAULT_GROUP_PATTERN = r"^(ITR|RZA|ELEK)_Section[123]$"


@dataclass(frozen=True)
class Question:
    """Вопрос в нормализованном виде."""

    id: str
    text: str
    answers: Tuple[str, ...]
    correct: Tuple[int, ...]
    group: str
    hint: str
    line: int
    correct_raw: str = field(default="", compare=False, repr=False)

    @property
    def filled_answers(self) -> Tuple[Tuple[int, str], ...]:
        return tuple((index, value) for index, value in enumerate(self.answers) if value)

    @property
    def is_multiple_choice(self) -> bool:
        return len(self.correct) > 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "question": self.text,
            "answers": list(self.answers),
            "correct": list(self.correct),
            "group": self.group,
            "hint": self.hint,
            "line": self.line,
        }


@dataclass(frozen=True)
class Issue:
    """Одно замечание валидатора."""

    severity: str  # "error" | "warning" | "info"
    code: str
    message: str
    line: Optional[int] = None
    field: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
            "line": self.line,
            "field": self.field,
        }


@dataclass
class Stats:
    """Сводная статистика по банку."""

    rows: int = 0
    questions: int = 0
    unique_questions: int = 0
    shared_questions: int = 0
    groups: Counter = field(default_factory=Counter)
    answers: Counter = field(default_factory=Counter)
    empty_hints: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rows": self.rows,
            "questions": self.questions,
            "unique_questions": self.unique_questions,
            "shared_questions": self.shared_questions,
            "groups": dict(sorted(self.groups.items())),
            "answers_distribution": {str(k): v for k, v in sorted(self.answers.items())},
            "empty_hints": self.empty_hints,
        }


@dataclass
class Report:
    """Результат разбора и проверки файла."""

    path: Optional[str]
    questions: List[Question] = field(default_factory=list)
    issues: List[Issue] = field(default_factory=list)
    stats: Stats = field(default_factory=Stats)

    @property
    def errors(self) -> List[Issue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> List[Issue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def infos(self) -> List[Issue]:
        return [issue for issue in self.issues if issue.severity == "info"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def add(self, issue: Issue) -> None:
        self.issues.append(issue)

    def extend(self, issues: Iterable[Issue]) -> None:
        self.issues.extend(issues)

    def sorted_issues(self) -> List[Issue]:
        order = {"error": 0, "warning": 1, "info": 2}
        return sorted(
            self.issues,
            key=lambda issue: (
                order.get(issue.severity, 3),
                issue.line if issue.line is not None else 10 ** 9,
                issue.code,
            ),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "ok": self.ok,
            "counts": {
                "errors": len(self.errors),
                "warnings": len(self.warnings),
                "infos": len(self.infos),
            },
            "stats": self.stats.to_dict(),
            "issues": [issue.to_dict() for issue in self.sorted_issues()],
            "questions": [question.to_dict() for question in self.questions],
        }
