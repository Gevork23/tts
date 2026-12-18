"""Командная строка ``tts-tool``."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from tts_tool import __version__
from tts_tool.checker import TEST_TEXT, check_tts
from tts_tool.merger import MergeError, concat_audio
from tts_tool.splitter import DEFAULT_MAX_CHARS
from tts_tool.synthesizer import (
    DEFAULT_VOICE,
    SynthesisConfig,
    SynthesisError,
    synthesize,
)

logger = logging.getLogger(__name__)


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"ожидается целое число, получено: {value!r}") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("значение должно быть больше 0")
    return number


def _non_negative_float(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"ожидается число, получено: {value!r}") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("значение не может быть отрицательным")
    return number


def build_parser() -> argparse.ArgumentParser:
    """Создаёт парсер аргументов CLI."""
    parser = argparse.ArgumentParser(
        prog="tts-tool",
        description="Синтез русскоязычной речи через Edge TTS с разбиением текста и склейкой MP3.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="подробный вывод отладки",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    synth = subparsers.add_parser(
        "synthesize",
        aliases=["synth"],
        parents=[common],
        help="озвучить текст из файла",
    )
    synth.add_argument(
        "input",
        nargs="?",
        default="input.txt",
        help="файл с текстом в UTF-8 (по умолчанию: input.txt)",
    )
    synth.add_argument(
        "-o",
        "--output",
        default="output.mp3",
        help="итоговый MP3-файл (по умолчанию: output.mp3)",
    )
    synth.add_argument(
        "--voice", default=DEFAULT_VOICE, help=f"голос Edge TTS (по умолчанию: {DEFAULT_VOICE})"
    )
    synth.add_argument("--rate", default="+0%", help="скорость речи, например +10%% или -10%%")
    synth.add_argument("--volume", default="+0%", help="громкость, например +20%%")
    synth.add_argument("--pitch", default="+0Hz", help="тон, например +5Hz или -5Hz")
    synth.add_argument(
        "--max-chars",
        type=_positive_int,
        default=DEFAULT_MAX_CHARS,
        help=f"лимит символов на фрагмент (по умолчанию: {DEFAULT_MAX_CHARS})",
    )
    synth.add_argument(
        "--attempts",
        type=_positive_int,
        default=5,
        help="число попыток синтеза на фрагмент (по умолчанию: 5)",
    )
    synth.add_argument(
        "--chunk-delay",
        type=_non_negative_float,
        default=3.0,
        help="пауза между фрагментами в секундах (по умолчанию: 3)",
    )
    synth.add_argument(
        "--keep-chunks",
        action="store_true",
        help="сохранить промежуточные фрагменты в <output>_chunks/",
    )
    synth.add_argument(
        "--no-ffmpeg",
        action="store_true",
        help="всегда использовать бинарную склейку вместо ffmpeg",
    )
    synth.set_defaults(func=_cmd_synthesize)

    concat = subparsers.add_parser(
        "concat",
        parents=[common],
        help="склеить готовые MP3-файлы",
    )
    concat.add_argument("files", nargs="+", help="входные MP3-файлы в нужном порядке")
    concat.add_argument(
        "-o",
        "--output",
        default="output.mp3",
        help="итоговый MP3-файл (по умолчанию: output.mp3)",
    )
    concat.add_argument(
        "--no-ffmpeg",
        action="store_true",
        help="использовать бинарную склейку вместо ffmpeg",
    )
    concat.set_defaults(func=_cmd_concat)

    check = subparsers.add_parser(
        "check",
        parents=[common],
        help="проверить доступность Edge TTS",
    )
    check.add_argument(
        "--voice", default=DEFAULT_VOICE, help=f"голос для проверки (по умолчанию: {DEFAULT_VOICE})"
    )
    check.add_argument("--text", default=TEST_TEXT, help="тестовая фраза")
    check.set_defaults(func=_cmd_check)

    return parser


def _configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )


def _cmd_synthesize(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"Ошибка: файл {input_path} не найден", file=sys.stderr)
        return 1

    text = input_path.read_text(encoding="utf-8").strip()
    if not text:
        print(f"Ошибка: файл {input_path} пуст", file=sys.stderr)
        return 1

    config = SynthesisConfig(
        voice=args.voice,
        rate=args.rate,
        volume=args.volume,
        pitch=args.pitch,
        max_chars=args.max_chars,
        attempts=args.attempts,
        chunk_delay=args.chunk_delay,
        prefer_ffmpeg=not args.no_ffmpeg,
        keep_chunks=args.keep_chunks,
    )
    result = asyncio.run(synthesize(text, Path(args.output), config))
    print(
        f"✅ Готово: {result.output} "
        f"({result.size_bytes / 1024:.1f} КБ, фрагментов: {result.chunks}, "
        f"склейка: {result.merge_method})"
    )
    return 0


def _cmd_concat(args: argparse.Namespace) -> int:
    files = [Path(item) for item in args.files]
    method = concat_audio(files, Path(args.output), prefer_ffmpeg=not args.no_ffmpeg)
    size_kb = Path(args.output).stat().st_size / 1024
    print(f"✅ Готово: {args.output} ({size_kb:.1f} КБ, склейка: {method})")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    result = asyncio.run(check_tts(voice=args.voice, text=args.text))
    if result.available:
        print(f"✅ {result.message}")
        return 0
    print(f"❌ {result.message}", file=sys.stderr)
    print(
        "Рекомендации: проверьте интернет, попробуйте прокси/другой голос или альтернативный TTS.",
        file=sys.stderr,
    )
    return 1


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа CLI. Возвращает код выхода процесса."""
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args.verbose)

    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nОперация прервана пользователем.", file=sys.stderr)
        return 130
    except (FileNotFoundError, ValueError, SynthesisError, MergeError, OSError) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
