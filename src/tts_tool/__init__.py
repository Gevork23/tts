"""Инструмент синтеза речи с разбиением текста и склейкой аудио."""

__version__ = "1.0.0"

from tts_tool.checker import CheckResult, check_tts
from tts_tool.merger import MergeMethod, concat_audio
from tts_tool.splitter import DEFAULT_MAX_CHARS, split_text
from tts_tool.synthesizer import (
    SynthesisConfig,
    SynthesisError,
    SynthesisResult,
    synthesize,
    synthesize_chunk,
)

__all__ = [
    "DEFAULT_MAX_CHARS",
    "CheckResult",
    "MergeMethod",
    "SynthesisConfig",
    "SynthesisError",
    "SynthesisResult",
    "check_tts",
    "concat_audio",
    "split_text",
    "synthesize",
    "synthesize_chunk",
]
