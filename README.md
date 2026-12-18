# tts-tool

[![CI](https://github.com/Gevork23/tts/actions/workflows/ci.yml/badge.svg)](https://github.com/Gevork23/tts/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)](https://www.python.org/)
[![License: Unlicense](https://img.shields.io/badge/license-Unlicense-green)](LICENSE)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![Tests](https://img.shields.io/badge/tests-pytest-informational)](tests/)

**tts-tool** — удобный CLI и Python-библиотека для синтеза русскоязычной речи через
[Edge TTS](https://github.com/rany2/edge-tts): длинный текст автоматически делится на
фрагменты, синтезируется с ретраями и склеивается в один MP3-файл.

Проект вырос из трёх учебных скриптов в аккуратный инструмент с тестами, линтером, CI и
понятным API — подходит для озвучки статей, видео, подкастов, уведомлений и прототипов.

---

## Возможности

- 🗣 **Русские голоса Edge TTS** — по умолчанию `ru-RU-DmitryNeural`, любой другой голос задаётся флагом.
- ✂️ **Умное разбиение текста** — сохраняет границы предложений, длинные предложения делит по словам.
- 🔁 **Надёжный синтез** — повторные попытки с экспоненциальной задержкой при `IncompleteAudio` / `NoAudioReceived` и сетевых сбоях.
- 🎧 **Корректная склейка** — через `ffmpeg` concat demuxer без перекодирования; безопасный fallback, если `ffmpeg` не установлен.
- 🧹 **Никаких «полуфабрикатов»** — атомарная запись результата, автоочистка временных файлов и фрагментов.
- ⚙️ **Гибкая настройка** — голос, скорость, громкость, тон, лимит символов, число попыток, пауза между фрагментами.
- 🧪 **Качество кода** — unit-тесты без сети, `pytest`, `ruff`, GitHub Actions CI для Python 3.10–3.13.
- 📦 **Два способа использования** — CLI `tts-tool` и импорт пакета `tts_tool` в Python-коде.

---

## Как это работает

```mermaid
flowchart LR
    A[input.txt] --> B[splitter<br/>делит текст на фрагменты]
    B --> C[synthesizer<br/>Edge TTS + ретраи]
    C --> D[chunks/*.mp3]
    D --> E[merger<br/>ffmpeg concat / binary fallback]
    E --> F[output.mp3]
```

1. Текст нормализуется и разбивается на фрагменты (по умолчанию до 650 символов).
2. Каждый фрагмент асинхронно синтезируется в MP3; при ошибке выполняется до 5 попыток.
3. Фрагменты склеиваются в итоговый файл. При сбое итоговый файл не создаётся частично.

---

## Требования

- Python **3.10+**
- Доступ в интернет (Edge TTS — облачный сервис)
- [`ffmpeg`](https://ffmpeg.org/) — **рекомендуется** для точной склейки (без него используется бинарная конкатенация)

Установка ffmpeg:

```bash
# Ubuntu / Debian
sudo apt-get install -y ffmpeg

# macOS
brew install ffmpeg

# Windows
winget install Gyan.FFmpeg
```

---

## Установка

```bash
git clone https://github.com/Gevork23/tts.git
cd tts

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

python -m pip install -r requirements.txt
python -m pip install -e .
```

Или установка напрямую из репозитория:

```bash
pip install "git+https://github.com/Gevork23/tts.git"
```

Для разработки:

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -e . --no-deps
```

---

## Быстрый старт

```bash
# 1. Проверить доступность Edge TTS
tts-tool check

# 2. Озвучить текст из input.txt в output.mp3
tts-tool synthesize input.txt -o output.mp3
```

Также можно запускать как модуль:

```bash
python -m tts_tool synth input.txt -o output.mp3
```

Пример вывода:

```text
INFO: Текст разбит на 2 фрагмент(ов), лимит 650 символов
Генерация: 100%|██████████| 2/2 [00:12<00:00,  6.10s/фрагм., size=312.4 КБ]
✅ Готово: output.mp3 (312.4 КБ, фрагментов: 2, склейка: ffmpeg)
```

---

## Команды CLI

### `synthesize` (синоним `synth`)

```bash
tts-tool synth [INPUT] [-o OUTPUT] [ОПЦИИ]
```

| Опция | По умолчанию | Описание |
|---|---|---|
| `INPUT` | `input.txt` | Файл с текстом в UTF-8 |
| `-o, --output` | `output.mp3` | Итоговый MP3-файл |
| `--voice` | `ru-RU-DmitryNeural` | Голос Edge TTS |
| `--rate` | `+0%` | Скорость речи (`+10%`, `-10%`) |
| `--volume` | `+0%` | Громкость (`+20%`, `-20%`) |
| `--pitch` | `+0Hz` | Тон (`+5Hz`, `-5Hz`) |
| `--max-chars` | `650` | Максимум символов в одном фрагменте |
| `--attempts` | `5` | Попыток синтеза на фрагмент |
| `--chunk-delay` | `3.0` | Пауза между фрагментами (сек) |
| `--keep-chunks` | выкл. | Сохранить фрагменты в `<output>_chunks/` |
| `--no-ffmpeg` | выкл. | Принудительно бинарная склейка |
| `-v, --verbose` | выкл. | Подробное логирование |

Примеры:

```bash
# Другой голос и ускоренная речь
tts-tool synth input.txt -o article.mp3 --voice ru-RU-SvetlanaNeural --rate +10%

# Короткие фрагменты (полезно при нестабильной сети)
tts-tool synth input.txt --max-chars 300 --chunk-delay 5

# Сохранить промежуточные фрагменты для отладки
tts-tool synth input.txt --keep-chunks
```

Список доступных голосов можно получить командой:

```bash
edge-tts --list-voices | grep ru-RU
```

### `concat`

Склеивает уже готовые MP3-файлы в нужном порядке:

```bash
tts-tool concat part_001.mp3 part_002.mp3 part_003.mp3 -o result.mp3
```

### `check`

Проверяет доступность сервиса Edge TTS и возвращает код выхода `0` (доступен) или `1` (недоступен):

```bash
tts-tool check
tts-tool check --voice ru-RU-SvetlanaNeural
```

---

## Использование как библиотеки

```python
import asyncio
from pathlib import Path

from tts_tool import SynthesisConfig, synthesize


async def main() -> None:
    result = await synthesize(
        "Привет! Это синтез речи из Python-кода.",
        Path("hello.mp3"),
        SynthesisConfig(
            voice="ru-RU-SvetlanaNeural",
            rate="+5%",
            max_chars=500,
            prefer_ffmpeg=True,
        ),
    )
    print(result.output, result.chunks, result.merge_method)


asyncio.run(main())
```

Отдельные компоненты тоже доступны напрямую:

```python
from pathlib import Path

from tts_tool import concat_audio, split_text

chunks = split_text("Первое предложение. Второе предложение.", max_chars=30)
method = concat_audio([Path("a.mp3"), Path("b.mp3")], Path("out.mp3"))
```

Публичный API:

- `split_text(text, max_chars=650) -> list[str]`
- `synthesize(text, output, config=None) -> SynthesisResult`
- `synthesize_chunk(text, output_path, config) -> None`
- `concat_audio(files, output, prefer_ffmpeg=True) -> "ffmpeg" | "binary"`
- `check_tts(voice, text) -> CheckResult`
- `SynthesisConfig`, `SynthesisResult`, `CheckResult`

---

## Структура проекта

```text
tts/
├── src/tts_tool/
│   ├── __init__.py       # публичный API и версия
│   ├── __main__.py       # запуск через python -m tts_tool
│   ├── cli.py            # argparse-интерфейс tts-tool
│   ├── splitter.py       # разбиение текста на фрагменты
│   ├── synthesizer.py    # асинхронный синтез и ретраи
│   ├── merger.py         # склейка ffmpeg / binary fallback
│   ├── checker.py        # проверка доступности Edge TTS
│   └── py.typed          # маркер типизации (PEP 561)
├── tests/                # unit-тесты (без сетевых вызовов)
├── .github/workflows/    # CI: lint + format + tests
├── input.txt             # пример текста
├── pyproject.toml        # метаданные пакета и настройки инструментов
├── requirements.txt      # runtime-зависимости
├── requirements-dev.txt  # зависимости для разработки
├── Makefile              # короткие команды install/dev/lint/test
├── CONTRIBUTING.md
├── CHANGELOG.md
└── LICENSE
```

---

## Разработка и тесты

```bash
# Установить dev-зависимости
python -m pip install -r requirements-dev.txt
python -m pip install -e . --no-deps

# Проверки
ruff check .
ruff format --check .
pytest --cov=tts_tool --cov-report=term-missing

# Или через Makefile
make check
```

Тесты полностью изолированы от сети: `edge_tts.Communicate` и `subprocess.run` мокаются,
поэтому CI работает быстро и стабильно.

---

## Надёжность и особенности

- **Ретраи**: внешние попытки (`--attempts`) с задержкой 1, 2, 4, 8… секунд плюс внутренние
  ретраи `edge-tts`. Повторяются `IncompleteAudio`, `NoAudioReceived`, таймауты и сетевые ошибки.
- **Атомарность**: результат пишется во временный файл и подменяет итоговый только после успеха.
- **Безопасные пути**: список для `ffmpeg concat` создаётся во временном файле и удаляется в `finally`;
  одинарные кавычки в путях экранируются.
- **Fallback без ffmpeg**: бинарная склейка подходит для однотипных CBR-MP3 от Edge TTS, но в
  некоторых плеерах длительность может отображаться неточно — для продакшена лучше установить ffmpeg.
- **Пустой текст и ошибки ввода** обрабатываются с понятным сообщением и ненулевым кодом выхода.

---

## Ограничения

- Edge TTS — неофициальный клиент к облачному сервису Microsoft. Сервис может менять поведение
  или ограничивать доступ по IP; для стабильной работы используйте прокси или альтернативный TTS.
- Для синтеза нужен интернет — офлайн-режима нет.
- Произношение аббревиатур и специфических терминов зависит от голоса; при необходимости
  используйте фонетическую запись или SSML-совместимые варианты написания.
- Проект не публикуется в PyPI — установка выполняется из репозитория.

---

## Частые проблемы

| Проблема | Что делать |
|---|---|
| `NoAudioReceived` / сервис недоступен | Проверить интернет, запустить `tts-tool check`, сменить голос или использовать прокси/VPN |
| `ffmpeg не найден` | Установить ffmpeg (см. выше) или согласиться на бинарную склейку |
| Длительность MP3 «прыгает» | Пересклеить с установленным ffmpeg |
| Странное произношение слова | Попробовать другой голос или изменить написание (например, разбить аббревиатуру дефисами) |
| Ошибка `Текст пуст` | Проверить, что файл `input.txt` не пустой и сохранён в UTF-8 |

---

## Планы развития

- [ ] Пакетная озвучка нескольких файлов
- [ ] Поддержка субтитров (SRT/VTT) из WordBoundary-событий Edge TTS
- [ ] Публикация в PyPI и Docker-образ
- [ ] Опциональная конкурентная генерация фрагментов с ограничением rate limit
- [ ] Поддержка прокси из CLI

Идеи и pull request'ы приветствуются — см. [CONTRIBUTING.md](CONTRIBUTING.md).

---

## Лицензия

Проект распространяется по лицензии [Unlicense](LICENSE) — используйте свободно, в том числе
в коммерческих целях.

## Автор

**Gevork23** — [GitHub](https://github.com/Gevork23)
