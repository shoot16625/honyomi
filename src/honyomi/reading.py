"""Draft the script for a reading from the transcript, so an agent only has to correct it."""

import re

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.workspace import Workspace

PAGE_HEADING = re.compile(r"^## (\d+_(?:0F|1R|2L|1L|2R))$", re.MULTILINE)
NEARBY_PAGES = 6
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
    parts = PAGE_HEADING.split(transcript)[1:]
    pages = {
        name: [line.strip() for line in body.split("\n") if line.strip()]
        for name, body in zip(parts[::2], parts[1::2], strict=True)
    }
    page_numbers = _find_page_numbers(pages)
    script = ""
    for name, lines in pages.items():
        for index, line in enumerate(_spoken_lines(name, lines)):
            if (name, index) not in page_numbers:
                script = _append(script, line)
    return script.rstrip("\n") + "\n"


def _spoken_lines(page: str, lines: list[str]) -> list[str]:
    if lines == [c.NO_TEXT]:
        return []
    if lines == [c.MISSING_RESULT]:
        return [f"{c.DOUBT_MARK} {c.MISSING_RESULT[:-1]}: {page})"]
    return lines


def _find_page_numbers(pages: dict[str, list[str]]) -> set[tuple[str, int]]:
    """Find numbers at the page edges that count up with the pages, not chapters or years."""
    candidates = []
    for name, lines in pages.items():
        spread, side = name.split("_")
        position = 2 * int(spread) + (side[0] == "2")
        for index in {0, len(lines) - 1} if lines else ():
            if lines[index].isdecimal():
                candidates.append((name, index, position, int(lines[index]) - position))
    return {
        (name, index)
        for name, index, position, offset in candidates
        if any(
            offset == other_offset and 0 < abs(position - other) <= NEARBY_PAGES
            for _, _, other, other_offset in candidates
        )
    }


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
    if script[-1] == "-" and script[-2:-1].isalpha() and line[0].islower():
        return script[:-1] + line
    return f"{script} {line}"
