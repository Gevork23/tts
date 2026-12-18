import pytest

from tts_tool import cli
from tts_tool.checker import CheckResult
from tts_tool.synthesizer import SynthesisResult


def test_no_command_exits_with_error(capsys):
    with pytest.raises(SystemExit) as exc_info:
        cli.main([])
    assert exc_info.value.code == 2


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--version"])
    assert exc_info.value.code == 0
    assert "tts-tool" in capsys.readouterr().out


def test_synthesize_missing_file(tmp_path, capsys):
    code = cli.main(["synthesize", str(tmp_path / "missing.txt")])

    assert code == 1
    assert "не найден" in capsys.readouterr().err


def test_synthesize_empty_file(tmp_path, capsys):
    text_file = tmp_path / "empty.txt"
    text_file.write_text("   \n", encoding="utf-8")

    code = cli.main(["synthesize", str(text_file)])

    assert code == 1
    assert "пуст" in capsys.readouterr().err


def test_synthesize_passes_options(tmp_path, monkeypatch, capsys):
    text_file = tmp_path / "input.txt"
    text_file.write_text("Привет мир", encoding="utf-8")
    output = tmp_path / "audio.mp3"
    captured = {}

    async def fake_synthesize(text, out, config):
        captured["text"] = text
        captured["output"] = out
        captured["config"] = config
        return SynthesisResult(output=out, chunks=1, size_bytes=2048, merge_method="ffmpeg")

    monkeypatch.setattr(cli, "synthesize", fake_synthesize)

    code = cli.main(
        [
            "synthesize",
            str(text_file),
            "-o",
            str(output),
            "--voice",
            "ru-RU-SvetlanaNeural",
            "--max-chars",
            "100",
            "--attempts",
            "2",
            "--chunk-delay",
            "0",
            "--no-ffmpeg",
            "--keep-chunks",
        ]
    )

    assert code == 0
    config = captured["config"]
    assert captured["text"] == "Привет мир"
    assert captured["output"] == output
    assert config.voice == "ru-RU-SvetlanaNeural"
    assert config.max_chars == 100
    assert config.attempts == 2
    assert config.chunk_delay == 0
    assert config.prefer_ffmpeg is False
    assert config.keep_chunks is True
    assert "✅" in capsys.readouterr().out


def test_synthesize_invalid_numeric_args_exits():
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["synth", "input.txt", "--max-chars", "0"])
    assert exc_info.value.code == 2


def test_synthesize_error_is_reported(tmp_path, monkeypatch, capsys):
    text_file = tmp_path / "input.txt"
    text_file.write_text("Текст", encoding="utf-8")

    async def failing_synthesize(text, out, config):
        raise cli.SynthesisError("boom")

    monkeypatch.setattr(cli, "synthesize", failing_synthesize)

    code = cli.main(["synth", str(text_file)])

    assert code == 1
    assert "boom" in capsys.readouterr().err


def test_concat_command_with_binary_fallback(tmp_path, capsys):
    first = tmp_path / "a.mp3"
    second = tmp_path / "b.mp3"
    output = tmp_path / "out.mp3"
    first.write_bytes(b"A")
    second.write_bytes(b"B")

    code = cli.main(["concat", str(first), str(second), "-o", str(output), "--no-ffmpeg"])

    assert code == 0
    assert output.read_bytes() == b"AB"
    assert "binary" in capsys.readouterr().out


def test_concat_missing_file(tmp_path, capsys):
    code = cli.main(["concat", str(tmp_path / "missing.mp3")])

    assert code == 1
    assert "Не найдены" in capsys.readouterr().err


def test_check_command_success(monkeypatch, capsys):
    async def fake_check(voice, text):
        return CheckResult(available=True, message="Сервис доступен")

    monkeypatch.setattr(cli, "check_tts", fake_check)

    code = cli.main(["check"])

    assert code == 0
    assert "Сервис доступен" in capsys.readouterr().out


def test_check_command_failure(monkeypatch, capsys):
    async def fake_check(voice, text):
        return CheckResult(available=False, message="Нет связи")

    monkeypatch.setattr(cli, "check_tts", fake_check)

    code = cli.main(["check"])

    assert code == 1
    assert "Нет связи" in capsys.readouterr().err


def test_build_parser_defaults():
    args = cli.build_parser().parse_args(["synth"])
    assert args.input == "input.txt"
    assert args.output == "output.mp3"
    assert args.func is cli._cmd_synthesize
