from conftest import make_video, spread_image, uniform_text_image

from honyomi.cli import main
from honyomi.pages import find_gutter
from honyomi.workspace import Workspace


def test_gutter_is_found_between_the_text_blocks():
    assert abs(find_gutter(spread_image(gutter=2150)) - 2150) < 60


def test_gutter_is_none_without_a_clear_gap():
    assert find_gutter(uniform_text_image()) is None


def test_frames_writes_right_page_before_left(tmp_path):
    video = make_video(tmp_path / "本 棚.mp4", spreads=3)
    assert main(["frames", str(video)]) == 0
    ws = Workspace(video)
    assert [page.name for page in sorted(ws.pages.iterdir())] == [
        "001_1R.png",
        "001_2L.png",
        "002_1R.png",
        "002_2L.png",
        "003_1R.png",
        "003_2L.png",
    ]
    assert (ws.work / "contact_sheet_01.jpg").exists()


def test_frames_replaces_pages_from_an_earlier_run(tmp_path):
    video = make_video(tmp_path / "book.mp4", spreads=1)
    ws = Workspace(video)
    ws.pages.mkdir(parents=True)
    (ws.pages / "009_1R.png").write_bytes(b"stale")
    assert main(["frames", str(video)]) == 0
    assert not (ws.pages / "009_1R.png").exists()


def test_missing_video_is_an_error(tmp_path, capsys):
    assert main(["frames", str(tmp_path / "none.mov")]) == 1
    assert "none.mov" in capsys.readouterr().err
