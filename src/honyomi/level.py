"""Level the text lines of a curved, horizontally typeset page.

A smooth bend is fitted to the lines of text, so a page without enough lines is left as it is.
"""

from dataclasses import dataclass

import cv2
import numpy as np

ANALYSIS_WIDTH = 2000
GRID = 8
ROUNDS = 3

DARKER_THAN_PAPER = 0.16
CHARACTER_GAP = 61
LINE_THICKNESS = 9
SHORTEST_LINE = 130
TALLEST_LINE = 130
SAMPLE_WIDTH, SAMPLE_STEP = 100, 30
LEAST_LINES = 6
LEAST_LONG_LINES = 4
LONG_LINE = 0.25

# Powers of x and y in the bend. Those without x only move whole lines, so they are left out.
X_POWERS, Y_POWERS = range(1, 8), range(4)
POWERS = [(i, j) for i in X_POWERS for j in Y_POWERS]
SMOOTHNESS = 0.05
STEEPEST_BEND = 0.5

STEEPEST_MARGIN = 0.35
MARGIN_TOLERANCE = 9
LEAST_MARGIN_LINES = 4


@dataclass(frozen=True)
class Line:
    points: np.ndarray  # x and y of the middle of the line, from left to right
    start: float
    end: float

    @property
    def height(self) -> float:
        return float(self.points[:, 1].mean())


class _Bend:
    """How far each point must move down for the lines to be level."""

    def __init__(self, lines: list[Line]):
        points = np.vstack([line.points for line in lines])
        self.low, self.high = points.min(axis=0), points.max(axis=0)
        numbers = np.concatenate([[n] * len(line.points) for n, line in enumerate(lines)])
        terms, heights = self._terms(points[:, 0], points[:, 1]), points[:, 1]
        penalty = np.diag([0.05 + (i - 1) * 0.15 + j * 0.35 for i, j in POWERS])
        penalty *= 0.02 * SMOOTHNESS * len(points)
        weights = np.ones(len(points))
        for attempt in range(16):
            total = np.bincount(numbers, weights)
            # Lines are level when their points agree, wherever the line is.
            flat = heights - (np.bincount(numbers, weights * heights) / total)[numbers]
            means = np.stack([np.bincount(numbers, weights * term) / total for term in terms.T], 1)
            varying = terms - means[numbers]
            weighted = varying * weights[:, None]
            self.factors = np.linalg.solve(varying.T @ weighted + penalty, -(weighted.T @ flat))
            misfit = flat + varying @ self.factors
            weights = 1 / (1 + (misfit / max(2.5, 12 - attempt)) ** 2)

    def _terms(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        u, v = self._within(x, 0), self._within(y, 1)
        return np.stack([u**i * v**j for i, j in POWERS], axis=-1)

    def _within(self, values: np.ndarray, axis: int) -> np.ndarray:
        """Scale to -1..1. Beyond the text the bend is unknown, so it stays as at the last line."""
        low, high = self.low[axis], self.high[axis]
        return (np.clip(values, low, high) - low) / (high - low) * 2 - 1

    def _across(self, x: np.ndarray) -> np.ndarray:
        """Return the factors of the powers of y at each x, which are the same for every y."""
        powers = np.stack([self._within(x, 0) ** i for i in X_POWERS], axis=-1)
        return np.moveaxis(powers @ self.factors.reshape(len(X_POWERS), len(Y_POWERS)), -1, 0)

    def _shift(self, across: np.ndarray, y: np.ndarray) -> np.ndarray:
        v = self._within(y, 1)
        shift = across[-1]
        for factor in across[-2::-1]:
            shift = shift * v + factor
        return shift

    def source(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return the point that ends up at x, y."""
        across, before = self._across(x), y
        for _ in range(25):
            before = y - self._shift(across, before)
        return x, before

    def is_gentle(self, width: int, height: int) -> bool:
        x, y = np.meshgrid(np.arange(0, width, 40.0), np.arange(0, height, 40.0))
        moved = y + self._shift(self._across(x), y)
        steps = np.diff(moved, axis=0) / 40
        return bool(steps.min() > STEEPEST_BEND and steps.max() < 1 / STEEPEST_BEND)


@dataclass(frozen=True)
class _Margins:
    """Straight lines along the starts and ends of the text, as slope and offset."""

    left: np.ndarray
    right: np.ndarray
    middle: float

    def source(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        start, end = np.polyval(self.left, self.middle), np.polyval(self.right, self.middle)
        left, right = np.polyval(self.left, y), np.polyval(self.right, y)
        return left + (x - start) * (right - left) / (end - start), y


def level(page: np.ndarray) -> np.ndarray:
    scale = ANALYSIS_WIDTH / page.shape[1]
    method = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    small = cv2.resize(page, None, fx=scale, fy=scale, interpolation=method)
    background = _border_color(small)
    height, width = small.shape[:2]
    steps: list[_Bend | _Margins] = []
    lines = _find_lines(small)
    for _ in range(ROUNDS):
        long = sum(line.end - line.start > LONG_LINE * width for line in lines)
        if len(lines) < LEAST_LINES or long < LEAST_LONG_LINES:
            break
        bend = _Bend(lines)
        if not bend.is_gentle(width, height):
            break
        steps.append(bend)
        lines = _find_lines(_apply(small, steps, 1, (0, 0, width, height), background))
    if not steps:
        return page
    if margins := _find_margins(lines):
        steps.append(margins)
    return _apply(page, steps, scale, _extent(steps, width, height), background)


def _border_color(image: np.ndarray) -> tuple[float, ...]:
    edges = np.concatenate([image[0], image[-1], image[:, 0], image[:, -1]])
    return tuple(np.median(edges, axis=0))


def _source(
    steps: list[_Bend | _Margins], x: np.ndarray, y: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    for step in reversed(steps):
        x, y = step.source(x, y)
    return x, y


def _extent(steps: list, width: int, height: int) -> tuple[int, int, int, int]:
    """Return the area that holds the whole page after the steps, so that nothing is cut off."""
    reach_x, reach_y = width // 4, height // 4
    columns = np.arange(-reach_x, width + reach_x, GRID, dtype=float)
    rows = np.arange(-reach_y, height + reach_y, GRID, dtype=float)
    x, y = _source(steps, *np.meshgrid(columns, rows))
    inside = (x >= 0) & (x < width) & (y >= 0) & (y < height)
    across, down = np.flatnonzero(inside.any(axis=0)), np.flatnonzero(inside.any(axis=1))
    left, right = columns[across[0]], columns[across[-1]] + GRID
    top, bottom = rows[down[0]], rows[down[-1]] + GRID
    return min(0, int(left)), min(0, int(top)), max(width, int(right)), max(height, int(bottom))


def _apply(
    image: np.ndarray,
    steps: list,
    scale: float,
    area: tuple[int, int, int, int],
    background: tuple[float, ...],
) -> np.ndarray:
    """Draw an area, given in analysis pixels, sampling the image only once."""
    left, top, right, bottom = area
    size = round((right - left) / scale), round((bottom - top) / scale)
    columns, rows = (right - left) // GRID, (bottom - top) // GRID
    across = left + (np.arange(columns) + 0.5) * (right - left) / columns - 0.5
    down = top + (np.arange(rows) + 0.5) * (bottom - top) / rows - 0.5
    x, y = _source(steps, *np.meshgrid(across, down))
    maps = [
        cv2.resize(((values + 0.5) / scale - 0.5).astype(np.float32), size) for values in (x, y)
    ]
    return cv2.remap(
        image, *maps, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=background
    )


def _find_lines(image: np.ndarray) -> list[Line]:
    ink = _text_ink(image)
    joined = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, CHARACTER_GAP), np.uint8))
    joined = cv2.morphologyEx(joined, cv2.MORPH_OPEN, np.ones((LINE_THICKNESS, 41), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(joined)
    lines = []
    for label in range(1, count):
        x, y, width, height, _ = stats[label]
        if width < SHORTEST_LINE or height > TALLEST_LINE:
            continue
        points = _trace(labels[y : y + height, x : x + width] == label)
        if len(points) >= 4:
            lines.append(Line(points + (x, y), x, x + width))
    return lines


def _text_ink(image: np.ndarray) -> np.ndarray:
    """Mark strokes the size of characters that are printed on paper."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    around = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, np.ones((31, 31), np.uint8)).astype(np.float32)
    ink = ((around - gray) > DARKER_THAN_PAPER * around).astype(np.uint8)
    hsv = cv2.cvtColor(cv2.medianBlur(image, 5), cv2.COLOR_BGR2HSV)
    paper = (hsv[..., 1] < 70) & (hsv[..., 2] > 0.5 * np.percentile(hsv[..., 2], 95))
    paper = cv2.morphologyEx(paper.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((45, 45), np.uint8))
    ink[cv2.erode(paper, np.ones((15, 15), np.uint8)) == 0] = 0
    _, labels, stats, _ = cv2.connectedComponentsWithStats(ink)
    width, height, area = (stats[:, column] for column in (2, 3, 4))
    is_character = (area > 12) & (width < 110) & (height < 70)
    is_character[0] = False
    return is_character[labels].astype(np.uint8)


def _trace(line: np.ndarray) -> np.ndarray:
    """Return points along the middle of a line, leaving out stretches of odd thickness."""
    samples = []
    for left in range(0, line.shape[1] - SAMPLE_WIDTH // 2, SAMPLE_STEP):
        part = line[:, left : left + SAMPLE_WIDTH]
        rows = np.flatnonzero(part.mean(axis=1) > 0.3)
        if len(rows) > LINE_THICKNESS:
            samples.append((left + part.shape[1] / 2, (rows[0] + rows[-1]) / 2, rows[-1] - rows[0]))
    if not samples:
        return np.empty((0, 2))
    points = np.array(samples)
    return points[np.abs(points[:, 2] - np.median(points[:, 2])) < 9, :2]


def _find_margins(lines: list[Line]) -> _Margins | None:
    longest = max((line.end - line.start for line in lines), default=0)
    long = [line for line in lines if line.end - line.start > 0.7 * longest]
    left = _fit_margin([(line.height, line.start) for line in long])
    right = _fit_margin([(line.height, line.end) for line in long])
    if left is None or right is None:
        return None
    return _Margins(left, right, float(np.mean([line.height for line in lines])))


def _fit_margin(points: list[tuple[float, float]]) -> np.ndarray | None:
    """Fit a line through most of the points; indented and short lines are not on it."""
    y, x = np.array(points, dtype=float).reshape(-1, 2).T
    best = np.zeros(len(y), bool)
    for first in range(len(y)):
        for second in range(first + 1, len(y)):
            if abs(y[second] - y[first]) < 250:
                continue
            slope = (x[second] - x[first]) / (y[second] - y[first])
            near = np.abs(x - x[first] - slope * (y - y[first])) < MARGIN_TOLERANCE
            if abs(slope) < STEEPEST_MARGIN and near.sum() > best.sum():
                best = near
    return np.polyfit(y[best], x[best], 1) if best.sum() >= LEAST_MARGIN_LINES else None
