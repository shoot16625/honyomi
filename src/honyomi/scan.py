"""Make a searchable PDF from the page images."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.pdf import Page, TextLine, write_pdf
from honyomi.workspace import Workspace

BACKGROUND_WIDTH = 300
DARKEST_PAPER = 0.65
BLACK, WHITE = 0.2, 0.92
INK_GAMMA = 1.8

MASK_WIDTH = 500
COLOR_TOLERANCE = 9
SMALLEST_PAPER = 0.4


def write_scan(ws: Workspace, force: bool) -> tuple[int, bool]:
    """Write the PDF. Return the number of pages and whether it is searchable."""
    images = sorted(ws.pages.glob("*.jpg"))
    if not images:
        raise HonyomiError("No page images yet. Run: honyomi frames VIDEO")
    if ws.scan.exists() and not force:
        raise HonyomiError(f"{ws.scan} already exists. Use --force to replace it.")
    # Results without a transcript are left over from other page images.
    searchable = ws.transcript.exists()

    def scan(image: Path) -> Page:
        return _scan_page(image, _read_lines(ws.ocr / f"{image.stem}.json") if searchable else [])

    unfinished = ws.work / ws.scan.name
    right_to_left = any(image.stem.endswith("_1R") for image in images)
    with ThreadPoolExecutor(max_workers=4) as pool:
        write_pdf(unfinished, list(pool.map(scan, images)), right_to_left)
    unfinished.replace(ws.scan)
    return len(images), searchable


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


def _scan_page(path: Path, lines: list[TextLine]) -> Page:
    image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    mask = paper_mask(image)
    for line in lines:
        x0, y0, x1, y1 = (max(0, round(value)) for value in line.box)
        mask[y0:y1, x0:x1] = True
    columns, rows = np.flatnonzero(mask.any(axis=0)), np.flatnonzero(mask.any(axis=1))
    left, top = int(columns[0]), int(rows[0])
    area = np.s_[top : rows[-1] + 1, left : columns[-1] + 1]
    cleaned = clean(image[area])
    cleaned[~mask[area]] = 255
    # The page images were enlarged for the OCR, which adds no detail.
    scale = 1 / c.PAGE_SCALE
    cleaned = cv2.resize(cleaned, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    jpeg = cv2.imencode(".jpg", cleaned, [cv2.IMWRITE_JPEG_QUALITY, c.SCAN_QUALITY])[1]
    height, width = cleaned.shape[:2]
    return Page(jpeg.tobytes(), width, height, [line.placed(left, top, scale) for line in lines])


def paper_mask(image: np.ndarray) -> np.ndarray:
    """Mark the paper, leaving out the desk around it."""
    height, width = image.shape[:2]
    scale = MASK_WIDTH / width
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(cv2.GaussianBlur(small, (0, 0), 1.5), cv2.COLOR_BGR2LAB).astype(np.float32)
    rows, columns = lab.shape[:2]
    middle = lab[rows // 4 : -rows // 4, columns // 5 : -columns // 5].reshape(-1, 3)
    color = np.median(middle[middle[:, 0] >= np.median(middle[:, 0])], axis=0)
    # Shadows change the lightness of the paper, but hardly its color.
    same_color = np.abs(lab[..., 1:] - color[1:]).max(axis=2) < COLOR_TOLERANCE
    paper = (same_color & (lab[..., 0] > DARKEST_PAPER * color[0])).astype(np.uint8)
    paper = cv2.morphologyEx(paper, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    outlines, _ = cv2.findContours(paper, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    # The hull brings back pictures printed up to the edge.
    hull = cv2.convexHull(max(outlines, key=cv2.contourArea)) if outlines else None
    if hull is None or cv2.contourArea(hull) < SMALLEST_PAPER * rows * columns:
        return np.ones((height, width), bool)
    mask = cv2.fillConvexPoly(np.zeros((rows, columns), np.uint8), hull, 1)
    return cv2.resize(mask, (width, height), interpolation=cv2.INTER_NEAREST) > 0


def clean(paper: np.ndarray) -> np.ndarray:
    """Even out the light, so that paper turns white and ink turns dark."""
    scale = BACKGROUND_WIDTH / paper.shape[1]
    small = cv2.resize(paper, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    background = cv2.morphologyEx(small, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    background = cv2.GaussianBlur(background, (0, 0), 5).astype(np.float32)
    # Anything darker than shaded paper is a picture, which must not be bleached.
    background = np.maximum(background, DARKEST_PAPER * np.percentile(background, 90, axis=(0, 1)))
    background = cv2.resize(background, (paper.shape[1], paper.shape[0]))
    light = np.clip((paper / background - BLACK) / (WHITE - BLACK), 0, 1)
    return (light**INK_GAMMA * 255).astype(np.uint8)
