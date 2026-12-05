"""Строгий CSV-парсер с координатами полей.

Стандартный модуль :mod:`csv` намеренно «чинит» некорректные строки и не
сообщает, где именно возникла проблема. Для банков тестовых вопросов это
опасно: одна сдвинутая колонка тихо превращает вопрос в мусор. Этот парсер
падает с понятной ошибкой и хранит номер строки/колонки каждого поля.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple


class CsvParseError(ValueError):
    """Ошибка разбора CSV с точной позицией."""

    def __init__(self, message: str, line: int, column: int, code: str = "E_PARSE") -> None:
        self.message = message
        self.line = line
        self.column = column
        self.code = code
        super().__init__("{} (строка {}, колонка {})".format(message, line, column))


@dataclass(frozen=True)
class Field:
    """Значение поля и позиция его начала в исходном тексте."""

    value: str
    line: int
    column: int


@dataclass(frozen=True)
class Row:
    """Одна запись CSV."""

    fields: Tuple[Field, ...]
    line: int

    def values(self) -> List[str]:
        return [field.value for field in self.fields]


def _positions(text: str) -> Tuple[List[Tuple[int, int]], Tuple[int, int]]:
    """Вернуть позицию каждого символа и позицию конца текста."""

    result: List[Tuple[int, int]] = []
    line = 1
    column = 1
    for char in text:
        result.append((line, column))
        if char == "\n":
            line += 1
            column = 1
        else:
            column += 1
    return result, (line, column)


def parse_rows(
    text: str,
    delimiter: str = ";",
    quote: str = '"',
    strict: bool = True,
) -> List[Row]:
    """Разобрать CSV-текст в список записей.

    Поддерживаются кавычки, удвоенные кавычки, переводы строк внутри полей,
    CRLF и пустые поля. В строгом режиме (по умолчанию) любая синтаксическая
    ошибка поднимает :class:`CsvParseError`.
    """

    if not isinstance(text, str):
        raise TypeError("text должен быть str")
    if len(delimiter) != 1:
        raise ValueError("delimiter должен быть одним символом")
    if len(quote) != 1:
        raise ValueError("quote должен быть одним символом")
    if delimiter == quote:
        raise ValueError("delimiter и quote не могут совпадать")

    # Единый перевод строки упрощает учёт позиций; CRLF внутри кавычек
    # превращается в \n, что для текстов вопросов допустимо.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    positions, end_position = _positions(text)
    length = len(text)

    def position_at(index: int) -> Tuple[int, int]:
        if index < length:
            return positions[index]
        return end_position

    rows: List[Row] = []
    fields: List[Field] = []
    buffer: List[str] = []
    field_start = 0
    state = "START"
    index = 0

    def end_field(end_index: int) -> None:
        nonlocal field_start
        line, column = position_at(field_start)
        fields.append(Field("".join(buffer), line, column))
        buffer.clear()
        field_start = end_index

    def end_row(row_index: int) -> None:
        row_line = fields[0].line if fields else position_at(row_index)[0]
        rows.append(Row(tuple(fields), row_line))
        fields.clear()

    while index < length:
        char = text[index]

        if state == "START":
            if char == quote:
                state = "QUOTED"
                field_start = index
                index += 1
            elif char == delimiter:
                end_field(index)
                field_start = index + 1
                index += 1
            elif char == "\n":
                end_field(index)
                end_row(index)
                field_start = index + 1
                index += 1
            else:
                state = "UNQUOTED"
                field_start = index
                buffer.append(char)
                index += 1

        elif state == "UNQUOTED":
            if char == delimiter:
                end_field(index)
                state = "START"
                field_start = index + 1
                index += 1
            elif char == "\n":
                end_field(index)
                end_row(index)
                state = "START"
                field_start = index + 1
                index += 1
            elif char == quote:
                if strict:
                    line, column = position_at(index)
                    raise CsvParseError(
                        "кавычка внутри поля без кавычек; заключите поле в кавычки",
                        line,
                        column,
                        code="E_QUOTE_IN_UNQUOTED",
                    )
                buffer.append(char)
                index += 1
            else:
                buffer.append(char)
                index += 1

        elif state == "QUOTED":
            if char == quote:
                state = "AFTER_QUOTE"
                index += 1
            else:
                buffer.append(char)
                index += 1

        elif state == "AFTER_QUOTE":
            if char == quote:
                buffer.append(quote)
                state = "QUOTED"
                index += 1
            elif char == delimiter:
                end_field(index)
                state = "START"
                field_start = index + 1
                index += 1
            elif char == "\n":
                end_field(index)
                end_row(index)
                state = "START"
                field_start = index + 1
                index += 1
            else:
                if strict:
                    line, column = position_at(index)
                    raise CsvParseError(
                        "ожидался разделитель или перевод строки после закрывающей кавычки",
                        line,
                        column,
                        code="E_CHAR_AFTER_QUOTE",
                    )
                buffer.append(char)
                state = "QUOTED"
                index += 1

    if state == "QUOTED":
        line, column = position_at(length)
        raise CsvParseError(
            "незакрытая кавычка в конце файла",
            line,
            column,
            code="E_UNCLOSED_QUOTE",
        )

    if state != "START" or (length > 0 and text[-1] == delimiter):
        end_field(length)
        end_row(length)

    return rows
