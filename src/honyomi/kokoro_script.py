"""Run inside the Kokoro environment: kokoro_script.py PIECES_FILE VOICE OUTPUT_WAV.

The file holds one piece of text per line, each short enough for the model.
"""

import sys
import wave
from pathlib import Path

import numpy as np
from kokoro_mlx import KokoroTTS

RATE = 24000
PAUSE = np.zeros(int(0.3 * RATE), np.float32)

pieces_file, voice, output = sys.argv[1:]
model = KokoroTTS.from_pretrained()
clips = []
for piece in Path(pieces_file).read_text(encoding="utf-8").splitlines():
    clips += [np.asarray(model.generate(piece, voice=voice).audio, np.float32).ravel(), PAUSE]

audio = np.clip(np.concatenate(clips), -1, 1)
with wave.open(output, "wb") as file:
    file.setnchannels(1)
    file.setsampwidth(2)
    file.setframerate(RATE)
    file.writeframes((audio * 32767).astype("<i2").tobytes())
