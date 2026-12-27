from pathlib import Path

import pytest

from honyomi import environment
from honyomi.cli import main
from honyomi.environment import Problem, check
from honyomi.errors import HonyomiError


class FakeSetup:
    """Records setup steps, and can fail at one of them."""

    def __init__(self):
        self.steps: list[str] = []
        self.failing = ""

    def step(self, name: str) -> None:
        self.steps.append(name)
        if name == self.failing:
            raise HonyomiError(name)

    def run_tool(self, command: list[str], log: Path) -> None:
        self.step("sync" if "sync" in command else command[0])


@pytest.fixture
def tools(monkeypatch, tmp_path):
    """A Mac with the Homebrew tools, and nothing else yet."""
    fake = FakeSetup()
    monkeypatch.setattr(environment, "IRODORI_DIR", tmp_path / "irodori-tts")
    monkeypatch.setattr(environment, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(environment, "is_apple_silicon", lambda: True)
    monkeypatch.setattr(environment, "run_tool", fake.run_tool)
    monkeypatch.setattr(environment, "try_ocr", lambda folder: fake.step("ocr"))
    monkeypatch.setattr(environment, "try_speech", lambda folder: fake.step("speech"))
    return fake


def test_setup_makes_everything_ready(tools):
    assert [problem.fix for problem in check()] == ["honyomi setup --yes"]
    assert main(["setup", "--yes"]) == 0
    assert check() == []


@pytest.mark.parametrize("step", ["sync", "ocr", "speech"])
def test_interrupted_setup_is_not_ready_and_can_be_repeated(tools, step):
    tools.failing = step
    assert main(["setup", "--yes"]) == 1
    assert check() != []
    tools.failing, tools.steps = "", []
    assert main(["setup", "--yes"]) == 0
    assert "sync" in tools.steps
    assert check() == []


def test_setup_for_other_versions_is_not_ready(tools, monkeypatch):
    main(["setup", "--yes"])
    monkeypatch.setattr(environment.c, "IRODORI_COMMIT", "0" * 40)
    assert check() != []


def test_doctor_names_the_fix_for_missing_ffmpeg(tools, monkeypatch):
    main(["setup", "--yes"])
    monkeypatch.setattr(environment, "which", lambda name: None if name == "ffmpeg" else name)
    assert check() == [Problem("ffmpeg", "brew install ffmpeg")]


def test_doctor_fails_and_prints_problems(tools, monkeypatch, capsys):
    monkeypatch.setattr(environment, "is_apple_silicon", lambda: False)
    assert main(["doctor"]) == 1
    assert "Apple Silicon" in capsys.readouterr().out


def test_setup_without_yes_shows_size_and_downloads_nothing(tools, capsys):
    assert main(["setup"]) == 1
    assert "4.4 GB" in capsys.readouterr().out
    assert tools.steps == []


def test_setup_stops_when_homebrew_tools_are_missing(tools, monkeypatch):
    monkeypatch.setattr(environment, "which", lambda name: None if name == "ffmpeg" else name)
    assert main(["setup", "--yes"]) == 1
    assert tools.steps == []


def test_only_japanese_narration_needs_setup(tools):
    assert main(["doctor"]) == 1
    assert main(["doctor", "--language", "en"]) == 0
