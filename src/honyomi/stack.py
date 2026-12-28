"""Combine several frames of a still page into one clearer image.

The camera is never perfectly still, so every frame samples the print at slightly different points.
Together they show hairlines that a single frame loses. Nothing is drawn that was not filmed.
"""

import cv2
import numpy as np

ENLARGE_BELOW = 3000
FEATURES = 3000
LEAST_MATCHES = 40
LEAST_SHARPNESS = 0.5
# How far a pixel may differ from the best frame, in gray levels, before it stops counting.
TOLERANCE = 10
SHARPEN = 0.4
FRAMES_TO_SHARPEN = 5


def merge(frames: list[np.ndarray], best: int) -> np.ndarray:
    """Align the frames to the best one and average them, enlarging small video to about 4K."""
    height, width = frames[best].shape[:2]
    scale = 2 if width < ENLARGE_BELOW else 1
    size = (width * scale, height * scale)
    reference = frames[best]
    if scale > 1:
        reference = cv2.resize(reference, size, interpolation=cv2.INTER_CUBIC)
    if len(frames) == 1:
        return reference

    grays = [cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) for frame in frames]
    sharpness = [cv2.Laplacian(gray, cv2.CV_32F).var() for gray in grays]
    sift = cv2.SIFT_create(FEATURES)
    target = sift.detectAndCompute(grays[best], None)
    smooth = _smooth_gray(reference)
    total, weights = reference.astype(np.float32), np.ones(size[::-1], np.float32)
    used = 1
    for number, frame in enumerate(frames):
        if number == best or sharpness[number] < LEAST_SHARPNESS * sharpness[best]:
            continue
        camera = _camera_motion(target, sift.detectAndCompute(grays[number], None))
        if camera is None:
            continue
        source = _positions(grays[best], grays[number], camera, scale)
        aligned = cv2.remap(frame, *source, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        # Hands and turning pages differ from the best frame, so they fade out here.
        weight = np.exp(-(((_smooth_gray(aligned) - smooth) / TOLERANCE) ** 2))
        total += aligned * weight[..., None]
        weights += weight
        used += 1
    merged = total / weights[..., None]
    if used >= FRAMES_TO_SHARPEN:
        # Averaging removed the noise that sharpening would have brought out.
        merged += SHARPEN * (merged - cv2.GaussianBlur(merged, (0, 0), 0.85 * scale))
    return np.clip(np.round(merged), 0, 255).astype(np.uint8)


def _smooth_gray(image: np.ndarray) -> np.ndarray:
    return cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 3)


def _camera_motion(target: tuple, other: tuple) -> np.ndarray | None:
    """Return the homography from the best frame to another, or None if they do not match."""
    if target[1] is None or other[1] is None or len(other[1]) < 2:
        return None
    pairs = cv2.BFMatcher().knnMatch(target[1], other[1], k=2)
    good = [first for first, second in pairs if first.distance < 0.7 * second.distance]
    if len(good) < LEAST_MATCHES:
        return None
    here = np.float32([target[0][match.queryIdx].pt for match in good])
    there = np.float32([other[0][match.trainIdx].pt for match in good])
    camera, inliers = cv2.findHomography(here, there, cv2.RANSAC, 3)
    return camera if camera is not None and inliers.sum() >= LEAST_MATCHES else None


def _positions(
    best: np.ndarray, other: np.ndarray, camera: np.ndarray, scale: int
) -> tuple[np.ndarray, np.ndarray]:
    """Return where each output pixel lies in the other frame."""
    height, width = best.shape
    flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    moved = cv2.warpPerspective(
        other, camera, (width, height), flags=flags, borderMode=cv2.BORDER_REPLICATE
    )
    # Curved paper does not follow a flat homography, so measure what is left.
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST).calc(best, moved, None)
    flow = cv2.GaussianBlur(flow, (0, 0), 8)
    if scale > 1:
        flow = cv2.resize(flow, (width * scale, height * scale))
    x = (np.arange(width * scale, dtype=np.float32) + 0.5) / scale - 0.5 + flow[..., 0]
    y = (np.arange(height * scale, dtype=np.float32)[:, None] + 0.5) / scale - 0.5 + flow[..., 1]
    (a, b, c), (d, e, f), (g, h, i) = camera.astype(np.float32)
    depth = g * x + h * y + i
    return (a * x + b * y + c) / depth, (d * x + e * y + f) / depth
