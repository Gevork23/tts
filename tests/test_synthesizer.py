import asyncio
from pathlib import Path

import pytest
from edge_tts.exceptions import IncompleteAudio, NoAudioReceived

from tts_tool import synthesizer
from tts_tool.synthesizer import SynthesisConfig, SynthesisError, synthesize, synthesize_chunk


class _FakeCommunicate:
    calls: list[tuple[str, str, dict]] = []
    fail_times: int = 0

    def __init__(self, text, voice, **kwargs):
        self.text = text
        self.voice = voice
        self.kwargs = kwargs
        self.__class__.calls.append((text, voice, kwargs))

    async def save(self, output_path: str) -> None:
        cls = self.__class__
        if cls.fail_times > 0:
            cls.fail_times -= 1
            Path(output_path).write_bytes(b"partial")
            raise IncompleteAudio("try again")
        Path(output_path).write_bytes(f"AUDIO:{self.text}".encode())


@pytest.fixture
def fake_communicate(monkeypatch):
    _FakeCommunicate.calls = []
    _FakeCommunicate.fail_times = 0
    monkeypatch.setattr(synthesizer.edge_tts, "Communicate", _FakeCommunicate)
    return _FakeCommunicate


def test_config_validation():
    with pytest.raises(ValueError, match="max_chars"):
        SynthesisConfig(max_chars=0)
    with pytest.raises(ValueError, match="attempts"):
        SynthesisConfig(attempts=0)
    with pytest.raises(ValueError, match="Задержки"):
        SynthesisConfig(backoff=-1)


def test_synthesize_chunk_writes_file(tmp_path, fake_communicate):
    output = tmp_path / "part.mp3"
    config = SynthesisConfig(voice="ru-RU-SvetlanaNeural", rate="+10%")

    asyncio.run(synthesize_chunk("Привет", output, config))

    assert output.read_bytes() == b"AUDIO:\xd0\x9f\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb5\xd1\x82"
    text, voice, kwargs = fake_communicate.calls[0]
    assert text == "Привет"
    assert voice == "ru-RU-SvetlanaNeural"
    assert kwargs["rate"] == "+10%"
    assert kwargs["max_retries"] == 4


def test_synthesize_chunk_retries_and_succeeds(tmp_path, fake_communicate, monkeypatch):
    fake_communicate.fail_times = 2
    sleeps = []

    async def fake_sleep(delay):
        sleeps.append(delay)

    monkeypatch.setattr(synthesizer.asyncio, "sleep", fake_sleep)
    output = tmp_path / "part.mp3"
    config = SynthesisConfig(attempts=3, backoff=1.0)

    asyncio.run(synthesize_chunk("Текст", output, config))

    assert output.is_file()
    assert len(fake_communicate.calls) == 3
    assert sleeps == [1.0, 2.0]


def test_synthesize_chunk_gives_up(tmp_path, fake_communicate, monkeypatch):
    fake_communicate.fail_times = 10

    async def fake_sleep(delay):
        return None

    monkeypatch.setattr(synthesizer.asyncio, "sleep", fake_sleep)
    output = tmp_path / "part.mp3"
    config = SynthesisConfig(attempts=2, backoff=0)

    with pytest.raises(SynthesisError, match="после 2 попыток"):
        asyncio.run(synthesize_chunk("Текст", output, config))

    assert not output.exists()
    assert len(fake_communicate.calls) == 2


def test_synthesize_chunk_empty_file_is_retryable(tmp_path, monkeypatch):
    class EmptyCommunicate:
        attempts = 0

        def __init__(self, *args, **kwargs):
            pass

        async def save(self, output_path: str) -> None:
            type(self).attempts += 1
            Path(output_path).write_bytes(b"")

    async def fake_sleep(delay):
        return None

    monkeypatch.setattr(synthesizer.edge_tts, "Communicate", EmptyCommunicate)
    monkeypatch.setattr(synthesizer.asyncio, "sleep", fake_sleep)

    with pytest.raises(SynthesisError):
        asyncio.run(
            synthesize_chunk("Текст", tmp_path / "part.mp3", SynthesisConfig(attempts=2, backoff=0))
        )

    assert EmptyCommunicate.attempts == 2


def test_synthesize_multiple_chunks_and_merge(tmp_path, fake_communicate):
    output = tmp_path / "result.mp3"
    config = SynthesisConfig(
        max_chars=20,
        chunk_delay=0,
        prefer_ffmpeg=False,
        show_progress=False,
    )

    result = asyncio.run(synthesize("Первое предложение. Второе предложение.", output, config))

    assert result.chunks == 2
    assert result.merge_method == "binary"
    assert result.output == output
    assert result.size_bytes == output.stat().st_size
    assert output.read_bytes().startswith(b"AUDIO:")
    assert output.read_bytes().count(b"AUDIO:") == 2
    assert not (tmp_path / "result_chunks").exists()


def test_synthesize_keeps_chunks_when_requested(tmp_path, fake_communicate):
    output = tmp_path / "result.mp3"
    config = SynthesisConfig(
        max_chars=20,
        chunk_delay=0,
        prefer_ffmpeg=False,
        show_progress=False,
        keep_chunks=True,
    )

    result = asyncio.run(synthesize("Первое предложение. Второе предложение.", output, config))

    chunk_dir = tmp_path / "result_chunks"
    assert result.chunks == 2
    assert chunk_dir.is_dir()
    assert sorted(p.name for p in chunk_dir.iterdir()) == ["part_001.mp3", "part_002.mp3"]


def test_synthesize_refuses_empty_text(tmp_path):
    with pytest.raises(ValueError, match="пуст"):
        asyncio.run(synthesize("   ", tmp_path / "out.mp3"))


def test_synthesize_failure_leaves_no_output(tmp_path, fake_communicate, monkeypatch):
    fake_communicate.fail_times = 100

    async def fake_sleep(delay):
        return None

    monkeypatch.setattr(synthesizer.asyncio, "sleep", fake_sleep)
    output = tmp_path / "out.mp3"
    config = SynthesisConfig(
        max_chars=20,
        attempts=1,
        chunk_delay=0,
        backoff=0,
        prefer_ffmpeg=False,
        show_progress=False,
    )

    with pytest.raises(SynthesisError):
        asyncio.run(synthesize("Первое предложение. Второе.", output, config))

    assert not output.exists()


def test_synthesize_catches_no_audio_received(tmp_path, monkeypatch):
    class FailingCommunicate:
        def __init__(self, *args, **kwargs):
            pass

        async def save(self, output_path: str) -> None:
            raise NoAudioReceived("nope")

    monkeypatch.setattr(synthesizer.edge_tts, "Communicate", FailingCommunicate)
    config = SynthesisConfig(
        attempts=1, backoff=0, chunk_delay=0, prefer_ffmpeg=False, show_progress=False
    )

    with pytest.raises(SynthesisError):
        asyncio.run(synthesize("Текст", tmp_path / "out.mp3", config))
