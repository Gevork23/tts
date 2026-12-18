"""Склейка MP3-файлов через ffmpeg или бинарную конкатенацию."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

logger = logging.getLogger(__name__)

MergeMethod = Literal["ffmpeg", "binary"]


class MergeError(RuntimeError):
    """Ошибка объединения аудиофайлов."""


def _validate_inputs(files: Sequence[Path], output: Path) -> list[Path]:
    if not files:
        raise ValueError("Список входных файлов пуст")

    paths = [Path(item).expanduser() for item in files]
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Не найдены входные файлы: {', '.join(missing)}")

    resolved_output = output.expanduser().resolve()
    for path in paths:
        if path.resolve() == resolved_output:
            raise ValueError(f"Выходной файл совпадает с входным: {path}")

    return paths


def _temp_output_path(output: Path) -> Path:
    """Временный файл рядом с итоговым (с тем же расширением для ffmpeg)."""
    return output.with_name(f".{output.stem}.{uuid.uuid4().hex}.tmp{output.suffix}")


def _escape_concat_path(path: Path) -> str:
    """Экранирует путь для concat-демуксера ffmpeg."""
    return str(path.resolve()).replace("'", "'\\''")


def _concat_with_ffmpeg(
    files: list[Path],
    output: Path,
    *,
    ffmpeg_bin: str,
    timeout: float,
) -> None:
    """Склеивает файлы через ffmpeg concat demuxer без перекодирования."""
    list_path: Path | None = None
    tmp_output = _temp_output_path(output)
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            suffix=".txt",
            prefix="tts_concat_",
            delete=False,
        ) as list_file:
            list_path = Path(list_file.name)
            for path in files:
                list_file.write(f"file '{_escape_concat_path(path)}'\n")

        command = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_path),
            "-c",
            "copy",
            str(tmp_output),
        ]
        logger.debug("Запуск ffmpeg: %s", " ".join(command))
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise MergeError(f"ffmpeg не завершился за {timeout:g} с") from exc

        if result.returncode != 0:
            stderr = result.stderr.strip() or "без описания"
            raise MergeError(f"ffmpeg завершился с кодом {result.returncode}: {stderr}")

        os.replace(tmp_output, output)
    finally:
        if list_path is not None:
            list_path.unlink(missing_ok=True)
        tmp_output.unlink(missing_ok=True)


def _concat_binary(files: list[Path], output: Path) -> None:
    """Fallback: побайтовое объединение MP3-файлов."""
    tmp_output = _temp_output_path(output)
    try:
        with tmp_output.open("wb") as out_file:
            for path in files:
                with path.open("rb") as in_file:
                    shutil.copyfileobj(in_file, out_file)
        os.replace(tmp_output, output)
    finally:
        tmp_output.unlink(missing_ok=True)


def concat_audio(
    files: Sequence[Path],
    output: Path,
    *,
    prefer_ffmpeg: bool = True,
    ffmpeg_bin: str = "ffmpeg",
    timeout: float = 300.0,
) -> MergeMethod:
    """Склеивает аудиофайлы в ``output``.

    Если доступен ffmpeg и ``prefer_ffmpeg=True``, используется concat demuxer
    без перекодирования. Иначе выполняется бинарное объединение — оно подходит
    для однотипных CBR-MP3, но длительность в некоторых плеерах может
    отображаться неточно.

    Args:
        files: Входные файлы в нужном порядке.
        output: Итоговый файл.
        prefer_ffmpeg: Пытаться ли использовать ffmpeg.
        ffmpeg_bin: Имя или путь к исполняемому файлу ffmpeg.
        timeout: Таймаут работы ffmpeg в секундах.

    Returns:
        Способ склейки: ``"ffmpeg"`` или ``"binary"``.
    """
    paths = _validate_inputs(files, output)
    output = output.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)

    if prefer_ffmpeg and shutil.which(ffmpeg_bin):
        _concat_with_ffmpeg(paths, output, ffmpeg_bin=ffmpeg_bin, timeout=timeout)
        return "ffmpeg"

    if prefer_ffmpeg:
        logger.warning(
            "ffmpeg не найден — используется бинарная склейка. "
            "Для корректной работы установите ffmpeg."
        )
    _concat_binary(paths, output)
    return "binary"
