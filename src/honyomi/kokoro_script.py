"""Run inside the Kokoro environment: kokoro_script.py TEXT_FILE VOICE OUTPUT_WAV."""

import sys
from pathlib import Path

from kokoro_mlx import KokoroTTS

text_file, voice, output = sys.argv[1:]
KokoroTTS.from_pretrained().save(Path(text_file).read_text(encoding="utf-8"), output, voice=voice)
