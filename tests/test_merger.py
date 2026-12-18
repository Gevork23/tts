import subprocess
from pathlib import Path

import pytest

from tts_tool import merger
from tts_tool.merger import MergeError, concat_audio


def _make_files(tmp_path: Path) -> list[Path]:
    files = []
    for name, content in [("a.mp3", b"AAA"), ("b.mp3", b"BBB")]:
        path = tmp_path / name
        path.write_bytes(content)
        files.append(path)
    return files


def test_empty_file_list_raises(tmp_path):
    with pytest.raises(ValueError, match="пуст"):
        concat_audio([], tmp_path / "out.mp3")


def test_missing_input_raises(tmp_path):
    with pytest.raises(FileNotFoundError, match="Не найдены"):
        concat_audio([tmp_path / "nope.mp3"], tmp_path / "out.mp3")


def test_output_equal_to_input_raises(tmp_path):
    files = _make_files(tmp_path)
    with pytest.raises(ValueError, match="совпадает"):
        concat_audio(files, files[0])


def test_binary_concat_without_ffmpeg(tmp_path):
    files = _make_files(tmp_path)
    output = tmp_path / "nested" / "out.mp3"

    method = concat_audio(files, output, prefer_ffmpeg=False)

    assert method == "binary"
    assert output.read_bytes() == b"AAABBB"
    assert [p.name for p in output.parent.iterdir()] == ["out.mp3"]


def test_ffmpeg_concat_builds_expected_command(tmp_path, monkeypatch):
    files = _make_files(tmp_path)
    output = tmp_path / "out.mp3"
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        list_path = Path(command[command.index("-i") + 1])
        captured["list_content"] = list_path.read_text(encoding="utf-8")
        captured["list_path"] = list_path
        Path(command[-1]).write_bytes(b"FFMPEG_RESULT")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(merger.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(merger.subprocess, "run", fake_run)

    method = concat_audio(files, output)

    assert method == "ffmpeg"
    assert output.read_bytes() == b"FFMPEG_RESULT"
    command = captured["command"]
    assert command[0] == "ffmpeg"
    assert "-c" in command and command[command.index("-c") + 1] == "copy"
    assert "concat" in command
    assert str(files[0].resolve()) in captured["list_content"]
    assert captured["list_path"].exists() is False
    assert captured["kwargs"]["check"] is False


def test_ffmpeg_escapes_quotes_in_paths(tmp_path, monkeypatch):
    directory = tmp_path / "it's folder"
    directory.mkdir()
    file_path = directory / "a.mp3"
    file_path.write_bytes(b"A")
    output = tmp_path / "out.mp3"
    captured = {}

    def fake_run(command, **kwargs):
        list_path = Path(command[command.index("-i") + 1])
        captured["content"] = list_path.read_text(encoding="utf-8")
        Path(command[-1]).write_bytes(b"OK")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(merger.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(merger.subprocess, "run", fake_run)

    concat_audio([file_path], output)

    assert "'\\''" in captured["content"]


def test_ffmpeg_error_raises_and_cleans_up(tmp_path, monkeypatch):
    files = _make_files(tmp_path)
    output = tmp_path / "out.mp3"
    list_holder = {}

    def fake_run(command, **kwargs):
        list_holder["path"] = Path(command[command.index("-i") + 1])
        return subprocess.CompletedProcess(command, 1, "", "boom")

    monkeypatch.setattr(merger.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(merger.subprocess, "run", fake_run)

    with pytest.raises(MergeError, match="boom"):
        concat_audio(files, output)

    assert not output.exists()
    assert not list_holder["path"].exists()
    assert list(tmp_path.glob(".*tmp*")) == []


def test_ffmpeg_timeout_raises(tmp_path, monkeypatch):
    files = _make_files(tmp_path)

    def fake_run(command, **kwargs):
        raise subprocess.TimeoutExpired(command, 1)

    monkeypatch.setattr(merger.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(merger.subprocess, "run", fake_run)

    with pytest.raises(MergeError, match="не завершился"):
        concat_audio(files, tmp_path / "out.mp3", timeout=1)


def test_missing_ffmpeg_falls_back_to_binary(tmp_path, monkeypatch):
    files = _make_files(tmp_path)
    output = tmp_path / "out.mp3"
    monkeypatch.setattr(merger.shutil, "which", lambda name: None)

    method = concat_audio(files, output)

    assert method == "binary"
    assert output.read_bytes() == b"AAABBB"
