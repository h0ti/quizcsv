# Публикация `quizcsv` как private

Репозиторий уже инициализирован и закоммичен локально. Осталось создать
приватный репозиторий на GitHub и запушить.

## 1. Авторизация

```powershell
gh auth login
```

Выберите:

- GitHub.com;
- HTTPS;
- Login with a web browser (или токен с правами `repo`).

Проверка:

```powershell
gh auth status
```

## 2. Проверка перед публикацией

```powershell
cd C:\Users\Admin\Desktop\project\_deliverables\quizcsv
git status
git log --oneline
python -m unittest discover -s tests -t . -q
```

Убедитесь, что в репозитории нет:

- реальных вопросов и пояснений;
- названий подразделений и ФИО;
- паролей, токенов, `settings.ini`, `tb_trainer.db`;
- скриншотов с данными заказчика.

## 3. Создание private-репозитория

```powershell
gh repo create h0ti/quizcsv --private --source=. --remote=origin --push
```

Если `origin` уже существует:

```powershell
git remote set-url origin https://github.com/h0ti/quizcsv.git
git push -u origin main
```

Проверка:

```powershell
gh repo view h0ti/quizcsv --json visibility,url,defaultBranchRef
```

Ожидаемо: `"visibility": "PRIVATE"`.

## 4. Если `gh` не работает

1. GitHub → **New repository**.
2. Name: `quizcsv`.
3. Visibility: **Private**.
4. Не добавляйте README, `.gitignore` и license — они уже есть.
5. Выполните:

```powershell
git remote add origin https://github.com/h0ti/quizcsv.git
git push -u origin main
```

## 5. Настройки репозитория

```powershell
gh repo edit h0ti/quizcsv --description "Strict parser and validator for semicolon-separated quiz question banks" --add-topic csv --add-topic quiz --add-topic validation --add-topic cli --add-topic education --add-topic python
gh repo edit h0ti/quizcsv --enable-issues --enable-wiki=false
```

## 6. Что проверить в private

- README читается без знания контекста;
- `quizcsv validate examples/sample_bank.csv` завершается с кодом `0`;
- `quizcsv validate examples/broken_bank.csv` показывает ошибки;
- CI зелёный (после первого push);
- нет секретов и данных заказчика.

## 7. Публикация после проверки

```powershell
gh repo edit h0ti/quizcsv --visibility public --accept-visibility-change-consequences
```

После этого:

- добавьте ссылку в резюме и на сайт;
- создайте релиз `v0.1.0`;
- закрепите репозиторий в профиле.

## 8. Юридическая оговорка

Приватный репозиторий — это не «сейф»: это внешний сервис. Не загружайте туда
конфиденциальные данные заказчика, даже в private. В `quizcsv` должны быть
только ваш независимый код и синтетические примеры.

Если парсер писался по трудовому договору, перед публикацией (даже private)
уточните права на код у работодателя. Для независимой реализации, которая
лежит в этой папке, такого риска нет.
