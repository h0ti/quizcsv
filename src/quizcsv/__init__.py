"""quizcsv — парсер и валидатор CSV-банков тестовых вопросов."""

from __future__ import annotations

from .model import (
    ANSWER_COLUMNS,
    ANSWER_COUNT,
    DEFAULT_GROUP_PATTERN,
    Issue,
    Question,
    Report,
    REQUIRED_COLUMNS,
    Stats,
)
from .parser import CsvParseError, Field, Row, parse_rows
from .validator import load_file, validate_text

__version__ = "0.1.0"

__all__ = [
    "ANSWER_COLUMNS",
    "ANSWER_COUNT",
    "CsvParseError",
    "DEFAULT_GROUP_PATTERN",
    "Field",
    "Issue",
    "Question",
    "REQUIRED_COLUMNS",
    "Report",
    "Row",
    "Stats",
    "__version__",
    "load_file",
    "parse_rows",
    "validate_text",
]
