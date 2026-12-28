"""Find the moments when a spread is held still between page turns."""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.process import not_installed


@dataclass(frozen=True)
class Spread:
    """One held spread; times are in seconds."""

    start: float
    end: float
    best: float


def find_spreads(motion: np.ndarray, sharpness: np.ndarray, fps: float) -> list[Spread]:
    spreads = []
    for start, stop in _still_runs(motion):
        if stop - start >= c.MIN_SPREAD_SECONDS * fps:
            best = start + int(np.argmax(sharpness[start:stop]))
            spreads.append(Spread(start / fps, stop / fps, best / fps))
    return spreads


def describe_doubts(motion: np.ndarray, spreads: list[Spread], fps: float) -> list[str]:
    """List the places where a spread may have been missed."""
    doubts = [
        f"{start / fps:.1f}s: held still too briefly to use"
        for start, stop in _still_runs(motion)
        if c.SHORT_HOLD_SECONDS <= (stop - start) / fps < c.MIN_SPREAD_SECONDS
    ]
    lengths = [spread.end - spread.start for spread in spreads]
    limit = c.LONG_SPREAD_SECONDS
    if len(spreads) >= 3:
        limit = c.LONG_SPREAD_RATIO * float(np.median(lengths))
    doubts += [
        f"{spread.start:.1f}-{spread.end:.1f}s: unusually long; may hide a page turn"
        for spread, length in zip(spreads, lengths, strict=True)
        if length > limit
    ]
    return doubts


def _still_runs(motion: np.ndarray) -> list[tuple[int, int]]:
    still = motion < _turn_threshold(motion)
    # One sample is too short for a page turn, so it is only a jolt.
    still[1:-1] |= still[:-2] & still[2:]
    edges = np.flatnonzero(np.diff(np.concatenate([[0], still.astype(int), [0]])))
    return list(zip(edges[::2].tolist(), edges[1::2].tolist(), strict=True))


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
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE)
    except FileNotFoundError:
        raise not_installed("ffmpeg") from None
    with process as decoder:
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
