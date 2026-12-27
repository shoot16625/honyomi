import numpy as np

from honyomi.spreads import Spread, describe_doubts, find_spreads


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


def test_gentle_turns_are_found_among_brisk_ones():
    runs = [(20, 3)]
    for turn in (20, 20, 20, 10, 10):
        runs += [(10, turn), (20, 3)]
    assert len(find_spreads(*series(runs), fps=10)) == 6


def test_turns_are_found_in_shaky_footage():
    assert len(find_spreads(*series([(20, 5), (10, 14)] * 3 + [(20, 5)]), fps=10)) == 4


def test_a_hold_too_short_to_use_is_mentioned():
    motion, sharpness = series([(20, 3), (10, 20), (7, 3), (10, 20), (20, 3)])
    doubts = describe_doubts(motion, find_spreads(motion, sharpness, fps=10), fps=10)
    assert len(doubts) == 1 and "3.0s" in doubts[0]


def test_an_unusually_long_spread_is_mentioned():
    spreads = [Spread(0, 2, 1), Spread(3, 5, 4), Spread(6, 14, 7), Spread(15, 17, 16)]
    doubts = describe_doubts(np.full(170, 3.0), spreads, fps=10)
    assert len(doubts) == 1 and "6.0-14.0s" in doubts[0]


def test_a_long_video_with_one_spread_is_mentioned():
    assert describe_doubts(np.full(300, 3.0), [Spread(0, 30, 5)], fps=10)


def test_an_ordinary_video_raises_no_doubts():
    motion, sharpness = series([(20, 3), (15, 20)] * 4 + [(20, 3)])
    assert describe_doubts(motion, find_spreads(motion, sharpness, fps=10), fps=10) == []


def test_a_momentary_jolt_does_not_split_a_spread():
    runs = [(20, 3), (10, 20), (10, 3), (1, 12), (10, 3), (10, 20), (20, 3)]
    assert len(find_spreads(*series(runs), fps=10)) == 3
