"""Where the output for one video lives."""

from dataclasses import dataclass
from pathlib import Path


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
    def summary_text(self) -> Path:
        return self.root / "summary.txt"

    @property
    def summary_audio(self) -> Path:
        return self.root / "summary.m4a"
