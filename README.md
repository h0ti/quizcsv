# quizcsv

**Парсер и валидатор CSV-банков тестовых вопросов — со строгими ошибками и координатами полей.**

[![CI](https://github.com/h0ti/quizcsv/actions/workflows/ci.yml/badge.svg)](https://github.com/h0ti/quizcsv/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> **English summary.** A zero-dependency parser and validator for semicolon-separated quiz banks:
> 15 columns, quoted fields, multiple correct answers, duplicate detection, and line-level diagnostics.
> CLI + Python API. The sample data is synthetic; no proprietary question banks are included.

---

## Зачем это нужно

Банки тестов часто живут в CSV, который собирают из Word или Excel. В таком файле
легко получить:

- `;` внутри вопроса или ответа — и колонки «съезжают» на одну;
- `""` внутри текста — и поле читается не так, как задумано;
- индекс правильного ответа, который ссылается на пустой вариант;
- дубль `id` или повтор вопроса в одной группе;
- 14 колонок вместо 15 — и половина банка молча превращается в мусор.

Стандартный `csv` в Python читает файл, но не знает вашу схему и не проверяет
связи между полями. `quizcsv` знает формат и говорит, **что именно** и **где**
сломалось.

```text
ОШИБКА [E_CORRECT_EMPTY_ANSWER] строка 4, correct: correct ссылается на пустой answer6
ОШИБКА [E_DUPLICATE_QUESTION] строка 7, question: такой вопрос уже есть в группе ITR_Section1 (строка 2)
ПРЕДУПРЕЖДЕНИЕ [W_ANSWER_GAP] строка 12, answer1…answer10: пропуск между answer1 и answer3
```

## Возможности

- строгий разбор CSV: кавычки, `""`, `;` внутри полей, переводы строк, CRLF, BOM;
- проверка схемы: 15 обязательных колонок, порядок не важен, лишние колонки — по флагу;
- проверка `correct`: диапазон `0…9`, дубли, ссылки на пустые ответы;
- проверка `group` по регулярному выражению (по умолчанию `ITR|RZA|ELEK` + `Section1…3`);
- поиск дублей `id`, повторов вопроса внутри группы и общих вопросов между группами;
- эвристики для «грязных» данных: служебные хвосты в вопросе, нормативные ссылки не в `hint`, непарные кавычки;
- статистика: количество вопросов, уникальных формулировок, распределение по группам и числу ответов;
- вывод в JSON/JSONL и коды возврата для CI;
- **ноль зависимостей**, Python 3.9+.

## Установка

```bash
git clone https://github.com/h0ti/quizcsv.git
cd quizcsv
python -m pip install -e .
```

Или через [pipx](https://pipx.pypa.io/):

```bash
pipx install git+https://github.com/h0ti/quizcsv.git
```

Проверка:

```bash
quizcsv --version
quizcsv validate examples/sample_bank.csv
```

Если после установки команда `quizcsv` не найдена (каталог `Scripts` не в `PATH`),
используйте `python -m quizcsv` — поведение то же.

На Windows с русской консолью, если вместо текста видны «кракозябры», задайте
`set PYTHONUTF8=1` или запускайте в Windows Terminal.

## Быстрый старт

```bash
# Проверить банк и получить человекочитаемый отчёт
quizcsv validate bank.csv

# Машинный формат для CI
quizcsv validate bank.csv --json

# Статистика по группам и вариантам ответов
quizcsv stats bank.csv

# Преобразовать в JSONL
quizcsv convert bank.csv --format jsonl --output bank.jsonl
```

Пример вывода на синтетическом банке:

```text
quizcsv · examples/sample_bank.csv
Строк: 12 · Вопросов: 12 · Уникальных: 11 · Групп: 8
Ошибки: 0 · Предупреждения: 2 · Инфо: 1
Группы: ELEK_Section1=1, ELEK_Section2=1, ELEK_Section3=1, ITR_Section1=5, ...

ПРЕДУПРЕЖДЕНИЕ [W_ANSWER_GAP] строка 12, answer1…answer10: пропуск между answer1 и answer3
ПРЕДУПРЕЖДЕНИЕ [W_EMPTY_HINT] строка 13, hint: пояснение (hint) пустое
ИНФО [I_SHARED_QUESTIONS]: общих формулировок в разных группах: 1
```

### Коды возврата

| Код | Значение |
|-----|----------|
| `0` | ошибок нет (предупреждения допустимы) |
| `1` | есть ошибки валидации или файл не прочитан |
| `2` | ошибка использования: неверный аргумент, регулярное выражение и т. п. |

Для строгого CI добавьте `--fail-on-warning`.

## Python API

```python
from quizcsv import load_file

report = load_file("bank.csv")

print(report.ok)                 # True, если нет ошибок
print(len(report.questions))     # количество вопросов
print(report.stats.to_dict())    # статистика

for issue in report.sorted_issues():
    print(issue.severity, issue.code, issue.line, issue.message)
```

Разбор без файла:

```python
from quizcsv import validate_text

report = validate_text("id;question;answer1;...;hint\n1;Вопрос?;Да;Нет;...;0;ITR_Section1;Пояснение")
```

## Формат файла

- UTF-8 с BOM или без; разделитель `;`.
- Первая строка — заголовок.
- 15 колонок: `id`, `question`, `answer1…answer10`, `correct`, `group`, `hint`.
- `correct` — индексы правильных ответов **с нуля**, через запятую: `0`, `0,2`.
- Пустые `answerN` допустимы, если вариантов меньше десяти.
- `;` и переводы строк внутри поля заключаются в `"..."`; кавычка внутри — `""`.

Подробное описание с примерами: [docs/FORMAT.md](docs/FORMAT.md).

## Проверки

| Код | Уровень | Что значит |
|-----|---------|------------|
| `E_COLUMN_COUNT` | ошибка | в строке не 15 колонок |
| `E_MISSING_COLUMN` | ошибка | в заголовке нет обязательной колонки |
| `E_EXTRA_COLUMN` | ошибка | лишняя колонка (отключается `--allow-extra`) |
| `E_DUPLICATE_COLUMN` | ошибка | колонка повторяется в заголовке |
| `E_DUPLICATE_ID` | ошибка | `id` встречается дважды |
| `E_EMPTY_ID` | ошибка | пустой `id` |
| `E_EMPTY_QUESTION` | ошибка | пустой текст вопроса |
| `E_TOO_FEW_ANSWERS` | ошибка | меньше двух заполненных ответов |
| `E_CORRECT_EMPTY` | ошибка | пустой `correct` |
| `E_CORRECT_FORMAT` | ошибка | `correct` — не список целых чисел |
| `E_CORRECT_RANGE` | ошибка | индекс вне `0…9` |
| `E_CORRECT_DUPLICATE` | ошибка | индекс повторяется |
| `E_CORRECT_EMPTY_ANSWER` | ошибка | индекс ссылается на пустой ответ |
| `E_GROUP_FORMAT` | ошибка | группа не соответствует шаблону |
| `E_DUPLICATE_QUESTION` | ошибка | вопрос повторяется в одной группе |
| `W_ANSWER_GAP` | предупреждение | пропуск между заполненными ответами |
| `W_EMPTY_HINT` | предупреждение | пустое пояснение |
| `W_HINT_QUOTE` | предупреждение | подозрительная непарная кавычка в `hint` |
| `W_SERVICE_TAIL` | предупреждение | в вопросе остался хвост «Всего ответов»/«Выбрано» |
| `W_HINT_IN_QUESTION` | предупреждение | нормативная ссылка в тексте вопроса, а не в `hint` |
| `W_LONG_QUESTION` | предупреждение | вопрос длиннее 2000 символов |
| `W_NON_NUMERIC_ID` | предупреждение | `id` не число |
| `I_SHARED_QUESTIONS` | инфо | одинаковые формулировки в разных группах — это нормально |

## Почему не `csv` или pandas

`csv` — отличный низкоуровневый инструмент, но он не проверяет схему и не знает,
что `correct` ссылается на `answerN`. pandas тянет тяжёлые зависимости и тоже
не проверяет предметные правила. `quizcsv` — тонкий слой именно над форматом
банка вопросов: строгий разбор + предметная валидация + удобный CLI.

## Ограничения

- один файл — один банк; слияние нескольких файлов не поддерживается;
- импорт из Word/Excel пока не входит (см. roadmap);
- кодировка — UTF-8; cp1251 нужно перекодировать заранее;
- шаблон групп по умолчанию рассчитан на `ITR/RZA/ELEK`; для других банков используйте `--any-group` или `--group-regex`.

## Roadmap

- [ ] импорт `.xlsx` с выбором листа и сопоставлением колонок;
- [ ] экспорт в Moodle GIFT;
- [ ] готовый GitHub Action для проверки банка в PR;
- [ ] JSON Schema для внешних интеграций;
- [ ] генератор синтетических банков для тестов.

## Разработка

```bash
python -m unittest discover -s tests -t . -v
```

57 тестов, без внешних зависимостей. CI гоняет Python 3.9–3.13.

Структура:

```text
src/quizcsv/
  parser.py     — строгий CSV-парсер с координатами полей
  model.py      — Question, Issue, Report, Stats
  validator.py  — схема и предметные проверки
  cli.py        — команды validate / stats / convert
tests/          — parser, validator, CLI
examples/       — синтетические банки: валидный и сломанный
docs/FORMAT.md  — спецификация формата
```

## Происхождение

Это независимая реализация формата, написанная с нуля. Примеры данных
синтетические. Репозиторий не содержит вопросов, документов, логотипов или
иных материалов работодателя/заказчика.

## Лицензия

MIT. См. [LICENSE](LICENSE).
