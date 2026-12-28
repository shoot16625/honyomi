from conftest import make_video, spread_image, uniform_text_image

from honyomi.cli import main
from honyomi.pages import find_gutter
from honyomi.workspace import Workspace


def test_gutter_is_found_between_the_text_blocks():
    assert abs(find_gutter(spread_image(gutter=2150)) - 2150) < 60


def test_short_columns_beside_the_gutter_are_not_cut():
    image = spread_image(gutter=2150, short_columns=5)
    assert abs(find_gutter(image) - 2150) < 100


def test_gutter_is_none_without_a_clear_gap():
    assert find_gutter(uniform_text_image()) is None


def test_frames_writes_right_page_before_left(tmp_path):
    video = make_video(tmp_path / "本 棚.mp4", spreads=3)
    assert main(["frames", str(video)]) == 0
    ws = Workspace(video)
    assert [page.name for page in sorted(ws.pages.iterdir())] == [
        "001_1R.jpg",
        "001_2L.jpg",
        "002_1R.jpg",
        "002_2L.jpg",
        "003_1R.jpg",
        "003_2L.jpg",
    ]
    assert (ws.work / "contact_sheet_01.jpg").exists()


def test_frames_replaces_pages_from_an_earlier_run(tmp_path):
    video = make_video(tmp_path / "book.mp4", spreads=1)
    ws = Workspace(video)
    ws.pages.mkdir(parents=True)
    (ws.pages / "009_1R.jpg").write_bytes(b"stale")
    assert main(["frames", str(video)]) == 0
    assert not (ws.pages / "009_1R.jpg").exists()


def test_missing_video_is_an_error(tmp_path, capsys):
    assert main(["frames", str(tmp_path / "none.mov")]) == 1
    assert "none.mov" in capsys.readouterr().err


def test_a_missed_spread_can_be_added_by_time(tmp_path, capsys):
    video = make_video(tmp_path / "book.mp4", spreads=2)
    assert main(["frames", str(video), "--at", "0.3"]) == 0
    assert "3 spreads" in capsys.readouterr().out
    assert (Workspace(video).pages / "003_1R.jpg").exists()


def test_frames_discards_the_old_transcript(tmp_path):
    video = make_video(tmp_path / "book.mp4", spreads=1)
    ws = Workspace(video)
    ws.work.mkdir(parents=True)
    ws.transcript.write_text("old")
    assert main(["frames", str(video)]) == 0
    assert not ws.transcript.exists()


def test_horizontal_books_are_read_from_the_left_page(tmp_path):
    video = make_video(tmp_path / "book.mp4", spreads=1)
    assert main(["frames", str(video), "--horizontal"]) == 0
    pages = sorted(Workspace(video).pages.iterdir())
    assert [page.name for page in pages] == ["001_1L.jpg", "001_2R.jpg"]


def test_missing_ffmpeg_is_explained(tmp_path, monkeypatch, capsys):
    video = tmp_path / "book.mp4"
    video.touch()
    monkeypatch.setenv("PATH", str(tmp_path))
    assert main(["frames", str(video)]) == 1
    assert "ffmpeg is not installed" in capsys.readouterr().err
