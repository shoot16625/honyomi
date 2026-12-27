"""Find the moments when a spread is held still between page turns."""

import subprocess
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path

import cv2
import numpy as np

from honyomi import constants as c
from honyomi.errors import HonyomiError


@dataclass(frozen=True)
class Spread:
    """One held spread; times are in seconds."""

    start: float
    end: float
    best: float


def find_spreads(motion: np.ndarray, sharpness: np.ndarray, fps: float) -> list[Spread]:
    threshold = _turn_threshold(motion)
    min_length = round(c.MIN_SPREAD_SECONDS * fps)
    spreads = []
    for is_still, group in groupby(range(len(motion)), key=lambda i: motion[i] < threshold):
        indexes = list(group)
        if is_still and len(indexes) >= min_length:
            best = max(indexes, key=lambda i: sharpness[i])
            spreads.append(Spread(indexes[0] / fps, (indexes[-1] + 1) / fps, best / fps))
    return spreads


def _turn_threshold(motion: np.ndarray) -> float:
    still = max(float(np.percentile(motion, c.STILL_PERCENTILE)), c.MOTION_FLOOR)
    turning = motion[motion > still * c.TURN_RATIO]
    if turning.size == 0:
        return float("inf")
    turn = float(np.percentile(turning, c.TURN_PERCENTILE))
    return still + c.THRESHOLD_POSITION * (turn - still)


def measure(video: Path) -> tuple[np.ndarray, np.ndarray]:
    """Return motion and sharpness, sampled at ANALYSIS_FPS."""
    width, height = c.ANALYSIS_SIZE
    filters = f"fps={c.ANALYSIS_FPS},scale={width}:{height},format=gray"
    command = ["ffmpeg", "-v", "error", "-hwaccel", "auto", "-i", str(video)]
    command += ["-vf", filters, "-f", "rawvideo", "-"]
    motion: list[float] = []
    sharpness: list[float] = []
    previous = None
    with subprocess.Popen(command, stdout=subprocess.PIPE) as decoder:
        while len(data := decoder.stdout.read(width * height)) == width * height:
            gray = np.frombuffer(data, np.uint8).reshape(height, width)
            small = cv2.resize(gray, c.MOTION_SIZE, interpolation=cv2.INTER_AREA)
            small = cv2.GaussianBlur(small, (5, 5), 0)
            motion.append(0.0 if previous is None else float(cv2.absdiff(small, previous).mean()))
            sharpness.append(float(cv2.Laplacian(gray, cv2.CV_64F).var()))
            previous = small
    if decoder.returncode != 0 or not motion:
        raise HonyomiError(f"Could not read the video: {video}")
    return np.array(motion), np.array(sharpness)
