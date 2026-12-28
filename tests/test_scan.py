import json
import platform

import cv2
import numpy as np
import pytest
from conftest import CREAM, INK, WOOD

from honyomi.cli import main
from honyomi.scan import clean, paper_mask
from honyomi.workspace import Workspace

if platform.system() == "Darwin":
    from Foundation import NSURL
    from Quartz import PDFDocument


def page_image() -> np.ndarray:
    """A shaded page on a desk, with one column of ink."""
    image = np.full((1000, 900, 3), WOOD, np.uint8)
    shade = np.linspace(1.0, 0.7, 700)[None, :, None]
    image[100:900, 100:800] = (np.array(CREAM) * shade).astype(np.uint8)
    image[200:800, 600:630] = INK
    return image


def line(text: str, box: tuple[int, int, int, int], vertical: bool) -> dict:
    x0, y0, x1, y1 = box
    corners = [[x0, y0], [x0, y1], [x1, y0], [x1, y1]]
    return {
        "text": text,
        "confidence": 0.9,
        "boundingBox": corners,
        "isVertical": "true" if vertical else "false",
    }


@pytest.fixture
def ws(tmp_path):
    video = tmp_path / "本 [1].mov"
    video.touch()
    workspace = Workspace(video)
    workspace.pages.mkdir(parents=True)
    workspace.ocr.mkdir()
    pages = {
        "001_1R": [
            line("注文の多い料理店", (600, 200, 630, 800), True),
            line("𠮟る声", (500, 200, 530, 500), True),
        ],
        "001_2L": [line("RESTAURANT", (200, 300, 600, 340), False)],
    }
    for name, lines in pages.items():
        jpeg = cv2.imencode(".jpg", page_image())[1].tobytes()
        (workspace.pages / f"{name}.jpg").write_bytes(jpeg)
        (workspace.ocr / f"{name}.json").write_text(json.dumps({"contents": [lines]}))
    workspace.transcript.write_text("text")
    return workspace


def open_pdf(ws: Workspace):
    return PDFDocument.alloc().initWithURL_(NSURL.fileURLWithPath_(str(ws.scan)))


def test_every_page_becomes_a_searchable_pdf_page(ws):
    assert main(["pdf", str(ws.video)]) == 0
    pdf = open_pdf(ws)
    assert pdf.pageCount() == 2
    first = pdf.pageAtIndex_(0).string()
    assert "注文の多い料理店" in first
    assert "𠮟る声" in first
    assert "RESTAURANT" in pdf.pageAtIndex_(1).string()


def test_a_search_result_lies_on_the_printed_text(ws):
    main(["pdf", str(ws.video)])
    pdf = open_pdf(ws)
    found = pdf.findString_withOptions_("料理", 0)[0]
    page = pdf.pageAtIndex_(0)
    bounds, size = found.boundsForPage_(page), page.boundsForBox_(0).size
    # The page is cropped to the paper, which spans 100-800 by 100-900.
    assert bounds.origin.x / size.width == pytest.approx(500 / 700, abs=0.05)
    middle = 1 - (bounds.origin.y + bounds.size.height / 2) / size.height
    assert middle == pytest.approx((200 + 600 * 6 / 8 - 100) / 800, abs=0.06)


def test_vertical_books_open_from_right_to_left(ws):
    main(["pdf", str(ws.video)])
    assert b"/Direction /R2L" in ws.scan.read_bytes()


def test_horizontal_books_open_from_left_to_right(ws):
    (ws.pages / "001_1R.jpg").rename(ws.pages / "001_1L.jpg")
    (ws.pages / "001_2L.jpg").rename(ws.pages / "001_2R.jpg")
    main(["pdf", str(ws.video)])
    assert b"/Direction /R2L" not in ws.scan.read_bytes()


def test_a_scan_without_ocr_is_not_searchable(ws, capsys):
    """Results left over from other page images must not be used."""
    ws.transcript.unlink()
    assert main(["pdf", str(ws.video)]) == 0
    assert "not searchable" in capsys.readouterr().out
    assert not (open_pdf(ws).pageAtIndex_(0).string() or "").strip()


def test_an_existing_pdf_is_kept_without_force(ws):
    ws.scan.write_bytes(b"annotated")
    assert main(["pdf", str(ws.video)]) == 1
    assert ws.scan.read_bytes() == b"annotated"
    assert main(["pdf", str(ws.video), "--force"]) == 0
    assert ws.scan.read_bytes().startswith(b"%PDF")


def test_pdf_needs_page_images(tmp_path, capsys):
    video = tmp_path / "book.mov"
    video.touch()
    assert main(["pdf", str(video)]) == 1
    assert "honyomi frames" in capsys.readouterr().err


def test_shaded_paper_turns_white_and_ink_stays_dark():
    paper = page_image()[100:900, 100:800]
    cleaned = clean(paper)
    assert cleaned[50:750, 20:480].min() > 235
    assert cleaned[300:600, 505:525].max() < 90


def test_thin_gray_strokes_become_readable():
    paper = np.full((800, 700, 3), CREAM, np.uint8)
    paper[100:700, 300:303] = (130, 138, 140)
    assert clean(paper)[200:600, 301].mean() < 110


def test_a_pale_desk_is_not_taken_for_paper():
    image = np.full((1000, 900, 3), (150, 205, 225), np.uint8)
    corners = np.array([[100, 100], [800, 160], [800, 900], [100, 900]])
    cv2.fillPoly(image, [corners], CREAM)
    image[250:800, 600:630] = INK
    mask = paper_mask(image)
    assert mask[200:850, 130:770].all()
    assert not mask[:, :80].any()
    assert not mask[:110, 700:].any()


def test_a_picture_at_the_edge_of_the_paper_is_kept():
    image = page_image()
    image[300:700, 100:400] = (160, 60, 30)
    assert paper_mask(image)[320:680, 130:380].all()


def test_a_page_that_is_all_picture_is_kept_whole():
    rng = np.random.default_rng(0)
    image = cv2.resize(rng.integers(0, 255, (9, 9, 3), np.uint8), (900, 1000))
    assert paper_mask(image).all()


def test_dark_pictures_stay_dark():
    paper = page_image()[100:900, 100:800]
    paper[100:700, 50:450] = (60, 60, 60)
    assert clean(paper)[200:600, 150:350].mean() < 130
