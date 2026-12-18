# Как внести вклад в проект

Спасибо, что хотите помочь проекту! Ниже — короткие и понятные правила.

## Окружение разработки

```bash
git clone https://github.com/Gevork23/tts.git
cd tts
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m pip install -e . --no-deps
```

## Перед отправкой изменений

```bash
ruff check .
ruff format --check .
pytest --cov=tts_tool --cov-report=term-missing
```

Все проверки должны проходить без ошибок. Для автоформатирования:

```bash
ruff format .
ruff check --fix .
```

## Требования к изменениям

- Пишите тесты на новую логику и исправленные баги.
- Не добавляйте сетевые вызовы в тесты — мокайте `edge_tts.Communicate` и `subprocess.run`.
- Соблюдайте стиль кода и типизацию (Python 3.10+).
- Обновляйте `README.md` и `CHANGELOG.md`, если меняете поведение CLI или API.
- Один pull request — одно логическое изменение или фича.

## Сообщения о багах

Создайте issue и приложите:

1. Версию Python и ОС.
2. Версию `tts-tool` / `edge-tts`.
3. Команду, которую запускали, и полный вывод ошибки.
4. Фрагмент текста, на котором воспроизводится проблема (если это возможно).

## Лицензия

Отправляя pull request, вы соглашаетесь, что ваш вклад распространяется на условиях лицензии [Unlicense](LICENSE).
