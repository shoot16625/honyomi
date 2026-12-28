import pytest

from honyomi.cli import main
from honyomi.reading import draft
from honyomi.workspace import Workspace


def test_lines_are_joined_up_to_the_end_of_a_sentence():
    text = "## 001_1R\n\n犬を二疋つれ\nて、歩きました。\n「寒いね。」\nと言いました。\n"
    assert draft(text) == "犬を二疋つれて、歩きました。\n「寒いね。」\nと言いました。\n"


def test_a_sentence_can_continue_on_the_next_page():
    assert draft("## 001_1R\n\nちょっとまごつい\n\n## 001_2L\n\nて、\n行った。\n") == (
        "ちょっとまごついて、行った。\n"
    )


def test_western_words_are_joined_with_spaces_or_at_hyphens():
    text = "## 001_1L\n\nThe har-\nbor town had\nthree clocks.\n"
    assert draft(text) == "The harbor town had three clocks.\n"


def test_page_numbers_are_dropped():
    text = "## 001_1R\n\n12\n春\n1999\n夏。\n\n## 001_2L\n\n秋。\n13\n"
    assert draft(text) == "春1999夏。\n秋。\n"


def test_page_numbers_on_unsplit_spreads_are_dropped():
    assert draft("## 001_0F\n\n春。\n12\n\n## 002_0F\n\n秋。\n14\n") == "春。\n秋。\n"


def test_other_numbers_at_the_page_edges_are_kept():
    text = "## 001_1L\n\n3\nHe was born in\n1984\n\n## 001_2R\n\nand grew up.\n45\n"
    assert draft(text + "\n## 002_1L\n\nThe end.\n46\n") == (
        "3 He was born in 1984 and grew up.\nThe end.\n"
    )


def test_hash_marks_in_the_book_are_kept():
    text = "## 001_1L\n\nUse ## for headings.\n## Setup\nInstall it.\n"
    assert draft(text) == "Use ## for headings.\n## Setup Install it.\n"


def test_accented_words_are_joined_at_hyphens():
    assert draft("## 001_1L\n\nla liber-\nté et l’éga-\nlité.\n") == "la liberté et l’égalité.\n"
    assert draft("## 001_1L\n\nproté-\ngé.\n") == "protégé.\n"


def test_doubtful_lines_stand_alone_with_their_mark():
    text = "## 001_1R\n\n山へ\n[?] 行っだ\n帰る。\n"
    assert draft(text) == "山へ\n[?] 行っだ\n帰る。\n"


def test_unread_pages_stay_visible():
    text = "## 001_1R\n\n(OCR result missing)\n\n## 001_2L\n\n(no text recognized)\n"
    assert draft(text) == "[?] (OCR result missing: 001_1R)\n"


@pytest.fixture
def ws(tmp_path):
    video = tmp_path / "book.mov"
    video.touch()
    workspace = Workspace(video)
    workspace.work.mkdir(parents=True)
    workspace.transcript.write_text("## 001_1R\n\n本文。\n")
    return workspace


def test_draft_writes_the_script_for_a_reading(ws):
    assert main(["draft", str(ws.video)]) == 0
    assert ws.reading.text.read_text() == "本文。\n"


def test_draft_keeps_a_corrected_script_without_force(ws):
    ws.reading.text.write_text("直した本文。")
    assert main(["draft", str(ws.video)]) == 1
    assert ws.reading.text.read_text() == "直した本文。"
    assert main(["draft", str(ws.video), "--force"]) == 0
    assert ws.reading.text.read_text() == "本文。\n"


def test_draft_needs_the_transcript(ws, capsys):
    ws.transcript.unlink()
    assert main(["draft", str(ws.video)]) == 1
    assert "honyomi ocr" in capsys.readouterr().err
