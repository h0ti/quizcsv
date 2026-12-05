"""CLI для quizcsv."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional, Sequence

from . import __version__
from .model import DEFAULT_GROUP_PATTERN, Issue, Report
from .validator import load_file

_COLORS = {
    "red": "\033[31m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "green": "\033[32m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "reset": "\033[0m",
}


class Console:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def paint(self, text: str, color: str) -> str:
        if not self.enabled:
            return text
        return "{}{}{}".format(_COLORS[color], text, _COLORS["reset"])

    def heading(self, text: str) -> str:
        return self.paint(text, "bold")

    def error(self, text: str) -> str:
        return self.paint(text, "red")

    def warning(self, text: str) -> str:
        return self.paint(text, "yellow")

    def info(self, text: str) -> str:
        return self.paint(text, "blue")

    def ok(self, text: str) -> str:
        return self.paint(text, "green")


def _add_common_arguments(
    parser: argparse.ArgumentParser, include_json: bool = True
) -> None:
    parser.add_argument("path", help="путь к CSV-файлу")
    parser.add_argument(
        "--delimiter",
        default=";",
        help="разделитель полей (по умолчанию: ;)",
    )
    parser.add_argument(
        "--no-strict",
        action="store_true",
        help="не падать на кавычках в неожиданных местах",
    )
    parser.add_argument(
        "--group-regex",
        default=DEFAULT_GROUP_PATTERN,
        help="регулярное выражение для group (по умолчанию: %(default)s)",
    )
    parser.add_argument(
        "--any-group",
        action="store_true",
        help="не проверять формат group",
    )
    parser.add_argument(
        "--allow-extra",
        action="store_true",
        help="разрешить дополнительные колонки в заголовке",
    )
    parser.add_argument(
        "--min-answers",
        type=int,
        default=2,
        metavar="N",
        help="минимум заполненных вариантов ответа (по умолчанию: 2)",
    )
    parser.add_argument(
        "--no-hint-tails",
        action="store_true",
        help="не искать нормативные ссылки в тексте вопроса",
    )
    if include_json:
        parser.add_argument("--json", action="store_true", help="вывести JSON")
    parser.add_argument("--no-color", action="store_true", help="отключить цвет")


def _load(args: argparse.Namespace) -> Report:
    return load_file(
        args.path,
        delimiter=args.delimiter,
        strict=not args.no_strict,
        group_pattern=None if args.any_group else args.group_regex,
        allow_extra_columns=args.allow_extra,
        min_answers=args.min_answers,
        check_hint_tails=not args.no_hint_tails,
    )


def _location(issue: Issue) -> str:
    parts: List[str] = []
    if issue.line is not None:
        parts.append("строка {}".format(issue.line))
    if issue.field:
        parts.append(issue.field)
    return ", ".join(parts)


def _render_issues(report: Report, console: Console) -> None:
    if not report.issues:
        print()
        print(console.ok("Проблем не найдено."))
        return
    print()
    for issue in report.sorted_issues():
        if issue.severity == "error":
            label = console.error("ОШИБКА")
        elif issue.severity == "warning":
            label = console.warning("ПРЕДУПРЕЖДЕНИЕ")
        else:
            label = console.info("ИНФО")
        location = _location(issue)
        prefix = " {}".format(location) if location else ""
        print(
            "{} [{}]{}: {}".format(label, issue.code, prefix, issue.message)
        )


def render_report(report: Report, console: Console) -> None:
    stats = report.stats
    print(console.heading("quizcsv · {}".format(report.path or "<text>")))
    print(
        "Строк: {} · Вопросов: {} · Уникальных: {} · Групп: {}".format(
            stats.rows, stats.questions, stats.unique_questions, len(stats.groups)
        )
    )
    counts = "Ошибки: {} · Предупреждения: {} · Инфо: {}".format(
        len(report.errors), len(report.warnings), len(report.infos)
    )
    print(console.error(counts) if report.errors else counts)
    if stats.groups:
        groups = ", ".join(
            "{}={}".format(name or "<пусто>", count)
            for name, count in sorted(stats.groups.items())
        )
        print("Группы: {}".format(groups))
    _render_issues(report, console)


def render_stats(report: Report, console: Console) -> None:
    stats = report.stats
    print(console.heading("Статистика · {}".format(report.path or "<text>")))
    print("Вопросов: {}".format(stats.questions))
    print("Уникальных формулировок: {}".format(stats.unique_questions))
    print("Общих формулировок в разных группах: {}".format(stats.shared_questions))
    print("Пустых пояснений: {}".format(stats.empty_hints))
    if stats.groups:
        print()
        print("По группам:")
        width = max(len(name) for name in stats.groups)
        for name, count in sorted(stats.groups.items()):
            print("  {:<{}}  {}".format(name or "<пусто>", width, count))
    if stats.answers:
        print()
        print("Распределение по числу вариантов ответа:")
        for count, questions in sorted(stats.answers.items()):
            print("  {} → {}".format(count, questions))
    print()
    print(
        "Ошибки: {} · Предупреждения: {}".format(
            len(report.errors), len(report.warnings)
        )
    )


def _convert(report: Report, output_format: str) -> str:
    if output_format == "jsonl":
        return "\n".join(
            json.dumps(question.to_dict(), ensure_ascii=False)
            for question in report.questions
        )
    return json.dumps(
        [question.to_dict() for question in report.questions],
        ensure_ascii=False,
        indent=2,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quizcsv",
        description="Парсер и валидатор CSV-банков тестовых вопросов.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser(
        "validate", help="проверить файл и показать замечания"
    )
    _add_common_arguments(validate_parser)
    validate_parser.add_argument(
        "--fail-on-warning",
        action="store_true",
        help="вернуть код 1, если есть предупреждения",
    )

    stats_parser = subparsers.add_parser("stats", help="показать статистику по банку")
    _add_common_arguments(stats_parser)

    convert_parser = subparsers.add_parser(
        "convert", help="преобразовать банк в JSON или JSONL"
    )
    _add_common_arguments(convert_parser, include_json=False)
    convert_parser.add_argument(
        "--format",
        choices=("json", "jsonl"),
        default="json",
        help="формат вывода (по умолчанию: json)",
    )
    convert_parser.add_argument(
        "--output",
        "-o",
        help="файл для записи; по умолчанию stdout",
    )
    convert_parser.add_argument(
        "--force",
        action="store_true",
        help="писать вывод даже при ошибках валидации",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    console = Console(enabled=not args.no_color and sys.stdout.isatty())

    try:
        report = _load(args)
    except ValueError as error:
        print("ошибка: {}".format(error), file=sys.stderr)
        return 2

    if args.command == "validate":
        if args.json:
            print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        else:
            render_report(report, console)
        if report.errors:
            return 1
        if args.fail_on_warning and report.warnings:
            return 1
        return 0

    if args.command == "stats":
        if args.json:
            print(json.dumps(report.stats.to_dict(), ensure_ascii=False, indent=2))
        else:
            render_stats(report, console)
        return 1 if report.errors else 0

    if args.command == "convert":
        if report.errors and not args.force:
            render_report(report, console)
            print()
            print("конвертация отменена: сначала исправьте ошибки", file=sys.stderr)
            return 1
        payload = _convert(report, args.format)
        if args.output:
            try:
                with open(args.output, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(payload)
                    if not payload.endswith("\n"):
                        handle.write("\n")
            except OSError as error:
                print("ошибка записи: {}".format(error), file=sys.stderr)
                return 2
            print(
                "записано вопросов: {} → {}".format(len(report.questions), args.output)
            )
        else:
            print(payload)
        return 0

    parser.print_help()
    return 2
