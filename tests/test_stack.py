import cv2
import numpy as np
from conftest import CREAM, INK

from honyomi.stack import merge


def print_sheet(width: int = 1920, height: int = 1080) -> np.ndarray:
    """A sheet with fine print, at the size the merged frame should have."""
    sheet = np.full((height, width, 3), CREAM, np.uint8)
    for row, y in enumerate(range(80, height - 40, 60)):
        text = f"{row} the quick brown fox jumps over the lazy dog, twice"
        cv2.putText(sheet, text, (60, y), cv2.FONT_HERSHEY_SIMPLEX, 1.6, INK, 2, cv2.LINE_AA)
    return sheet


def film(sheet: np.ndarray, count: int) -> list[np.ndarray]:
    """Shaky, noisy frames at half the size."""
    rng = np.random.default_rng(0)
    height, width = sheet.shape[:2]
    frames = []
    for number in range(count):
        dx, dy = rng.uniform(-9, 9, 2) if number else (0, 0)
        moved = cv2.warpAffine(
            sheet, np.float32([[1, 0, dx], [0, 1, dy]]), (width, height), borderValue=CREAM
        )
        small = cv2.resize(moved, (width // 2, height // 2), interpolation=cv2.INTER_AREA)
        frames.append(np.clip(small + rng.normal(0, 12, small.shape), 0, 255).astype(np.uint8))
    return frames


def error(image: np.ndarray, sheet: np.ndarray) -> float:
    inside = np.s_[40:-40, 40:-40]
    return float(np.abs(image[inside].astype(float) - sheet[inside]).mean())


def test_several_frames_show_the_print_better_than_one():
    sheet = print_sheet()
    frames = film(sheet, 10)
    assert error(merge(frames, 0), sheet) < 0.7 * error(merge(frames[:1], 0), sheet)


def test_a_small_frame_is_enlarged():
    assert merge(film(print_sheet(), 1), 0).shape == (1080, 1920, 3)


def test_a_4k_frame_keeps_its_size():
    frame = np.full((2160, 3840, 3), CREAM, np.uint8)
    assert merge([frame], 0).shape == frame.shape


def test_a_hand_in_other_frames_leaves_no_trace():
    sheet = print_sheet()
    frames = film(sheet, 8)
    expected = merge(frames, 0)
    for frame in frames[4:]:
        frame[200:400, 300:600] = (120, 150, 200)
    covered = np.s_[420:780, 620:1180]
    result = np.abs(merge(frames, 0)[covered].astype(float) - sheet[covered]).mean()
    assert result < 1.3 * np.abs(expected[covered].astype(float) - sheet[covered]).mean()


def test_a_frame_of_another_page_is_ignored():
    sheet = print_sheet()
    frames = film(sheet, 6)
    expected = merge(frames, 0)
    other = np.full_like(frames[0], CREAM)
    cv2.circle(other, (400, 300), 200, INK, 30)
    assert np.abs(merge([*frames, other], 0).astype(float) - expected).mean() < 1.5
