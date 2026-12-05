"""Проверка структуры и содержимого банка тестовых вопросов."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Pattern, Tuple

from .model import (
    ANSWER_COLUMNS,
    ANSWER_COUNT,
    CORRECT_COLUMN,
    DEFAULT_GROUP_PATTERN,
    GROUP_COLUMN,
    HINT_COLUMN,
    ID_COLUMN,
    QUESTION_COLUMN,
    REQUIRED_COLUMNS,
    Issue,
    Question,
    Report,
    Stats,
)
from .parser import CsvParseError, Row, parse_rows

_HINT_TAIL_RE = re.compile(r"(?i)(Всего ответов|Выбрано)\s*[:—-]?\s*$")
_NORMATIVE_TAIL_RE = re.compile(
    r"(?i)\([^()]*(ПУЭ|ПТЭ|приказ|правила)[^()]*\)\s*$"
)


def _normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def _add(
    report: Report,
    severity: str,
    code: str,
    message: str,
    line: Optional[int] = None,
    field: Optional[str] = None,
) -> None:
    report.add(Issue(severity=severity, code=code, message=message, line=line, field=field))


def _header_mapping(
    header: Row,
    report: Report,
    allow_extra: bool,
) -> Optional[Dict[str, int]]:
    names = [field.value.strip().lower() for field in header.fields]
    duplicates = sorted({name for name in names if names.count(name) > 1 and name})
    for name in duplicates:
        _add(
            report,
            "error",
            "E_DUPLICATE_COLUMN",
            "колонка {!r} встречается в заголовке несколько раз".format(name),
            header.line,
        )

    missing = [column for column in REQUIRED_COLUMNS if column not in names]
    for column in missing:
        _add(
            report,
            "error",
            "E_MISSING_COLUMN",
            "в заголовке нет обязательной колонки {!r}".format(column),
            header.line,
        )

    extra = [name for name in names if name and name not in REQUIRED_COLUMNS]
    if extra and not allow_extra:
        _add(
            report,
            "error",
            "E_EXTRA_COLUMN",
            "лишние колонки: {}. Используйте --allow-extra, если это нужно".format(
                ", ".join(extra)
            ),
            header.line,
        )

    if missing:
        return None

    mapping: Dict[str, int] = {}
    for column in REQUIRED_COLUMNS:
        mapping[column] = names.index(column)
    return mapping


def _parse_correct(
    raw: str,
    answers: Tuple[str, ...],
    report: Report,
    line: int,
) -> Tuple[int, ...]:
    if not raw.strip():
        _add(
            report,
            "error",
            "E_CORRECT_EMPTY",
            "поле correct пустое: укажите хотя бы один индекс",
            line,
            CORRECT_COLUMN,
        )
        return ()

    result: List[int] = []
    for part in raw.split(","):
        value = part.strip()
        if not value:
            _add(
                report,
                "error",
                "E_CORRECT_FORMAT",
                "пустой элемент в correct: ожидается список индексов через запятую",
                line,
                CORRECT_COLUMN,
            )
            continue
        try:
            index = int(value)
        except ValueError:
            _add(
                report,
                "error",
                "E_CORRECT_FORMAT",
                "correct содержит {!r}, а не целое число".format(value),
                line,
                CORRECT_COLUMN,
            )
            continue
        if index < 0 or index >= ANSWER_COUNT:
            _add(
                report,
                "error",
                "E_CORRECT_RANGE",
                "индекс {} вне диапазона 0…{}".format(index, ANSWER_COUNT - 1),
                line,
                CORRECT_COLUMN,
            )
            continue
        if index in result:
            _add(
                report,
                "error",
                "E_CORRECT_DUPLICATE",
                "индекс {} указан в correct дважды".format(index),
                line,
                CORRECT_COLUMN,
            )
            continue
        if not answers[index]:
            _add(
                report,
                "error",
                "E_CORRECT_EMPTY_ANSWER",
                "correct ссылается на пустой answer{}".format(index + 1),
                line,
                CORRECT_COLUMN,
            )
            continue
        result.append(index)
    return tuple(result)


def _check_answers(
    answers: Tuple[str, ...],
    report: Report,
    line: int,
    min_answers: int,
) -> None:
    filled = [index for index, value in enumerate(answers) if value]
    if len(filled) < min_answers:
        _add(
            report,
            "error",
            "E_TOO_FEW_ANSWERS",
            "заполнено вариантов ответа: {}, нужно минимум {}".format(
                len(filled), min_answers
            ),
            line,
            "answer1…answer10",
        )
    if filled and filled[0] != 0:
        _add(
            report,
            "warning",
            "W_ANSWER_GAP",
            "answer1 пуст, хотя следующие варианты заполнены",
            line,
            "answer1…answer10",
        )
    for previous, current in zip(filled, filled[1:]):
        if current != previous + 1:
            _add(
                report,
                "warning",
                "W_ANSWER_GAP",
                "пропуск между answer{} и answer{}".format(previous + 1, current + 1),
                line,
                "answer1…answer10",
            )
            break


def _check_question_text(
    text: str,
    report: Report,
    line: int,
    check_hint_tails: bool,
) -> None:
    if not text:
        _add(report, "error", "E_EMPTY_QUESTION", "текст вопроса пуст", line, QUESTION_COLUMN)
        return
    if len(text) > 2000:
        _add(
            report,
            "warning",
            "W_LONG_QUESTION",
            "очень длинный вопрос: {} символов".format(len(text)),
            line,
            QUESTION_COLUMN,
        )
    if check_hint_tails:
        if _HINT_TAIL_RE.search(text):
            _add(
                report,
                "warning",
                "W_SERVICE_TAIL",
                "в тексте вопроса остался служебный хвост (Всего ответов/Выбрано)",
                line,
                QUESTION_COLUMN,
            )
        elif _NORMATIVE_TAIL_RE.search(text):
            _add(
                report,
                "warning",
                "W_HINT_IN_QUESTION",
                "вопрос заканчивается нормативной ссылкой; возможно, её место в hint",
                line,
                QUESTION_COLUMN,
            )


def _check_hint(hint: str, report: Report, line: int) -> None:
    if not hint:
        _add(
            report,
            "warning",
            "W_EMPTY_HINT",
            "пояснение (hint) пустое",
            line,
            HINT_COLUMN,
        )
        return
    if hint.startswith('"') and hint.count('"') % 2 == 1:
        _add(
            report,
            "warning",
            "W_HINT_QUOTE",
            "hint начинается с кавычки и содержит непарную кавычку — проверьте экранирование",
            line,
            HINT_COLUMN,
        )


def validate_text(
    text: str,
    *,
    path: Optional[str] = None,
    delimiter: str = ";",
    strict: bool = True,
    group_pattern: Optional[str] = DEFAULT_GROUP_PATTERN,
    allow_extra_columns: bool = False,
    min_answers: int = 2,
    check_hint_tails: bool = True,
) -> Report:
    """Разобрать и проверить CSV-текст.

    ``group_pattern=None`` отключает проверку кодов групп (полезно для
    произвольных банков вопросов).
    """

    report = Report(path=path)
    if min_answers < 1:
        raise ValueError("min_answers должен быть не меньше 1")
    if text.startswith("\ufeff"):
        text = text[1:]

    try:
        rows = parse_rows(text, delimiter=delimiter, strict=strict)
    except CsvParseError as error:
        _add(report, "error", error.code, error.message, error.line)
        return report

    rows = [row for row in rows if any(field.value.strip() for field in row.fields)]
    if not rows:
        _add(report, "error", "E_EMPTY_FILE", "файл пуст или содержит только пустые строки")
        return report

    header = rows[0]
    mapping = _header_mapping(header, report, allow_extra_columns)
    if mapping is None:
        return report

    compiled_group: Optional[Pattern[str]] = None
    if group_pattern:
        try:
            compiled_group = re.compile(group_pattern)
        except re.error as error:
            raise ValueError("некорректное регулярное выражение группы: {}".format(error))

    stats = Stats()
    by_text_groups: Dict[str, set] = defaultdict(set)
    by_group_text: Dict[Tuple[str, str], int] = {}
    seen_ids: Dict[str, int] = {}

    for row in rows[1:]:
        values = row.values()
        if len(values) != len(header.fields):
            _add(
                report,
                "error",
                "E_COLUMN_COUNT",
                "в строке {} колонок, ожидалось {}".format(len(values), len(header.fields)),
                row.line,
            )
            continue

        def get(column: str) -> str:
            return values[mapping[column]].strip()

        stats.rows += 1
        question_id = get(ID_COLUMN)
        question_text = get(QUESTION_COLUMN)
        answers = tuple(get(column) for column in ANSWER_COLUMNS)
        correct_raw = get(CORRECT_COLUMN)
        group = get(GROUP_COLUMN)
        hint = get(HINT_COLUMN)

        if not question_id:
            _add(report, "error", "E_EMPTY_ID", "пустой id", row.line, ID_COLUMN)
        elif question_id in seen_ids:
            _add(
                report,
                "error",
                "E_DUPLICATE_ID",
                "id {!r} уже встречался в строке {}".format(
                    question_id, seen_ids[question_id]
                ),
                row.line,
                ID_COLUMN,
            )
        else:
            seen_ids[question_id] = row.line
            if not question_id.isdigit():
                _add(
                    report,
                    "warning",
                    "W_NON_NUMERIC_ID",
                    "id {!r} не является числом".format(question_id),
                    row.line,
                    ID_COLUMN,
                )

        _check_question_text(question_text, report, row.line, check_hint_tails)
        _check_answers(answers, report, row.line, min_answers)
        correct = _parse_correct(correct_raw, answers, report, row.line)
        _check_hint(hint, report, row.line)

        if not group:
            _add(report, "error", "E_EMPTY_GROUP", "пустая группа", row.line, GROUP_COLUMN)
        elif compiled_group is not None and not compiled_group.match(group):
            _add(
                report,
                "error",
                "E_GROUP_FORMAT",
                "группа {!r} не соответствует шаблону {}".format(group, group_pattern),
                row.line,
                GROUP_COLUMN,
            )

        if question_text:
            normalized = _normalize_text(question_text)
            by_text_groups[normalized].add(group)
            key = (group, normalized)
            if key in by_group_text:
                _add(
                    report,
                    "error",
                    "E_DUPLICATE_QUESTION",
                    "такой вопрос уже есть в группе {} (строка {})".format(
                        group, by_group_text[key]
                    ),
                    row.line,
                    QUESTION_COLUMN,
                )
            else:
                by_group_text[key] = row.line

        stats.answers[len([value for value in answers if value])] += 1
        stats.groups[group] += 1
        if not hint:
            stats.empty_hints += 1

        report.questions.append(
            Question(
                id=question_id,
                text=question_text,
                answers=answers,
                correct=correct,
                group=group,
                hint=hint,
                line=row.line,
                correct_raw=correct_raw,
            )
        )

    stats.questions = len(report.questions)
    stats.unique_questions = len(by_text_groups)
    stats.shared_questions = sum(
        1 for groups in by_text_groups.values() if len(groups) > 1
    )
    report.stats = stats

    if stats.shared_questions:
        _add(
            report,
            "info",
            "I_SHARED_QUESTIONS",
            "общих формулировок в разных группах: {}".format(stats.shared_questions),
        )

    return report


def load_file(
    path: str,
    *,
    encoding: str = "utf-8-sig",
    delimiter: str = ";",
    strict: bool = True,
    group_pattern: Optional[str] = DEFAULT_GROUP_PATTERN,
    allow_extra_columns: bool = False,
    min_answers: int = 2,
    check_hint_tails: bool = True,
) -> Report:
    """Прочитать файл и вернуть отчёт о проверке."""

    file_path = Path(path)
    try:
        text = file_path.read_text(encoding=encoding)
    except UnicodeDecodeError as error:
        report = Report(path=str(file_path))
        _add(
            report,
            "error",
            "E_ENCODING",
            "не удалось прочитать файл как {}: {}".format(encoding, error),
        )
        return report
    except OSError as error:
        report = Report(path=str(file_path))
        _add(report, "error", "E_IO", "не удалось открыть файл: {}".format(error))
        return report

    return validate_text(
        text,
        path=str(file_path),
        delimiter=delimiter,
        strict=strict,
        group_pattern=group_pattern,
        allow_extra_columns=allow_extra_columns,
        min_answers=min_answers,
        check_hint_tails=check_hint_tails,
    )
