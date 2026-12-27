"""Tunable values and pinned versions."""

ANALYSIS_FPS = 10
ANALYSIS_SIZE = (1920, 1080)
MOTION_SIZE = (480, 270)

# Tuned on handheld footage, where a fixed motion threshold missed spreads.
STILL_PERCENTILE = 20
TURN_PERCENTILE = 75
TURN_RATIO = 3.0
MOTION_FLOOR = 1.0
THRESHOLD_POSITION = 0.5
MIN_SPREAD_SECONDS = 0.8

PAGE_SCALE = 1.5
SPREADS_PER_SHEET = 12

LOW_CONFIDENCE = 0.85
