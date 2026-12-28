"""Narrate a script and transcribe it back.

Irodori-TTS speaks Japanese; Kokoro speaks the other languages.
"""

from pathlib import Path

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.process import run_tool
from honyomi.workspace import Narration, Workspace


def speak(
    ws: Workspace, narration: Narration, language: str, voice: str | None, force: bool
) -> bool:
    """Write the audio. Return whether it could also be transcribed for checking."""
    text = narration.text.read_text(encoding="utf-8") if narration.text.exists() else ""
    if not text.strip():
        raise HonyomiError(f"Write the narration script first: {narration.text}")
    if c.DOUBT_MARK in text:
        raise HonyomiError(f"Resolve every {c.DOUBT_MARK} in {narration.text} first.")
    if narration.audio.exists() and not force:
        raise HonyomiError(f"{narration.audio} already exists. Use --force to replace it.")
    ws.work.mkdir(parents=True, exist_ok=True)
    wav = ws.work / f"{narration.audio.stem}.wav"
    if language == "ja":
        command = synthesis_command(text, voice or c.DEFAULT_VOICE, wav)
    else:
        command = kokoro_command(narration.text, voice or c.KOKORO_VOICES[language], wav)
    run_tool(command, ws.work / "synthesis.log")
    encoded = ws.work / narration.audio.name
    encode = ["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "128k"]
    run_tool([*encode, str(encoded)], ws.work / "encoding.log")
    encoded.replace(narration.audio)
    try:
        transcribe(wav, narration.heard, ws.work / "transcription.log", language)
    except HonyomiError:
        return False
    return True


def transcribe(audio: Path, output: Path, log: Path, language: str = "ja") -> None:
    written = output.with_name(f"{audio.stem}.txt")
    for old in (written, output):
        old.unlink(missing_ok=True)
    run_tool(transcription_command(audio, output.parent, language), log)
    # mlx_whisper reports success even when it skips a file.
    if not written.exists():
        raise HonyomiError(f"Transcription failed. See {log}")
    written.replace(output)


def synthesis_command(text: str, voice: str, output: Path) -> list[str]:
    command = ["uv", "run", "--no-sync", "--directory", str(c.IRODORI_DIR), "python", "infer.py"]
    command += [
        "--hf-checkpoint",
        c.IRODORI_MODEL,
        "--model-device",
        "mps",
        "--codec-device",
        "mps",
    ]
    command += ["--text", text, "--voice-caption", voice, "--style-caption", c.STYLE]
    return [*command, "--seed", str(c.SEED), "--output-wav", str(output)]


def kokoro_command(text_file: Path, voice: str, output: Path) -> list[str]:
    package, torch = c.KOKORO_REQUIREMENTS
    script = Path(__file__).with_name("kokoro_script.py")
    command = ["uvx", "--python", "3.12", "--from", package, "--with", torch, "python"]
    return [*command, str(script), str(text_file), voice, str(output)]


def transcription_command(audio: Path, folder: Path, language: str) -> list[str]:
    command = ["uvx", "--python", "3.12", "--from", c.WHISPER_REQUIREMENT, "mlx_whisper"]
    command += ["--model", c.WHISPER_MODEL, "--language", language, "--output-format", "txt"]
    return [*command, "--output-dir", str(folder), str(audio)]
