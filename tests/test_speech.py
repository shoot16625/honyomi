from pathlib import Path

import pytest

from honyomi import speech
from honyomi.cli import main
from honyomi.constants import DEFAULT_VOICE
from honyomi.errors import HonyomiError
from honyomi.speech import synthesis_command
from honyomi.workspace import Workspace


class FakeTools:
    """Stands in for the external tools: writes the file each one would write."""

    def __init__(self, broken: str = "", silent: str = ""):
        self.broken = broken
        self.silent = silent
        self.commands: dict[str, list[str]] = {}

    def __call__(self, command: list[str], log: Path) -> None:
        name = log.stem
        if name == self.broken:
            raise HonyomiError(f"{name} failed")
        if name == self.silent:
            return
        self.commands[name] = command
        if name == "synthesis":
            is_japanese = "--output-wav" in command
            output = option(command, "--output-wav") if is_japanese else command[-1]
            Path(output).write_bytes(b"wav")
        elif name == "encoding":
            Path(command[-1]).write_bytes(b"new")
        elif name == "transcription":
            folder = Path(command[command.index("--output-dir") + 1])
            (folder / f"{Path(command[-1]).stem}.txt").write_text("聞こえた文")


@pytest.fixture
def ws(tmp_path):
    video = tmp_path / "book.mov"
    video.touch()
    workspace = Workspace(video)
    workspace.root.mkdir()
    workspace.summary.text.write_text("要約の原稿")
    return workspace


def option(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


def test_command_uses_mps_and_captions(tmp_path):
    command = synthesis_command("本文", DEFAULT_VOICE, tmp_path / "out.wav")
    assert option(command, "--model-device") == "mps"
    assert option(command, "--codec-device") == "mps"
    assert option(command, "--voice-caption") == DEFAULT_VOICE
    assert option(command, "--text") == "本文"


def test_speak_writes_audio_and_what_was_heard(ws, monkeypatch):
    monkeypatch.setattr(speech, "run_tool", FakeTools())
    assert main(["speak", str(ws.video)]) == 0
    assert ws.summary.audio.read_bytes() == b"new"
    assert (ws.summary.heard).read_text() == "聞こえた文"
    assert ws.summary.text.read_text() == "要約の原稿"


def test_existing_audio_is_kept_without_force(ws, monkeypatch):
    monkeypatch.setattr(speech, "run_tool", FakeTools())
    ws.summary.audio.write_bytes(b"old")
    assert main(["speak", str(ws.video)]) == 1
    assert ws.summary.audio.read_bytes() == b"old"


def test_force_replaces_the_audio(ws, monkeypatch):
    monkeypatch.setattr(speech, "run_tool", FakeTools())
    ws.summary.audio.write_bytes(b"old")
    assert main(["speak", str(ws.video), "--force"]) == 0
    assert ws.summary.audio.read_bytes() == b"new"


@pytest.mark.parametrize("broken", ["synthesis", "encoding"])
def test_a_failure_keeps_the_old_audio_even_with_force(ws, monkeypatch, broken):
    monkeypatch.setattr(speech, "run_tool", FakeTools(broken))
    ws.summary.audio.write_bytes(b"old")
    assert main(["speak", str(ws.video), "--force"]) == 1
    assert ws.summary.audio.read_bytes() == b"old"


@pytest.mark.parametrize("tools", [{"broken": "transcription"}, {"silent": "transcription"}])
def test_audio_survives_when_only_the_check_fails(ws, monkeypatch, capsys, tools):
    monkeypatch.setattr(speech, "run_tool", FakeTools(**tools))
    assert main(["speak", str(ws.video)]) == 0
    assert ws.summary.audio.read_bytes() == b"new"
    assert "not checked" in capsys.readouterr().out


@pytest.mark.parametrize("text", ["", " \n"])
def test_empty_script_is_an_error(ws, monkeypatch, text):
    monkeypatch.setattr(speech, "run_tool", FakeTools())
    ws.summary.text.write_text(text)
    assert main(["speak", str(ws.video)]) == 1


def test_missing_script_is_an_error(ws, monkeypatch, capsys):
    monkeypatch.setattr(speech, "run_tool", FakeTools())
    ws.summary.text.unlink()
    assert main(["speak", str(ws.video)]) == 1
    assert "summary.txt" in capsys.readouterr().err


def test_other_languages_use_kokoro(ws, monkeypatch):
    tools = FakeTools()
    monkeypatch.setattr(speech, "run_tool", tools)
    assert main(["speak", str(ws.video), "--language", "en"]) == 0
    assert "af_heart" in tools.commands["synthesis"]
    assert option(tools.commands["transcription"], "--language") == "en"


def test_a_voice_can_be_chosen(ws, monkeypatch):
    tools = FakeTools()
    monkeypatch.setattr(speech, "run_tool", tools)
    main(["speak", str(ws.video), "--language", "en", "--voice", "am_michael"])
    assert "am_michael" in tools.commands["synthesis"]


def test_a_reading_is_kept_apart_from_the_summary(ws, monkeypatch):
    tools = FakeTools()
    monkeypatch.setattr(speech, "run_tool", tools)
    ws.summary.audio.write_bytes(b"old")
    ws.reading.text.write_text("本文の全文")
    assert main(["speak", str(ws.video), "--reading"]) == 0
    assert option(tools.commands["synthesis"], "--text") == "本文の全文"
    assert ws.reading.audio.name == "reading.m4a"
    assert ws.reading.audio.read_bytes() == b"new"
    assert ws.reading.heard.exists()
    assert ws.summary.audio.read_bytes() == b"old"


def test_a_script_with_doubtful_lines_is_not_narrated(ws, monkeypatch, capsys):
    monkeypatch.setattr(speech, "run_tool", FakeTools())
    ws.reading.text.write_text("本文\n[?] 崩れた行")
    assert main(["speak", str(ws.video), "--reading"]) == 1
    assert "[?]" in capsys.readouterr().err


def test_kokoro_gets_pieces_short_enough_to_speak(ws, monkeypatch):
    """Kokoro reads garbage past 510 sounds, and splits only after a bare period."""
    tools = FakeTools()
    monkeypatch.setattr(speech, "run_tool", tools)
    dialogue = "“It is late,” she said. “We should go home now.”\n" * 20
    ws.summary.text.write_text("Chapter One\n" + dialogue + "and so on, " * 90)
    assert main(["speak", str(ws.video), "--language", "en"]) == 0
    pieces = (ws.work / "summary_pieces.txt").read_text().splitlines()
    assert pieces[0] == "Chapter One"
    assert max(len(piece) for piece in pieces) <= 300
    assert " ".join(pieces).split() == ws.summary.text.read_text().split()


def test_text_without_spaces_is_still_split():
    assert speech.split_text("a" * 700) == ["a" * 300, "a" * 300, "a" * 100]


def test_kokoro_comes_with_its_english_model(tmp_path):
    """Left to itself, it installs the model into whichever environment is active."""
    command = speech.kokoro_command(tmp_path / "in.txt", "af_heart", tmp_path / "out.wav")
    assert any("en_core_web_sm-3.8.0" in part for part in command)


def test_transcription_does_not_carry_over_earlier_text(tmp_path):
    """Carrying it over made Whisper repeat one phrase for the rest of a long reading."""
    command = speech.transcription_command(tmp_path / "a.wav", tmp_path, "ja")
    assert option(command, "--condition-on-previous-text") == "False"
