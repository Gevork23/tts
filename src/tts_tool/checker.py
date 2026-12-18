"""Проверка доступности сервиса Edge TTS."""

from __future__ import annotations

import logging
import tempfile
from dataclasses import dataclass
from pathlib import Path

import edge_tts
from edge_tts.exceptions import IncompleteAudio, NoAudioReceived

from tts_tool.synthesizer import DEFAULT_VOICE

logger = logging.getLogger(__name__)

TEST_TEXT = "Проверка связи."


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Результат проверки доступности сервиса."""

    available: bool
    message: str


async def check_tts(
    voice: str = DEFAULT_VOICE,
    text: str = TEST_TEXT,
) -> CheckResult:
    """Проверяет, что Edge TTS доступен и возвращает аудио.

    Тестовый файл создаётся во временном каталоге и удаляется автоматически.
    """
    with tempfile.TemporaryDirectory(prefix="tts_check_") as tmp_dir:
        output = Path(tmp_dir) / "check.mp3"
        try:
            communicate = edge_tts.Communicate(
                text,
                voice,
                max_retries=2,
                retry_delay=1.0,
                connect_timeout=15,
                receive_timeout=60,
            )
            await communicate.save(str(output))
            if not output.is_file() or output.stat().st_size == 0:
                return CheckResult(False, "Сервис вернул пустой аудиофайл")
            return CheckResult(True, "Сервис доступен, синтез речи работает")
        except NoAudioReceived as exc:
            logger.debug("NoAudioReceived: %s", exc)
            return CheckResult(
                False,
                "Сервис недоступен: аудио не получено "
                "(вероятны сетевые ограничения или блокировка IP)",
            )
        except IncompleteAudio as exc:
            logger.debug("IncompleteAudio: %s", exc)
            return CheckResult(False, f"Сервис вернул неполное аудио: {exc}")
        except Exception as exc:  # noqa: BLE001 - диагностика должна вернуть результат
            logger.debug("Непредвиденная ошибка проверки", exc_info=True)
            return CheckResult(False, f"Непредвиденная ошибка: {exc}")
