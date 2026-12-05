import unittest

from quizcsv.parser import CsvParseError, parse_rows


def values(rows):
    return [[field.value for field in row.fields] for row in rows]


class ParseRowsTests(unittest.TestCase):
    def test_simple_rows(self):
        rows = parse_rows("id;question\n1;Привет")
        self.assertEqual(values(rows), [["id", "question"], ["1", "Привет"]])
        self.assertEqual(rows[0].line, 1)
        self.assertEqual(rows[1].line, 2)

    def test_quoted_delimiter(self):
        rows = parse_rows('1;"Точка с запятой ;";3')
        self.assertEqual(values(rows), [["1", "Точка с запятой ;", "3"]])

    def test_escaped_quotes(self):
        rows = parse_rows('1;"Он сказал ""да"""')
        self.assertEqual(values(rows), [["1", 'Он сказал "да"']])

    def test_multiline_field(self):
        rows = parse_rows('1;"Первая строка\nвторая строка";3')
        self.assertEqual(values(rows), [["1", "Первая строка\nвторая строка", "3"]])
        self.assertEqual(len(rows), 1)

    def test_crlf(self):
        rows = parse_rows("a;b\r\nc;d\r\n")
        self.assertEqual(values(rows), [["a", "b"], ["c", "d"]])

    def test_trailing_delimiter(self):
        rows = parse_rows("a;b;")
        self.assertEqual(values(rows), [["a", "b", ""]])

    def test_empty_input(self):
        self.assertEqual(parse_rows(""), [])

    def test_empty_fields(self):
        rows = parse_rows(";a;;b")
        self.assertEqual(values(rows), [["", "a", "", "b"]])

    def test_field_positions(self):
        rows = parse_rows("a;b\nc;d")
        self.assertEqual((rows[0].fields[1].line, rows[0].fields[1].column), (1, 3))
        self.assertEqual((rows[1].fields[1].line, rows[1].fields[1].column), (2, 3))

    def test_unclosed_quote(self):
        with self.assertRaises(CsvParseError) as context:
            parse_rows('1;"не закрыто')
        self.assertEqual(context.exception.code, "E_UNCLOSED_QUOTE")
        self.assertEqual(context.exception.line, 1)

    def test_quote_in_unquoted_field(self):
        with self.assertRaises(CsvParseError) as context:
            parse_rows('1;он сказал "да"')
        self.assertEqual(context.exception.code, "E_QUOTE_IN_UNQUOTED")

    def test_char_after_closing_quote(self):
        with self.assertRaises(CsvParseError) as context:
            parse_rows('1;"a"b')
        self.assertEqual(context.exception.code, "E_CHAR_AFTER_QUOTE")

    def test_lenient_mode(self):
        rows = parse_rows('1;он сказал "да"', strict=False)
        self.assertEqual(values(rows), [["1", 'он сказал "да"']])

    def test_rejects_multichar_delimiter(self):
        with self.assertRaises(ValueError):
            parse_rows("a;b", delimiter=";;")


if __name__ == "__main__":
    unittest.main()
