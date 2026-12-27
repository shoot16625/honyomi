"""Find the printed strokes on a page."""

import cv2
import numpy as np


def ink_mask(image: np.ndarray) -> np.ndarray:
    """Return 1 for dark strokes and 0 elsewhere, tolerating uneven light."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return cv2.adaptiveThreshold(gray, 1, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 15, 12)
