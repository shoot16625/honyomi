import numpy as np

from honyomi.spreads import find_spreads


def series(runs: list[tuple[int, float]]) -> tuple[np.ndarray, np.ndarray]:
    motion = np.concatenate([np.full(count, value, dtype=float) for count, value in runs])
    return motion, np.full(len(motion), 100.0)


def test_each_interval_between_turns_is_one_spread():
    assert len(find_spreads(*series([(20, 3), (15, 20)] * 4 + [(20, 3)]), fps=10)) == 5


def test_no_page_turn_is_one_spread():
    assert len(find_spreads(*series([(50, 3)]), fps=10)) == 1


def test_perfectly_still_video_is_one_spread():
    assert len(find_spreads(*series([(50, 0)]), fps=10)) == 1


def test_handheld_shake_does_not_split_a_spread():
    shake = np.random.default_rng(0).uniform(2, 7, 30)
    turn = np.full(15, 20.0)
    motion = np.concatenate([shake, turn, shake, turn, shake])
    assert len(find_spreads(motion, np.ones_like(motion), fps=10)) == 3


def test_short_pause_within_a_turn_is_ignored():
    runs = [(20, 3), (8, 20), (5, 3), (8, 20), (20, 3)]
    assert len(find_spreads(*series(runs), fps=10)) == 2


def test_rare_quick_turns_are_still_found():
    assert len(find_spreads(*series([(300, 3), (6, 20), (300, 3)]), fps=10)) == 2


def test_best_is_the_sharpest_moment():
    motion, sharpness = series([(20, 3)])
    sharpness[12] = 999
    assert find_spreads(motion, sharpness, fps=10)[0].best == 1.2
