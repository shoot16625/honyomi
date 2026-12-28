"""Draft the script for a reading from the transcript, so an agent only has to correct it."""

import re

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.workspace import Workspace

SENTENCE_END = re.compile(r"[。．！？!?.…][」』）)”\"’']*$|[」』]$")
FIRST_CJK = "\u2e80"


def write_draft(ws: Workspace, force: bool) -> str:
    if not ws.transcript.exists():
        raise HonyomiError("No transcript yet. Run: honyomi ocr VIDEO")
    if ws.reading.text.exists() and not force:
        raise HonyomiError(f"{ws.reading.text} already exists. Use --force to replace it.")
    text = draft(ws.transcript.read_text(encoding="utf-8"))
    ws.reading.text.write_text(text, encoding="utf-8")
    return text


def draft(transcript: str) -> str:
    """Join the printed lines into sentences, across pages."""
    script = ""
    for section in transcript.split("## ")[1:]:
        name, _, body = section.partition("\n")
        for line in _spoken_lines(name.strip(), body.split("\n")):
            script = _append(script, line)
    return script.rstrip("\n") + "\n"


def _spoken_lines(page: str, body: list[str]) -> list[str]:
    lines = [line.strip() for line in body if line.strip()]
    if lines == [c.NO_TEXT]:
        return []
    if lines == [c.MISSING_RESULT]:
        return [f"{c.DOUBT_MARK} {c.MISSING_RESULT[:-1]}: {page})"]
    # Page numbers sit at the edge of a page.
    if lines and lines[0].isdecimal():
        lines = lines[1:]
    if lines and lines[-1].isdecimal():
        lines = lines[:-1]
    return lines


def _append(script: str, line: str) -> str:
    if line.startswith(c.DOUBT_MARK):
        separator = "" if script.endswith("\n") or not script else "\n"
        return f"{script}{separator}{line}\n"
    if SENTENCE_END.search(line):
        line += "\n"
    if not script or script.endswith("\n"):
        return script + line
    if script[-1] >= FIRST_CJK or line[0] >= FIRST_CJK:
        return script + line
    if re.search(r"[a-z]-$", script) and line[0].islower():
        return script[:-1] + line
    return f"{script} {line}"
