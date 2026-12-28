"""Transcribe pages with the OCR built into macOS."""

from pathlib import Path

import cv2
import numpy as np
import Vision
from Foundation import NSURL

from honyomi.errors import HonyomiError


def resolve_language(language: str) -> str:
    """Turn "en" or "en-US" into a language that macOS can read."""
    supported = list(_request().supportedRecognitionLanguagesAndReturnError_(None)[0])
    wanted, base = language.lower(), language.split("-")[0].lower()
    for candidate in supported:
        if wanted in (candidate.lower(), candidate.split("-")[0].lower()):
            return candidate
    same = [candidate for candidate in supported if candidate.split("-")[0].lower() == base]
    # Several candidates mean different scripts, as in Chinese.
    if len(same) == 1:
        return same[0]
    raise HonyomiError(f"Cannot read {language!r}. Choose from: {' '.join(supported)}")


def recognize_page(image: Path, language: str) -> list[dict]:
    """Return lines in the shape NDLOCR-Lite uses."""
    request = _request()
    request.setRecognitionLanguages_([language])
    request.setUsesLanguageCorrection_(True)
    url = NSURL.fileURLWithPath_(str(image))
    handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
    succeeded, error = handler.performRequests_error_([request], None)
    if not succeeded:
        raise HonyomiError(f"Could not read {image.name}: {error}")
    height, width = cv2.imdecode(np.fromfile(image, np.uint8), cv2.IMREAD_GRAYSCALE).shape
    return [_line(observation, width, height) for observation in request.results()]


def _line(observation: Vision.VNRecognizedTextObservation, width: int, height: int) -> dict:
    best, box = observation.topCandidates_(1)[0], observation.boundingBox()
    left, right = box.origin.x * width, (box.origin.x + box.size.width) * width
    # Vision measures from the bottom of the image.
    top, bottom = (1 - box.origin.y - box.size.height) * height, (1 - box.origin.y) * height
    return {
        "text": str(best.string()),
        "confidence": float(best.confidence()),
        "boundingBox": [[left, top], [left, bottom], [right, top], [right, bottom]],
        "isVertical": "false",
    }


def _request() -> Vision.VNRecognizeTextRequest:
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    return request
