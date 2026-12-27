import pytest

from honyomi import environment
from honyomi.cli import main
from honyomi.constants import IRODORI_COMMIT
from honyomi.environment import Problem, check


@pytest.fixture
def ready(monkeypatch, tmp_path):
    """A Mac with everything installed."""
    checkout = tmp_path / "irodori-tts"
    (checkout / ".git").mkdir(parents=True)
    (checkout / ".git" / "HEAD").write_text(IRODORI_COMMIT + "\n")
    (checkout / ".venv").mkdir()
    model = tmp_path / "model"
    model.mkdir()
    monkeypatch.setattr(environment, "IRODORI_DIR", checkout)
    monkeypatch.setattr(environment, "MODEL_CACHES", [model])
    monkeypatch.setattr(environment, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(environment, "is_apple_silicon", lambda: True)
    return checkout


def test_no_problems_when_everything_is_installed(ready):
    assert check() == []


def test_doctor_names_the_fix_for_missing_ffmpeg(ready, monkeypatch):
    monkeypatch.setattr(environment, "which", lambda name: None if name == "ffmpeg" else name)
    assert check() == [Problem("ffmpeg", "brew install ffmpeg")]


def test_another_irodori_commit_is_a_problem(ready):
    (ready / ".git" / "HEAD").write_text("0" * 40 + "\n")
    assert [problem.name for problem in check()] == ["Irodori-TTS"]


def test_doctor_fails_and_prints_problems(ready, monkeypatch, capsys):
    monkeypatch.setattr(environment, "is_apple_silicon", lambda: False)
    assert main(["doctor"]) == 1
    assert "Apple Silicon" in capsys.readouterr().out


def test_setup_without_yes_shows_size_and_downloads_nothing(ready, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(environment, "run_tool", lambda *args: calls.append(args))
    assert main(["setup"]) == 1
    assert "4.4 GB" in capsys.readouterr().out
    assert calls == []


def test_setup_stops_when_homebrew_tools_are_missing(ready, monkeypatch):
    calls = []
    monkeypatch.setattr(environment, "run_tool", lambda *args: calls.append(args))
    monkeypatch.setattr(environment, "which", lambda name: None if name == "ffmpeg" else name)
    assert main(["setup", "--yes"]) == 1
    assert calls == []
