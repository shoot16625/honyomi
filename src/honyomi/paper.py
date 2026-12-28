"""Tell the paper from the desk, and even out the light on it.

Losing part of a page is worse than showing some desk, so anything doubtful is kept.
"""

from dataclasses import dataclass

import cv2
import numpy as np

SMALL_WIDTH = 500
COLOR_TOLERANCE = 9
DESK_LIGHTNESS_TOLERANCE = 30
DARKEST_PAPER = 0.65
BORDER = 0.04
SMALLEST_PAGE = 0.25

# With fewer frames, a photo that fills the frame could pass for the desk.
FRAMES_TO_KNOW_DESK = 3

LEAST_PAPER = 0.25
DEEPEST_SHADE = 0.4
NEARLY_WHITE = 0.85
STRONG_STROKE = 0.17
STROKE_WIDTH = 1 / 60
INK_BLACK = 0.2
INK_GAMMA = 2.2


@dataclass(frozen=True)
class Colors:
    """Lab colors of the paper and the desk, shared by the whole book."""

    paper: np.ndarray
    desk: np.ndarray


def measure_colors(frames: list[np.ndarray]) -> Colors:
    """Learn the colors from full frames. A photo on one spread does not affect the medians."""
    small = [_lab(cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA)) for frame in frames]
    middle = np.stack(small)[:, 36:-36, 64:-64].reshape(-1, 3)
    paper = np.median(middle[middle[:, 0] >= np.median(middle[:, 0])], axis=0)
    typical = np.median(small, axis=0).astype(np.float32)
    edge_y, edge_x = round(180 * BORDER), round(320 * BORDER)
    border = np.ones(typical.shape[:2], bool)
    border[edge_y:-edge_y, edge_x:-edge_x] = False
    samples = typical[border & ~_is_paper(typical, paper)]
    if len(frames) < FRAMES_TO_KNOW_DESK or len(samples) < 0.1 * border.sum():
        return Colors(paper, np.empty((0, 3), np.float32))
    stop = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(0)
    centers = cv2.kmeans(samples, min(4, len(samples)), None, stop, 3, cv2.KMEANS_PP_CENTERS)[2]
    return Colors(paper, centers)


def find_page(image: np.ndarray, colors: Colors) -> np.ndarray:
    """Mark the page, leaving out only what is known to be desk."""
    height, width = image.shape[:2]
    everything = np.ones((height, width), bool)
    if len(colors.desk) == 0:
        return everything
    small = _shrink(image, SMALL_WIDTH)
    rest = 1 - _surrounding_desk(_lab(small), colors.desk)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(rest)
    if count < 2:
        return everything
    # Other things on the desk are separate from the book.
    book = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    points = cv2.findNonZero((labels == book).astype(np.uint8))
    hull = cv2.convexHull(points)
    if cv2.contourArea(hull) < SMALLEST_PAGE * rest.size:
        return everything
    mask = cv2.fillConvexPoly(np.zeros_like(rest), hull, 1)
    # Trim the blurred edge between paper and desk.
    mask = cv2.erode(mask, np.ones((5, 5), np.uint8), borderValue=1)
    return cv2.resize(mask, (width, height), interpolation=cv2.INTER_NEAREST) > 0


def _surrounding_desk(lab: np.ndarray, desk: np.ndarray) -> np.ndarray:
    """Mark desk-colored areas that touch the edge of the image."""
    distance = np.abs(lab[:, :, None] - desk[None, None])
    alike = (distance[..., 1:].max(axis=-1) < COLOR_TOLERANCE) & (
        distance[..., 0] < DESK_LIGHTNESS_TOLERANCE
    )
    alike = cv2.morphologyEx(alike.any(axis=-1).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5)))
    labels = cv2.connectedComponents(alike)[1]
    edges = np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]])
    return np.isin(labels, edges[edges > 0]).astype(np.uint8)


def clean(image: np.ndarray, colors: Colors, page: np.ndarray) -> np.ndarray:
    """Turn the paper white and the ink dark, keeping the colors of everything else."""
    light = _paper_light(image, colors, page)
    if light is None:
        return image
    paper = cv2.cvtColor(np.float32([[colors.paper]]).astype(np.uint8), cv2.COLOR_LAB2BGR)[0, 0]
    tint = paper / paper.max()
    even = np.minimum(image.astype(np.float32) / (light[..., None] * np.float32(tint)), 1)
    gray = cv2.cvtColor(even, cv2.COLOR_BGR2GRAY)
    size = max(3, round(image.shape[1] * STROKE_WIDTH))
    around = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, np.ones((size, size), np.uint8))
    depth = around - gray
    # Faint strokes beside strong ones are hairlines. Elsewhere they are the back of the page.
    strong = cv2.dilate((depth > STRONG_STROKE).astype(np.float32), np.ones((size // 2,) * 2))
    faintest = 0.09 - 0.045 * cv2.GaussianBlur(strong, (0, 0), 1.5)
    # Darken thin strokes on white only, so that flat colors and photos are not changed.
    stroke = np.clip((depth - faintest) / 0.09, 0, 1) * np.clip((around - 0.8) / 0.1, 0, 1)
    lift = np.clip((even.min(axis=2, keepdims=True) - NEARLY_WHITE) / 0.08, 0, 1)
    even += (1 - even) * lift * (1 - stroke[..., None])
    ink = np.clip((even - INK_BLACK) / (1 - INK_BLACK), 0, 1) ** INK_GAMMA
    mixed = even + (ink - even) * stroke[..., None]
    return np.round(mixed * 255).astype(np.uint8)


def _paper_light(image: np.ndarray, colors: Colors, page: np.ndarray) -> np.ndarray | None:
    """Fit a smooth surface to the brightness of the paper. None if little paper is visible."""
    height, width = image.shape[:2]
    small = _shrink(image, SMALL_WIDTH)
    # Closing removes the text.
    small = cv2.morphologyEx(small, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    lab, bright = _lab(small), small.max(axis=2).astype(np.float32)
    inside = cv2.resize(page.astype(np.uint8), small.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    shade = lab[..., 0] / colors.paper[0]
    usable = (inside > 0) & _same_tint(lab, colors.paper) & (shade > DEEPEST_SHADE)
    if usable.sum() < LEAST_PAPER * inside.sum():
        return None
    rows, columns = small.shape[:2]
    y, x = np.mgrid[-1 : 1 : rows * 1j, -1 : 1 : columns * 1j]
    # Start with a plane, which gray print cannot bend, then follow the curve of the paper.
    paper = usable
    for order in (1, 1, 2, 2, 3, 3, 4, 4):
        powers = [(i, j) for i in range(order + 1) for j in range(min(order - i, 2) + 1)]
        terms = np.stack([x**i * y**j for i, j in powers], axis=-1)
        weights = np.linalg.lstsq(terms[paper], bright[paper], rcond=None)[0]
        surface = terms @ weights
        closer = usable & (bright > 0.92 * surface)
        if closer.sum() < 0.1 * inside.sum():
            break
        paper = closer
    surface = np.clip(surface, DEEPEST_SHADE * bright[paper].max(), 255).astype(np.float32)
    return cv2.resize(surface, (width, height))


def _lab(image: np.ndarray) -> np.ndarray:
    smooth = cv2.GaussianBlur(image, (0, 0), 1.5)
    return cv2.cvtColor(smooth, cv2.COLOR_BGR2LAB).astype(np.float32)


def _same_tint(lab: np.ndarray, color: np.ndarray) -> np.ndarray:
    return np.abs(lab[..., 1:] - color[1:]).max(axis=-1) < COLOR_TOLERANCE


def _is_paper(lab: np.ndarray, paper: np.ndarray) -> np.ndarray:
    return _same_tint(lab, paper) & (lab[..., 0] > DARKEST_PAPER * paper[0])


def _shrink(image: np.ndarray, width: int) -> np.ndarray:
    scale = width / image.shape[1]
    return cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
