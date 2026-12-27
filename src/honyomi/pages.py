"""Turn spreads into page images."""

import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.ink import ink_mask
from honyomi.spreads import Spread
from honyomi.straighten import straighten
from honyomi.workspace import Workspace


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
        _extract_frame(video, spread.best, frame)
        return _split(frame, ws.pages, horizontal)

    with ThreadPoolExecutor(max_workers=4) as pool:
        pages = [page for group in pool.map(extract, enumerate(spreads, 1)) for page in group]
    _write_contact_sheets(spreads, ws)
    return pages


def _extract_frame(video: Path, second: float, output: Path) -> None:
    command = ["ffmpeg", "-v", "error", "-y", "-ss", f"{second:.3f}", "-i", str(video)]
    subprocess.run([*command, "-frames:v", "1", "-q:v", "2", str(output)], check=False)
    if not output.exists():
        raise HonyomiError(f"Could not extract the frame at {second:.1f}s")


def _split(frame: Path, folder: Path, horizontal: bool) -> list[Path]:
    image = cv2.imdecode(np.fromfile(frame, np.uint8), cv2.IMREAD_COLOR)
    gutter = find_gutter(image)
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
        # Straightening works on vertical columns; the other OCR copes with sloping lines.
        page = scaled if horizontal else straighten(scaled)
        paths.append(_write_image(folder / f"{frame.stem}_{side}.jpg", page))
    return paths


def _write_image(path: Path, image: np.ndarray) -> Path:
    cv2.imencode(path.suffix, image, [cv2.IMWRITE_JPEG_QUALITY, c.PAGE_QUALITY])[1].tofile(path)
    return path


def find_gutter(image: np.ndarray) -> int | None:
    """Return the x position between the two pages, or None when it is unclear."""
    scale = 1000 / image.shape[1]
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    left, top, width, height = _page_area(small)
    ink = ink_mask(small[top : top + height, left : left + width])
    # The crease is one long line; text columns are broken up by the gaps between characters.
    crease = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((height // 20, 1), np.uint8))
    ink[cv2.dilate(crease, np.ones((9, 5), np.uint8)) > 0] = 0
    # Use the full text height, so that short columns beside the gutter still count as text.
    density = ink[int(height * 0.05) : int(height * 0.95)].mean(axis=0)
    empty = density < 0.015
    start, stop = int(width * 0.3), int(width * 0.7)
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
    image = cv2.imdecode(np.fromfile(frame, np.uint8), cv2.IMREAD_COLOR)
    image = cv2.resize(image, (640, 360), interpolation=cv2.INTER_AREA)
    cv2.rectangle(image, (0, 0), (230, 34), (0, 0, 0), -1)
    label = f"#{number}  {spread.best:.1f}s"
    cv2.putText(image, label, (8, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    return image
