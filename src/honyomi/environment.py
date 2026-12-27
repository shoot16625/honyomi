"""Check for and install the external tools and models."""

import os
import platform
from dataclasses import dataclass
from pathlib import Path
from shutil import which

from honyomi import constants as c
from honyomi.constants import IRODORI_DIR
from honyomi.process import run_tool
from honyomi.speech import synthesis_command, transcription_command

SETUP = "honyomi setup --yes"
HUB = Path(os.environ.get("HF_HOME", Path.home() / ".cache/huggingface")) / "hub"
MODEL_CACHES = [
    HUB / f"models--{name.replace('/', '--')}" for name in (c.IRODORI_MODEL, c.WHISPER_MODEL)
]


@dataclass(frozen=True)
class Problem:
    name: str
    fix: str


def check() -> list[Problem]:
    problems = _unmet_requirements()
    if not which("ndlocr-lite"):
        problems.append(Problem("NDLOCR-Lite", SETUP))
    if not _irodori_is_ready():
        problems.append(Problem("Irodori-TTS", SETUP))
    if not all(cache.is_dir() for cache in MODEL_CACHES):
        problems.append(Problem("speech models", SETUP))
    return problems


def _unmet_requirements() -> list[Problem]:
    """List what setup cannot install by itself."""
    problems = []
    if not is_apple_silicon():
        problems.append(Problem("Apple Silicon Mac", "Honyomi does not run on other computers"))
    problems += [
        Problem(tool, f"brew install {tool}") for tool in ("ffmpeg", "uv", "git") if not which(tool)
    ]
    return problems


def is_apple_silicon() -> bool:
    return platform.system() == "Darwin" and platform.machine() == "arm64"


def _irodori_is_ready() -> bool:
    head = IRODORI_DIR / ".git/HEAD"
    pinned = head.is_file() and head.read_text().strip() == c.IRODORI_COMMIT
    return pinned and (IRODORI_DIR / ".venv").is_dir()


def install() -> list[Problem]:
    """Install everything missing, and return what still needs attention."""
    if unmet := _unmet_requirements():
        return unmet
    folder = IRODORI_DIR.parent
    log = folder / "setup.log"
    if not which("ndlocr-lite"):
        run_tool(["uv", "tool", "install", "--python", "3.13", c.NDLOCR_REQUIREMENT], log)
    if not _irodori_is_ready():
        git = ["git", "-C", str(IRODORI_DIR)]
        if not IRODORI_DIR.exists():
            run_tool(["git", "clone", c.IRODORI_REPOSITORY, str(IRODORI_DIR)], log)
        run_tool([*git, "fetch", "origin", c.IRODORI_COMMIT], log)
        run_tool([*git, "checkout", "--detach", c.IRODORI_COMMIT], log)
        run_tool(["uv", "sync", "--directory", str(IRODORI_DIR), "--extra", "cpu"], log)
    # The first use of each model downloads it, and proves that it runs.
    sample = folder / "sample.wav"
    run_tool(synthesis_command("準備ができました。", c.DEFAULT_VOICE, sample), log)
    run_tool(transcription_command(sample, folder), log)
    return check()
