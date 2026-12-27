"""Make the text columns of a curved page vertical.

NDLOCR-Lite cuts out each line with an upright box, so leaning columns come out garbled.
"""

import cv2
import numpy as np

from honyomi.ink import ink_mask

ANALYSIS_WIDTH = 700
STRIPS = 5
LEANS = np.arange(-0.14, 0.141, 0.01)


def straighten(page: np.ndarray) -> np.ndarray:
    height, width = page.shape[:2]
    centers, leans = _measure_leans(page)
    if not np.any(leans):
        return page
    # The lean changes steadily across a curved page, so a line evens out bad strips.
    leans = np.polyval(np.polyfit(centers, leans, 1), centers)
    lean = np.interp(np.arange(width), centers, leans).astype(np.float32)
    rows = np.arange(height, dtype=np.float32)[:, None]
    source_x = np.arange(width, dtype=np.float32) + lean * (rows - height / 2)
    source_y = np.repeat(rows, width, axis=1)
    return cv2.remap(
        page,
        source_x.astype(np.float32),
        source_y,
        cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _measure_leans(page: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return strip centers and the lean (dx/dy) of the columns around each."""
    scale = ANALYSIS_WIDTH / page.shape[1]
    small = cv2.resize(page, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = ink_mask(small).astype(np.float32)
    height, width = ink.shape
    ink[: height // 10] = 0
    ink[-height // 14 :] = 0
    centers = (np.arange(STRIPS) + 0.5) * width / STRIPS
    scores = np.array([_alignment(ink, lean, centers) for lean in LEANS])
    leans = np.where(scores.any(axis=0), LEANS[scores.argmax(axis=0)], 0.0)
    return centers / scale, leans


def _alignment(ink: np.ndarray, lean: float, centers: np.ndarray) -> list[float]:
    """Score each strip: upright columns give the sharpest steps in the ink per column."""
    height, width = ink.shape
    undo = np.float32([[1, -lean, lean * height / 2], [0, 1, 0]])
    profile = cv2.warpAffine(ink, undo, (width, height)).sum(axis=0)
    steps = np.diff(profile) ** 2
    reach = width // STRIPS
    return [float(steps[max(0, int(x) - reach) : int(x) + reach].sum()) for x in centers]
