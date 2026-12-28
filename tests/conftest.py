import subprocess
from pathlib import Path

import cv2
import numpy as np

WIDTH, HEIGHT = 3840, 2160
WOOD, CREAM, INK = (90, 140, 190), (215, 230, 235), (50, 50, 50)


def spread_image(gutter: int = 2150, seed: int = 0, short_columns: int = 0) -> np.ndarray:
    """Two pages of vertical strokes with a slanted crease between them, on a wooden desk."""
    rng = np.random.default_rng(seed)
    image = np.full((HEIGHT, WIDTH, 3), WOOD, np.uint8)
    cv2.rectangle(image, (gutter - 1300, 100), (gutter + 1300, 2100), CREAM, -1)
    cv2.line(image, (gutter + 40, 100), (gutter - 40, 2100), (110, 120, 120), 14)
    for side in (-1, 1):
        for column in range(14):
            x = gutter + side * (130 + column * 80)
            is_short = side == 1 and column < short_columns
            for y in range(250, 400 if is_short else 1950, 50):
                if rng.random() < 0.9:
                    cv2.rectangle(image, (x - 18, y), (x + 18, y + 34), INK, 5)
    return image


def horizontal_spread_image(gutter: int = 2000, blank_left: bool = False) -> np.ndarray:
    """Two pages of horizontal lines, with a hand holding them open at the bottom."""
    image = np.full((HEIGHT, WIDTH, 3), WOOD, np.uint8)
    cv2.rectangle(image, (gutter - 1300, 60), (gutter + 1400, 2140), CREAM, -1)
    cv2.line(image, (gutter, 60), (gutter, 2140), (110, 120, 120), 10)
    for y in range(200, 1500, 60):
        for x in range(120, 1200, 50):
            if not blank_left:
                cv2.rectangle(image, (gutter - x - 36, y), (gutter - x, y + 36), INK, 5)
            cv2.rectangle(image, (gutter + x, y), (gutter + x + 36, y + 36), INK, 5)
    for finger in range(-3, 4):
        center = (gutter + finger * 60, 2100)
        cv2.ellipse(image, center, (28, 330), 0, 0, 360, (150, 175, 215), -1)
        cv2.ellipse(image, center, (28, 330), 0, 0, 360, (70, 90, 130), 6)
    return image


def uniform_text_image() -> np.ndarray:
    image = np.full((HEIGHT, WIDTH, 3), CREAM, np.uint8)
    for x in range(40, WIDTH, 80):
        for y in range(100, 2060, 50):
            cv2.rectangle(image, (x - 18, y), (x + 18, y + 34), INK, 5)
    return image


def make_video(path: Path, spreads: int, fps: int = 10) -> Path:
    """Hold each spread for 1.5 s, then sweep a page across for 0.8 s."""
    size = (1920, 1080)
    command = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24"]
    command += ["-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-", "-pix_fmt", "yuv420p"]
    encoder = subprocess.Popen([*command, str(path)], stdin=subprocess.PIPE)
    for number in range(spreads):
        still = cv2.resize(spread_image(seed=number), size, interpolation=cv2.INTER_AREA)
        for _ in range(int(1.5 * fps)):
            encoder.stdin.write(still.tobytes())
        if number == spreads - 1:
            break
        for step in range(8):
            moving = still.copy()
            shade = 60 if step % 2 else 240
            cv2.rectangle(
                moving, (300 + step * 100, 0), (1100 + step * 100, 1080), (shade,) * 3, -1
            )
            encoder.stdin.write(moving.tobytes())
    encoder.stdin.close()
    assert encoder.wait() == 0
    return path
