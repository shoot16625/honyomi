import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from honyomi import ocr
from honyomi.cli import main
from honyomi.errors import HonyomiError
from honyomi.ocr import combine
from honyomi.vision import resolve_language
from honyomi.workspace import Workspace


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


@pytest.fixture
def ws(tmp_path):
    video = tmp_path / "本 [1].mov"
    video.touch()
    workspace = Workspace(video)
    workspace.pages.mkdir(parents=True)
    (workspace.pages / "001_1R.jpg").touch()
    return workspace


def test_brackets_in_the_video_name_do_not_reach_the_ocr_tool(ws, monkeypatch):
    def fake(command, log):
        source = Path(command[command.index("--sourcedir") + 1])
        output = Path(command[command.index("--output") + 1])
        assert "[" not in f"{source}{output}"
        for page in source.iterdir():
            lines = [{"text": "本文", "confidence": 0.9}]
            (output / f"{page.stem}.json").write_text(json.dumps({"contents": [lines]}))

    monkeypatch.setattr(ocr, "run_tool", fake)
    assert main(["ocr", str(ws.video)]) == 0
    assert "本文" in ws.transcript.read_text()


def test_ocr_that_writes_nothing_is_an_error(ws, monkeypatch):
    monkeypatch.setattr(ocr, "run_tool", lambda command, log: None)
    ws.transcript.write_text("old")
    assert main(["ocr", str(ws.video)]) == 1
    assert not ws.transcript.exists()


def test_foreign_books_use_the_ocr_built_into_macos(ws):
    page = np.full((400, 1400, 3), 255, np.uint8)
    for line, text in enumerate(["The harbor town had", "three clocks."]):
        place = (60, 150 + 120 * line)
        cv2.putText(page, text, place, cv2.FONT_HERSHEY_DUPLEX, 3, (0, 0, 0), 5)
    (ws.pages / "001_1R.jpg").write_bytes(cv2.imencode(".jpg", page)[1].tobytes())
    assert main(["ocr", str(ws.video), "--language", "en"]) == 0
    assert "The harbor town had\nthree clocks." in ws.transcript.read_text()


def test_unknown_book_language_is_an_error(ws, capsys):
    assert main(["ocr", str(ws.video), "--language", "xx"]) == 1
    assert "en-US" in capsys.readouterr().err


def test_foreign_lines_keep_their_place_on_the_page(ws):
    page = np.full((400, 1400, 3), 255, np.uint8)
    cv2.putText(page, "Harbor", (700, 300), cv2.FONT_HERSHEY_DUPLEX, 3, (0, 0, 0), 5)
    (ws.pages / "001_1R.jpg").write_bytes(cv2.imencode(".jpg", page)[1].tobytes())
    main(["ocr", str(ws.video), "--language", "en"])
    line = json.loads((ws.ocr / "001_1R.json").read_text())["contents"][0][0]
    xs, ys = zip(*line["boundingBox"], strict=True)
    assert abs(min(xs) - 700) < 40
    assert abs(max(ys) - 300) < 40
    assert line["isVertical"] == "false"


@pytest.mark.parametrize(
    ("code", "expected"), [("en-GB", "en-US"), ("fr", "fr-FR"), ("zh-Hant", "zh-Hant")]
)
def test_regional_codes_fall_back_to_the_language(code, expected):
    assert resolve_language(code) == expected


def test_an_unknown_kind_of_chinese_is_not_guessed():
    with pytest.raises(HonyomiError):
        resolve_language("zh-XX")
