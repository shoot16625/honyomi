"""Transcribe pages with the OCR built into macOS."""

from pathlib import Path

import Vision
from Foundation import NSURL

from honyomi.errors import HonyomiError


def resolve_language(language: str) -> str:
    """Turn "en" or "en-US" into a language that macOS can read."""
    supported = list(_request().supportedRecognitionLanguagesAndReturnError_(None)[0])
    wanted = language.lower()
    for candidate in supported:
        if wanted in (candidate.lower(), candidate.split("-")[0].lower()):
            return candidate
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
    best = [observation.topCandidates_(1)[0] for observation in request.results()]
    return [{"text": str(line.string()), "confidence": float(line.confidence())} for line in best]


def _request() -> Vision.VNRecognizeTextRequest:
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    return request
