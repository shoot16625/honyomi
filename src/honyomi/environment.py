"""Check for and install the external tools and models."""

import platform
from dataclasses import dataclass
from pathlib import Path
from shutil import which

import cv2
import numpy as np

from honyomi import constants as c
from honyomi.constants import IRODORI_DIR
from honyomi.errors import HonyomiError
from honyomi.ocr import recognize
from honyomi.process import run_tool
from honyomi.speech import synthesis_command, transcribe

SETUP = "honyomi setup --yes"


@dataclass(frozen=True)
class Problem:
    name: str
    fix: str


def check(language: str = "ja") -> list[Problem]:
    problems = _unmet_requirements()
    if language != "ja":
        return problems  # The other tools are fetched when they are first used.
    marker = _marker()
    if not marker.is_file() or marker.read_text() != _versions():
        problems.append(Problem("OCR and speech tools", SETUP))
    return problems


def _marker() -> Path:
    """Written only after every tool has run once."""
    return IRODORI_DIR.parent / "ready"


def _versions() -> str:
    pins = (c.NDLOCR_REQUIREMENT, c.IRODORI_COMMIT, c.WHISPER_REQUIREMENT, c.WHISPER_MODEL)
    return "\n".join(pins)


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


def install() -> list[Problem]:
    """Install the tools, run each once, and return what still needs attention."""
    if unmet := _unmet_requirements():
        return unmet
    folder = IRODORI_DIR.parent
    folder.mkdir(parents=True, exist_ok=True)
    _marker().unlink(missing_ok=True)
    log = folder / "setup.log"
    git = ["git", "-C", str(IRODORI_DIR)]
    run_tool(["git", "init", "--quiet", str(IRODORI_DIR)], log)
    run_tool([*git, "fetch", "--depth", "1", c.IRODORI_REPOSITORY, c.IRODORI_COMMIT], log)
    run_tool([*git, "checkout", "--detach", c.IRODORI_COMMIT], log)
    run_tool(["uv", "sync", "--directory", str(IRODORI_DIR), "--extra", "cpu"], log)
    # The first use of each model downloads it, and proves that it runs.
    try_ocr(folder)
    try_speech(folder)
    _marker().write_text(_versions())
    return check()


def try_ocr(folder: Path) -> None:
    images = folder / "sample"
    images.mkdir(exist_ok=True)
    image = np.full((600, 900, 3), 255, np.uint8)
    cv2.putText(image, "12345", (150, 330), cv2.FONT_HERSHEY_SIMPLEX, 6, (0, 0, 0), 12)
    cv2.imwrite(str(images / "sample.png"), image)
    results = folder / "sample-ocr"
    recognize(images, results, folder / "sample-ocr.log")
    if not any(results.glob("*.json")):
        raise HonyomiError(f"The OCR did not run. See {folder / 'sample-ocr.log'}")


def try_speech(folder: Path) -> None:
    audio = folder / "sample.wav"
    command = synthesis_command("準備ができました。", c.DEFAULT_VOICE, audio)
    run_tool(command, folder / "sample-synthesis.log")
    transcribe(audio, folder / "sample-heard.txt", folder / "sample-transcription.log")
