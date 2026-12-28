import json
import platform

import cv2
import numpy as np
import pytest
from conftest import CREAM, INK, WOOD

from honyomi.cli import main
from honyomi.paper import clean, find_page, measure_colors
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
    workspace.frames.mkdir()
    for number in range(3):
        jpeg = cv2.imencode(".jpg", page_image())[1].tobytes()
        (workspace.frames / f"{number}.jpg").write_bytes(jpeg)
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


PALE_WOOD = (150, 205, 225)
COLORS = measure_colors([page_image()] * 3)


def cleaned(image: np.ndarray) -> np.ndarray:
    return clean(image, COLORS, np.ones(image.shape[:2], bool))


def photo(height: int, width: int) -> np.ndarray:
    rng = np.random.default_rng(1)
    small = rng.integers(20, 170, (6, 6, 3), np.uint8)
    return cv2.resize(small, (width, height), interpolation=cv2.INTER_CUBIC)


def test_shaded_paper_turns_white_and_ink_stays_dark():
    result = cleaned(page_image()[100:900, 100:800])
    assert result[50:750, 20:480].min() > 225
    assert result[300:600, 505:525].max() < 90


def test_thin_gray_strokes_become_readable():
    paper = np.full((800, 700, 3), CREAM, np.uint8)
    paper[100:700, 300:303] = (130, 138, 140)
    assert cleaned(paper)[200:600, 301].mean() < 110


def print_with_hairlines() -> np.ndarray:
    """Characters with thick stems and hairline bars, as in Mincho type."""
    paper = np.full((800, 700, 3), CREAM, np.uint8)
    for y in range(100, 700, 40):
        for x in range(100, 600, 40):
            paper[y : y + 26, x : x + 4] = paper[y : y + 26, x + 20 : x + 24] = INK
            paper[y + 12 : y + 14, x + 4 : x + 20] = (np.array(CREAM) * 0.87).astype(np.uint8)
    return paper


def test_hairlines_beside_thick_strokes_are_kept():
    result = cleaned(print_with_hairlines())
    assert result[112:114, 108:116].mean() < 215


def test_print_showing_through_the_paper_disappears():
    paper = print_with_hairlines()
    behind = np.full((800, 700), 1.0, np.float32)
    behind[720:760, 100:600:12] = 0.7
    behind = cv2.GaussianBlur(behind, (0, 0), 4)[..., None]
    result = cleaned((paper * behind).astype(np.uint8))
    assert result[720:760, 100:600].min() > 235


def test_pale_figures_keep_their_colors():
    paper = np.full((800, 700, 3), CREAM, np.uint8)
    tints = [(200, 235, 180), (180, 200, 235), (180, 180, 180)]
    for number, tint in enumerate(tints):
        paper[300:600, 100 + 150 * number : 250 + 150 * number] = tint
    result = cleaned(paper).astype(int)
    white, green, orange, gray = (result[450, x] for x in (50, 175, 325, 475))
    assert white.min() > 245
    assert green[1] - green[2] > 40
    assert orange[2] - orange[0] > 30
    assert gray.max() < 225


@pytest.mark.parametrize("color", [(120, 50, 20), (25, 25, 25), (190, 215, 120)])
def test_covers_and_colored_pages_are_left_alone(color):
    cover = np.full((800, 700, 3), color, np.uint8)
    cv2.putText(cover, "TITLE", (100, 300), 0, 4, (255, 255, 255), 12)
    assert np.abs(cleaned(cover).astype(int) - cover).max() < 10


def desk_with_paper(desk: tuple[int, int, int]) -> np.ndarray:
    image = np.full((1000, 900, 3), desk, np.uint8)
    corners = np.array([[100, 100], [800, 160], [800, 900], [100, 900]])
    cv2.fillPoly(image, [corners], CREAM)
    image[250:800, 600:630] = INK
    return image


@pytest.mark.parametrize("desk", [WOOD, PALE_WOOD, (30, 30, 30)])
def test_the_desk_is_not_taken_for_paper(desk):
    image = desk_with_paper(desk)
    mask = find_page(image, measure_colors([image] * 3))
    assert mask[200:850, 130:770].all()
    assert not mask[:, :80].any()
    assert not mask[:110, 700:].any()


def test_other_things_on_the_desk_are_left_out():
    image = desk_with_paper(PALE_WOOD)
    mask_without = find_page(image, measure_colors([image] * 3))
    image[0:60, 0:300] = (200, 200, 200)
    assert (find_page(image, measure_colors([image] * 3)) == mask_without).mean() > 0.98


@pytest.mark.parametrize("area", [np.s_[100:500, 100:800], np.s_[100:900, 100:450]])
def test_photos_that_reach_the_edge_of_the_paper_are_kept(area):
    image = page_image()
    image[area] = photo(*image[area].shape[:2])
    assert find_page(image, COLORS)[110:890, 110:790].all()


def test_a_page_beside_a_dark_gutter_is_kept():
    image = np.full((1500, 2700, 3), WOOD, np.uint8)
    image[20:1480, 30:2670] = CREAM
    image[20:1480, 1320:1380] = (90, 95, 100)
    assert find_page(image, COLORS)[40:1460, 50:2650].all()


def test_a_photo_that_fills_the_frame_is_kept_whole():
    assert find_page(photo(1000, 900), COLORS).all()


def test_nothing_is_cropped_when_the_desk_is_unknown():
    """One or two frames cannot tell a desk from a photo."""
    image = page_image()
    assert find_page(image, measure_colors([image])).all()
