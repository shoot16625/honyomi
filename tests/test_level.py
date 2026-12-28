import cv2
import numpy as np
import pytest
from conftest import CREAM, INK, WOOD

from honyomi.level import level

HEIGHT, WIDTH = 2400, 1800
ROWS = range(300, 2100, 90)


def curved_page(rise: float = 60, lean: float = 0.0) -> np.ndarray:
    """Rows of characters that bend toward the right edge, more so at the top of the page."""
    page = np.full((HEIGHT, WIDTH, 3), CREAM, np.uint8)
    for y in ROWS:
        for x in range(200, 1600, 50):
            bend = rise * (1 - y / HEIGHT) * ((x - 200) / 1400) ** 2
            left, top = round(x + lean * (HEIGHT / 2 - y)), round(y - bend)
            cv2.rectangle(page, (left, top), (left + 34, top + 34), INK, 6)
    return page


def ink(page: np.ndarray) -> np.ndarray:
    return page.min(axis=2) < 120


def row_heights(page: np.ndarray, columns: slice) -> np.ndarray:
    """The top of every text row within some columns."""
    filled = ink(page)[:, columns].any(axis=1).astype(int)
    return np.flatnonzero(np.diff(filled) == 1)


def test_bent_rows_become_level():
    page = curved_page()
    result = level(page)
    left, right = np.s_[195:350], np.s_[1400:1590]
    assert np.abs(row_heights(page, left) - row_heights(page, right)).max() > 35
    assert len(row_heights(result, left)) == len(ROWS)
    assert np.abs(row_heights(result, left) - row_heights(result, right)).max() <= 5


def test_leaning_margins_become_upright():
    result = ink(level(curved_page(lean=0.12)))
    starts = [np.flatnonzero(result[rows].any(axis=0))[0] for rows in (np.s_[:700], np.s_[1700:])]
    assert abs(starts[0] - starts[1]) <= 12


def test_nothing_printed_is_pushed_off_the_page():
    page = curved_page(lean=0.12)[:, 60:1740]
    result = level(page)
    assert ink(result).sum() == pytest.approx(ink(page).sum(), rel=0.05)


def test_a_level_page_stays_as_it_is():
    page = curved_page(rise=0)
    result = level(page)
    assert np.abs(result[:HEIGHT, :WIDTH].astype(int) - page).mean() < 4
    assert (row_heights(result, np.s_[195:1600]) - row_heights(page, np.s_[195:1600])).max() <= 2


@pytest.mark.parametrize("rows", [0, 2])
def test_a_page_with_little_text_is_unchanged(rows):
    page = np.full((HEIGHT, WIDTH, 3), CREAM, np.uint8)
    page[300 : 300 + 90 * rows] = curved_page()[300 : 300 + 90 * rows]
    assert np.array_equal(level(page), page)


def test_a_photo_is_unchanged():
    small = np.random.default_rng(1).integers(20, 230, (12, 9, 3), np.uint8)
    photo = cv2.resize(small, (WIDTH, HEIGHT), interpolation=cv2.INTER_CUBIC)
    assert np.array_equal(level(photo), photo)


def test_the_desk_does_not_bend_the_page():
    """Lines in the wood beside the page are not text."""
    page = curved_page()
    desk = np.full((HEIGHT, 900, 3), WOOD, np.uint8)
    for y in range(50, HEIGHT, 70):
        cv2.line(desk, (0, y), (900, y + 60), (50, 90, 130), 8)
    result = level(np.hstack([desk, page]))
    left, right = np.s_[1095:1250], np.s_[2300:2490]
    difference = row_heights(result, left)[: len(ROWS)] - row_heights(result, right)[: len(ROWS)]
    assert np.abs(difference).max() <= 6
