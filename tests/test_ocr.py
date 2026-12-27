import json

import pytest

from honyomi.ocr import combine


@pytest.fixture
def combined(tmp_path):
    lines = [
        {"text": "きれいな行", "confidence": 0.97},
        {"text": "崩れた行", "confidence": 0.783},
    ]
    (tmp_path / "001_1R.json").write_text(json.dumps({"contents": [lines]}))
    (tmp_path / "002_1R.json").write_text(json.dumps({"contents": [[]]}))
    pages = [tmp_path / f"{name}.png" for name in ("001_1R", "002_1R", "003_1R")]
    return combine(tmp_path, pages)


def test_lines_are_grouped_by_page(combined):
    assert combined.startswith("## 001_1R\n\nきれいな行\n")


def test_low_confidence_lines_are_marked(combined):
    assert "[?] 崩れた行" in combined
    assert "[?] きれいな行" not in combined


def test_page_without_text_is_reported(combined):
    assert "## 002_1R\n\n(no text recognized)" in combined


def test_page_with_missing_result_is_reported(combined):
    assert "## 003_1R\n\n(OCR result missing)" in combined
