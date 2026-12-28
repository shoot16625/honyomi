"""Make a searchable PDF from the page images."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.paper import Colors, clean, find_page, measure_colors
from honyomi.pdf import Page, TextLine, write_pdf
from honyomi.workspace import Workspace


def write_scan(ws: Workspace, force: bool) -> tuple[int, bool]:
    """Write the PDF. Return the number of pages and whether it is searchable."""
    images = sorted(ws.pages.glob("*.jpg"))
    if not images:
        raise HonyomiError("No page images yet. Run: honyomi frames VIDEO")
    if ws.scan.exists() and not force:
        raise HonyomiError(f"{ws.scan} already exists. Use --force to replace it.")
    # Results without a transcript are left over from other page images.
    searchable = ws.transcript.exists()

    colors = measure_colors([_read_image(frame) for frame in sorted(ws.frames.glob("*.jpg"))])

    def scan(image: Path) -> Page:
        lines = _read_lines(ws.ocr / f"{image.stem}.json") if searchable else []
        return _scan_page(_read_image(image), lines, colors)

    unfinished = ws.work / ws.scan.name
    with ThreadPoolExecutor(max_workers=4) as pool:
        pages = list(pool.map(scan, images))
    write_pdf(unfinished, pages, _is_right_to_left(images, pages))
    unfinished.replace(ws.scan)
    return len(images), searchable


def _is_right_to_left(images: list[Path], pages: list[Page]) -> bool:
    sides = {image.stem.split("_")[1] for image in images}
    if sides != {"0F"}:
        return "1R" in sides
    lines = [line for page in pages for line in page.lines]
    return sum(line.vertical for line in lines) > len(lines) / 2


def _read_image(path: Path) -> np.ndarray:
    return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)


def _read_lines(result: Path) -> list[TextLine]:
    if not result.exists():
        return []
    lines = []
    for block in json.loads(result.read_text(encoding="utf-8"))["contents"]:
        for line in block:
            if line["text"].strip():
                xs, ys = zip(*line["boundingBox"], strict=True)
                box = (min(xs), min(ys), max(xs), max(ys))
                lines.append(TextLine(line["text"], box, line["isVertical"] == "true"))
    return lines


def _scan_page(image: np.ndarray, lines: list[TextLine], colors: Colors) -> Page:
    mask = find_page(image, colors)
    for line in lines:
        x0, y0, x1, y1 = (max(0, round(value)) for value in line.box)
        mask[y0:y1, x0:x1] = True
    columns, rows = np.flatnonzero(mask.any(axis=0)), np.flatnonzero(mask.any(axis=1))
    left, top = int(columns[0]), int(rows[0])
    area = np.s_[top : rows[-1] + 1, left : columns[-1] + 1]
    # The page images were enlarged for the OCR, which adds no detail.
    scale = 1 / c.PAGE_SCALE
    paper = cv2.resize(image[area], None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    size = (paper.shape[1], paper.shape[0])
    inside = cv2.resize(mask[area].astype(np.uint8), size, interpolation=cv2.INTER_NEAREST) > 0
    cleaned = clean(paper, colors, inside)
    cleaned[~inside] = 255
    jpeg = cv2.imencode(".jpg", cleaned, [cv2.IMWRITE_JPEG_QUALITY, c.SCAN_QUALITY])[1]
    height, width = cleaned.shape[:2]
    return Page(jpeg.tobytes(), width, height, [line.placed(left, top, scale) for line in lines])
