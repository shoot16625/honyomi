"""Turn spreads into page images."""

import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.ink import ink_mask
from honyomi.level import level
from honyomi.spreads import Spread
from honyomi.stack import merge
from honyomi.straighten import straighten
from honyomi.workspace import Workspace

# The part of the page height that a dark line must cover to be the crease.
LEAST_CREASE = 0.6


def extract_pages(
    video: Path, spreads: list[Spread], ws: Workspace, horizontal: bool = False
) -> list[Path]:
    for folder in (ws.frames, ws.pages):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    ws.transcript.unlink(missing_ok=True)

    def extract(numbered: tuple[int, Spread]) -> list[Path]:
        number, spread = numbered
        frame = ws.frames / f"{number:03d}.jpg"
        _write_image(frame, _film_spread(video, spread))
        return _split(frame, ws.pages, horizontal)

    # Merging holds many frames in memory, and OpenCV already uses every core.
    with ThreadPoolExecutor(max_workers=2) as pool:
        pages = [page for group in pool.map(extract, enumerate(spreads, 1)) for page in group]
    _write_contact_sheets(spreads, ws)
    return pages


def _film_spread(video: Path, spread: Spread) -> np.ndarray:
    """Merge the frames around the sharpest moment of a spread."""
    start = max(spread.start, spread.best - c.MERGE_SECONDS / 2)
    end = min(spread.end, spread.best + c.MERGE_SECONDS / 2)
    with tempfile.TemporaryDirectory(prefix="honyomi-") as folder:
        best = _extract_frames(video, spread.best, 1, folder, "best")
        if not best:
            raise HonyomiError(f"Could not extract the frame at {spread.best:.1f}s")
        count = int((end - start) * c.MERGE_FPS)
        others = _extract_frames(video, start, count, folder, "other") if count else []
        return merge([_read_image(path) for path in best + others], 0)


def _extract_frames(video: Path, second: float, count: int, folder: str, name: str) -> list[Path]:
    command = ["ffmpeg", "-v", "error", "-y", "-ss", f"{second:.3f}", "-i", str(video)]
    if count > 1:
        command += ["-vf", f"fps={c.MERGE_FPS}"]
    command += ["-frames:v", str(count), str(Path(folder, f"{name}_%03d.bmp"))]
    subprocess.run(command, check=False)
    return sorted(Path(folder).glob(f"{name}_*.bmp"))


def _read_image(path: Path) -> np.ndarray:
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def _split(frame: Path, folder: Path, horizontal: bool) -> list[Path]:
    image = _read_image(frame)
    gutter = find_gutter(image, horizontal)
    if gutter is None:
        parts = {"0F": image}
    elif horizontal:
        parts = {"1L": image[:, :gutter], "2R": image[:, gutter:]}
    else:
        parts = {"1R": image[:, gutter:], "2L": image[:, :gutter]}
    paths = []
    for side, part in parts.items():
        scaled = cv2.resize(
            part, None, fx=c.PAGE_SCALE, fy=c.PAGE_SCALE, interpolation=cv2.INTER_CUBIC
        )
        page = level(scaled) if horizontal else straighten(scaled)
        paths.append(_write_image(folder / f"{frame.stem}_{side}.jpg", page))
    return paths


def _write_image(path: Path, image: np.ndarray) -> Path:
    cv2.imencode(path.suffix, image, [cv2.IMWRITE_JPEG_QUALITY, c.PAGE_QUALITY])[1].tofile(path)
    return path


def find_gutter(image: np.ndarray, horizontal: bool = False) -> int | None:
    """Return the x position between the two pages, or None when it is unclear."""
    scale = 1000 / image.shape[1]
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    left, top, width, height = _page_area(small)
    ink = ink_mask(small[top : top + height, left : left + width])
    # The crease is one long line; text columns are broken up by the gaps between characters.
    crease = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((height // 20, 1), np.uint8))
    ink[cv2.dilate(crease, np.ones((9, 5), np.uint8)) > 0] = 0
    # Use the full text height, so that short columns beside the gutter still count as text.
    # Horizontal lines reach the gutter at any height, so there the hand can be left out.
    rows = slice(int(height * 0.05), int(height * (0.75 if horizontal else 0.95)))
    density = ink[rows].mean(axis=0)
    start, stop = int(width * 0.3), int(width * 0.7)
    if horizontal:
        # Side notes and blank pages leave gaps of their own, so trust the crease first.
        length = cv2.dilate(crease, np.ones((1, 7), np.uint8))[rows].mean(axis=0)
        length[cv2.blur(density[None], (17, 1))[0] > 0.03] = 0
        longest = length[start:stop].max()
        if longest > LEAST_CREASE:
            return round(
                (left + start + np.flatnonzero(length[start:stop] == longest).mean()) / scale
            )
    empty = density < 0.015
    bands = _runs(empty[start:stop])
    if not bands:
        return None
    widest = max(bands, key=lambda band: band[1] - band[0])
    if widest[1] - widest[0] < 0.03 * width:
        return None
    return round((left + start + sum(widest) / 2) / scale)


def _page_area(image: np.ndarray) -> tuple[int, int, int, int]:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    bright = hsv[..., 2] > 0.75 * np.percentile(hsv[..., 2], 95)
    mask = (bright & (hsv[..., 1] < 70)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count < 2:
        return 0, 0, image.shape[1], image.shape[0]
    x, y, width, height, _ = max(stats[1:], key=lambda row: row[cv2.CC_STAT_AREA])
    return int(x), int(y), int(width), int(height)


def _runs(flags: np.ndarray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.concatenate([[0], flags.astype(int), [0]])))
    return list(zip(edges[::2].tolist(), edges[1::2].tolist(), strict=True))


def _write_contact_sheets(spreads: list[Spread], ws: Workspace) -> None:
    for old in ws.work.glob("contact_sheet_*.jpg"):
        old.unlink()
    for sheet, first in enumerate(range(0, len(spreads), c.SPREADS_PER_SHEET), 1):
        group = list(enumerate(spreads, 1))[first : first + c.SPREADS_PER_SHEET]
        thumbnails = [_thumbnail(ws.frames / f"{n:03d}.jpg", n, spread) for n, spread in group]
        blank = np.zeros_like(thumbnails[0])
        thumbnails += [blank] * (-len(thumbnails) % 3)
        rows = [np.hstack(thumbnails[i : i + 3]) for i in range(0, len(thumbnails), 3)]
        _write_image(ws.work / f"contact_sheet_{sheet:02d}.jpg", np.vstack(rows))


def _thumbnail(frame: Path, number: int, spread: Spread) -> np.ndarray:
    image = cv2.resize(_read_image(frame), (640, 360), interpolation=cv2.INTER_AREA)
    cv2.rectangle(image, (0, 0), (230, 34), (0, 0, 0), -1)
    label = f"#{number}  {spread.best:.1f}s"
    cv2.putText(image, label, (8, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    return image
