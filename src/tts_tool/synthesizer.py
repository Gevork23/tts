"""Асинхронный синтез речи через Edge TTS с ретраями и прогрессом."""

from __future__ import annotations

import asyncio
import logging
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

import aiohttp
import edge_tts
from edge_tts.exceptions import IncompleteAudio, NoAudioReceived
from tqdm import tqdm

from tts_tool.merger import MergeMethod, concat_audio
from tts_tool.splitter import DEFAULT_MAX_CHARS, split_text

logger = logging.getLogger(__name__)

DEFAULT_VOICE = "ru-RU-DmitryNeural"
_RETRYABLE_ERRORS = (
    IncompleteAudio,
    NoAudioReceived,
    aiohttp.ClientError,
    asyncio.TimeoutError,
    OSError,
)


class SynthesisError(RuntimeError):
    """Не удалось синтезировать один из фрагментов."""


@dataclass(frozen=True, slots=True)
class SynthesisConfig:
    """Параметры синтеза и склейки."""

    voice: str = DEFAULT_VOICE
    rate: str = "+0%"
    volume: str = "+0%"
    pitch: str = "+0Hz"
    max_chars: int = DEFAULT_MAX_CHARS
    attempts: int = 5
    backoff: float = 1.0
    edge_max_retries: int = 4
    edge_retry_delay: float = 2.0
    connect_timeout: int = 30
    receive_timeout: int = 120
    chunk_delay: float = 3.0
    prefer_ffmpeg: bool = True
    keep_chunks: bool = False
    show_progress: bool = True

    def __post_init__(self) -> None:
        if self.max_chars < 1:
            raise ValueError("max_chars должен быть положительным")
        if self.attempts < 1:
            raise ValueError("attempts должен быть положительным")
        if self.backoff < 0 or self.chunk_delay < 0:
            raise ValueError("Задержки не могут быть отрицательными")


@dataclass(frozen=True, slots=True)
class SynthesisResult:
    """Результат синтеза."""

    output: Path
    chunks: int
    size_bytes: int
    merge_method: MergeMethod


async def synthesize_chunk(
    text: str,
    output_path: Path,
    config: SynthesisConfig,
) -> None:
    """Синтезирует один фрагмент с повторными попытками.

    Каждая попытка создаёт новый ``Communicate``. При ошибке частичный файл
    удаляется, затем выполняется экспоненциальная задержка.
    """
    last_error: Exception | None = None

    for attempt in range(1, config.attempts + 1):
        communicate = edge_tts.Communicate(
            text,
            config.voice,
            rate=config.rate,
            volume=config.volume,
            pitch=config.pitch,
            connect_timeout=config.connect_timeout,
            receive_timeout=config.receive_timeout,
            max_retries=config.edge_max_retries,
            retry_delay=config.edge_retry_delay,
        )
        try:
            output_path.unlink(missing_ok=True)
            await communicate.save(str(output_path))
            if not output_path.is_file() or output_path.stat().st_size == 0:
                raise IncompleteAudio("Получен пустой аудиофайл")
            return
        except _RETRYABLE_ERRORS as exc:
            last_error = exc
            output_path.unlink(missing_ok=True)
            if attempt == config.attempts:
                break
            wait = config.backoff * (2 ** (attempt - 1))
            logger.warning(
                "Попытка %d/%d не удалась (%s). Повтор через %.1f с",
                attempt,
                config.attempts,
                exc,
                wait,
            )
            if wait:
                await asyncio.sleep(wait)

    raise SynthesisError(
        f"Фрагмент не синтезирован после {config.attempts} попыток: {last_error}"
    ) from last_error


async def synthesize(
    text: str,
    output: Path,
    config: SynthesisConfig | None = None,
) -> SynthesisResult:
    """Синтезирует ``text`` в MP3-файл ``output``.

    Текст разбивается на фрагменты, каждый синтезируется с ретраями во
    временный каталог, после чего фрагменты склеиваются. При ошибке частичный
    итоговый файл не остаётся.
    """
    config = config or SynthesisConfig()
    output = Path(output).expanduser()

    chunks = split_text(text, max_chars=config.max_chars)
    if not chunks:
        raise ValueError("Текст пуст — нечего озвучивать")

    output.parent.mkdir(parents=True, exist_ok=True)
    if config.keep_chunks:
        chunk_dir = output.parent / f"{output.stem}_chunks"
        if chunk_dir.exists():
            shutil.rmtree(chunk_dir)
        chunk_dir.mkdir(parents=True)
        temp_ctx = None
    else:
        temp_ctx = tempfile.TemporaryDirectory(prefix="tts_chunks_")
        chunk_dir = Path(temp_ctx.name)

    chunk_paths: list[Path] = []
    total_bytes = 0

    try:
        logger.info(
            "Текст разбит на %d фрагмент(ов), лимит %d символов",
            len(chunks),
            config.max_chars,
        )
        with tqdm(
            total=len(chunks),
            desc="Генерация",
            unit="фрагм.",
            disable=not config.show_progress,
            dynamic_ncols=True,
            bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}] {postfix}",
        ) as progress:
            for index, chunk in enumerate(chunks, start=1):
                chunk_path = chunk_dir / f"part_{index:03d}.mp3"
                try:
                    await synthesize_chunk(chunk, chunk_path, config)
                except SynthesisError:
                    logger.error("Синтез прерван на фрагменте %d из %d", index, len(chunks))
                    raise
                chunk_paths.append(chunk_path)
                total_bytes += chunk_path.stat().st_size
                progress.set_postfix(size=f"{total_bytes / 1024:.1f} КБ", refresh=False)
                progress.update(1)
                if index < len(chunks) and config.chunk_delay:
                    await asyncio.sleep(config.chunk_delay)

        merge_method = await asyncio.to_thread(
            concat_audio,
            chunk_paths,
            output,
            prefer_ffmpeg=config.prefer_ffmpeg,
        )
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()

    return SynthesisResult(
        output=output,
        chunks=len(chunks),
        size_bytes=output.stat().st_size,
        merge_method=merge_method,
    )
