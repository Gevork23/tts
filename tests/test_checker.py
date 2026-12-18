import asyncio
from pathlib import Path

import edge_tts
from edge_tts.exceptions import IncompleteAudio, NoAudioReceived

from tts_tool import checker
from tts_tool.checker import check_tts


class _FakeCommunicate:
    def __init__(self, text, voice, **kwargs):
        self.text = text
        self.voice = voice
        self.kwargs = kwargs

    async def save(self, output_path: str) -> None:
        Path(output_path).write_bytes(b"ID3FAKEAUDIO")


def test_check_success(monkeypatch):
    captured = {}

    def factory(text, voice, **kwargs):
        captured["text"] = text
        captured["voice"] = voice
        captured["kwargs"] = kwargs
        return _FakeCommunicate(text, voice, **kwargs)

    monkeypatch.setattr(checker.edge_tts, "Communicate", factory)

    result = asyncio.run(check_tts())

    assert result.available is True
    assert "работает" in result.message
    assert captured["text"] == checker.TEST_TEXT
    assert captured["voice"] == "ru-RU-DmitryNeural"


def test_check_no_audio(monkeypatch):
    class FailingCommunicate:
        def __init__(self, *args, **kwargs):
            pass

        async def save(self, output_path: str) -> None:
            raise NoAudioReceived("blocked")

    monkeypatch.setattr(checker.edge_tts, "Communicate", FailingCommunicate)

    result = asyncio.run(check_tts())

    assert result.available is False
    assert "недоступен" in result.message


def test_check_incomplete_audio(monkeypatch):
    class FailingCommunicate:
        def __init__(self, *args, **kwargs):
            pass

        async def save(self, output_path: str) -> None:
            raise IncompleteAudio("cut")

    monkeypatch.setattr(checker.edge_tts, "Communicate", FailingCommunicate)

    result = asyncio.run(check_tts())

    assert result.available is False
    assert "неполное" in result.message


def test_check_empty_file(monkeypatch):
    class EmptyCommunicate:
        def __init__(self, *args, **kwargs):
            pass

        async def save(self, output_path: str) -> None:
            Path(output_path).write_bytes(b"")

    monkeypatch.setattr(checker.edge_tts, "Communicate", EmptyCommunicate)

    result = asyncio.run(check_tts())

    assert result.available is False
    assert "пустой" in result.message


def test_check_unexpected_error(monkeypatch):
    class BrokenCommunicate:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("network down")

    monkeypatch.setattr(checker.edge_tts, "Communicate", BrokenCommunicate)

    result = asyncio.run(check_tts())

    assert result.available is False
    assert "network down" in result.message


def test_check_does_not_leave_temp_files(monkeypatch):
    created_paths = []

    class TrackingCommunicate:
        def __init__(self, *args, **kwargs):
            pass

        async def save(self, output_path: str) -> None:
            path = Path(output_path)
            created_paths.append(path)
            path.write_bytes(b"data")

    monkeypatch.setattr(edge_tts, "Communicate", TrackingCommunicate)

    asyncio.run(check_tts())

    assert created_paths
    assert all(not path.exists() for path in created_paths)
