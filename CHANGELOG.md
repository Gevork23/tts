# Changelog

Все значимые изменения проекта описываются в этом файле.
Формат основан на [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/),
проект придерживается [Semantic Versioning](https://semver.org/lang/ru/).

## [1.0.0] — 2026-12-18

### Added

- CLI `tts-tool` с подкомандами `synthesize` (`synth`), `concat` и `check`.
- Пакет `tts_tool` с публичным Python API.
- Разбиение текста по предложениям и словам с контролем лимита символов.
- Ретраи синтеза с экспоненциальной задержкой и обработкой `IncompleteAudio` / `NoAudioReceived`.
- Склейка MP3 через `ffmpeg` concat demuxer и бинарный fallback.
- Атомарная запись итогового файла и очистка временных файлов.
- Прогресс-бар `tqdm`, настраиваемые голос, скорость, громкость и тон.
- Тесты (`pytest`), линтер/форматтер (`ruff`), CI для Python 3.10–3.13.
- `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, README и CONTRIBUTING.

### Changed

- Исходные скрипты объединены в единый сопровождаемый пакет с тестами.
