"""Tunable values and pinned versions."""

from pathlib import Path

ANALYSIS_FPS = 10
ANALYSIS_SIZE = (1920, 1080)
MOTION_SIZE = (480, 270)

# Tuned on handheld footage, where a fixed motion threshold missed spreads.
STILL_PERCENTILE = 20
TURN_PERCENTILE = 75
TURN_RATIO = 2.5
MOTION_FLOOR = 1.0
# Low on purpose: a repeated spread is harmless, a missed one loses pages.
THRESHOLD_POSITION = 0.3
MIN_SPREAD_SECONDS = 0.8

SHORT_HOLD_SECONDS = 0.5
LONG_SPREAD_RATIO = 2.5
LONG_SPREAD_SECONDS = 10.0

# Frames around the sharpest one that are merged into the image of a spread.
MERGE_FPS = 10
MERGE_SECONDS = 1.6

PAGE_SCALE = 1.5
PAGE_QUALITY = 92
SPREADS_PER_SHEET = 12

LOW_CONFIDENCE = 0.85
DOUBT_MARK = "[?]"
MISSING_RESULT = "(OCR result missing)"
NO_TEXT = "(no text recognized)"

SCAN_QUALITY = 80
SCAN_PAGE_HEIGHT = 595  # A5, in points

NDLOCR_REQUIREMENT = "ndlocr-lite==2.0.0"

IRODORI_REPOSITORY = "https://github.com/Aratako/Irodori-TTS.git"
IRODORI_COMMIT = "f3c7855777276a46fc8114034226fb2288b53424"
IRODORI_DIR = Path.home() / "Library/Caches/honyomi/irodori-tts"
IRODORI_MODEL = "Aratako/Irodori-TTS-v5-Small"
WHISPER_REQUIREMENT = "mlx-whisper==0.4.3"
WHISPER_MODEL = "mlx-community/whisper-large-v3-turbo-q4"
DOWNLOAD_NOTICE = (
    "Setup downloads about 7 GB, including the 4.4 GB voice model. "
    "To start, run: honyomi setup --yes"
)

DEFAULT_VOICE = "落ち着いた低めの声の中年男性。温かみのあるナレーター"
STYLE = "落ち着いて、聞き取りやすく語りかけるように朗読する"
SEED = 42

# kokoro-mlx 0.1.4 cannot speak English with newer torch versions.
KOKORO_REQUIREMENT = "kokoro-mlx==0.1.4"
KOKORO_EXTRAS = (
    "torch<2.10",
    "en-core-web-sm @ https://github.com/explosion/spacy-models/releases/download/"
    "en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl",
)
# It takes at most 510 sounds at a time, and a letter can stand for more than one.
KOKORO_LONGEST_PIECE = 300
KOKORO_VOICES = {
    "en": "af_heart",
    "es": "ef_dora",
    "fr": "ff_siwis",
    "it": "if_sara",
    "pt": "pf_dora",
}
NARRATION_LANGUAGES = ("ja", *KOKORO_VOICES)
