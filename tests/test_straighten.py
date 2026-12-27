import cv2
import numpy as np
from conftest import CREAM, INK

from honyomi.straighten import straighten

HEIGHT, WIDTH = 3000, 2000


def fanned_page() -> np.ndarray:
    """Columns that lean further the farther they are from the gutter, like a curved page."""
    page = np.full((HEIGHT, WIDTH, 3), CREAM, np.uint8)
    for x in range(200, 1900, 120):
        lean = -0.03 - 0.05 * x / WIDTH
        for y in range(400, 2600, 70):
            left = round(x + lean * (y - HEIGHT / 2))
            cv2.rectangle(page, (left - 24, y), (left + 24, y + 48), INK, 7)
    return page


def ink_center(page: np.ndarray, rows: slice, columns: slice) -> float:
    ink = page[rows, columns].min(axis=2) < 120
    return float(np.average(np.arange(ink.shape[1]), weights=ink.sum(axis=0)))


def test_leaning_columns_become_vertical():
    result = straighten(fanned_page())
    for x in (320, 1040, 1760):
        around = slice(x - 60, x + 60)
        top = ink_center(result, slice(400, 700), around)
        bottom = ink_center(result, slice(2300, 2600), around)
        assert abs(top - bottom) < 25


def test_blank_page_is_unchanged():
    blank = np.full((HEIGHT, WIDTH, 3), CREAM, np.uint8)
    assert np.array_equal(straighten(blank), blank)
