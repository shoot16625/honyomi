"""Where the output for one video lives."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Narration:
    """A script, its audio, and what speech recognition heard in it."""

    text: Path
    audio: Path
    heard: Path


@dataclass(frozen=True)
class Workspace:
    video: Path

    @property
    def root(self) -> Path:
        return self.video.with_name(f"{self.video.stem}_honyomi")

    @property
    def work(self) -> Path:
        return self.root / "work"

    @property
    def frames(self) -> Path:
        return self.work / "frames"

    @property
    def pages(self) -> Path:
        return self.work / "pages"

    @property
    def ocr(self) -> Path:
        return self.work / "ocr"

    @property
    def transcript(self) -> Path:
        return self.work / "text.md"

    @property
    def summary(self) -> Narration:
        return self._narration("summary")

    @property
    def reading(self) -> Narration:
        return self._narration("reading")

    @property
    def scan(self) -> Path:
        return self.root / "scan.pdf"

    def _narration(self, name: str) -> Narration:
        return Narration(
            text=self.root / f"{name}.txt",
            audio=self.root / f"{name}.m4a",
            heard=self.work / f"{name}_heard.txt",
        )
