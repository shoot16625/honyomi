"""Transcribe page images with NDLOCR-Lite."""

import json
import shutil
from pathlib import Path

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.process import run_tool
from honyomi.workspace import Workspace


def run_ocr(ws: Workspace) -> Path:
    pages = sorted(ws.pages.glob("*.png"))
    if not pages:
        raise HonyomiError("No page images yet. Run: honyomi frames VIDEO")
    shutil.rmtree(ws.ocr, ignore_errors=True)
    ws.ocr.mkdir(parents=True)
    command = ["ndlocr-lite", "--sourcedir", str(ws.pages), "--output", str(ws.ocr), "--json-only"]
    run_tool(command, ws.work / "ocr.log")
    output = ws.work / "text.md"
    output.write_text(combine(ws.ocr, pages), encoding="utf-8")
    return output


def combine(ocr_dir: Path, pages: list[Path]) -> str:
    """Join the results into one document with a section for every page."""
    sections = [f"## {page.stem}\n\n{_page_text(ocr_dir / f'{page.stem}.json')}" for page in pages]
    return "\n\n".join(sections) + "\n"


def _page_text(result: Path) -> str:
    if not result.exists():
        return "(OCR result missing)"
    contents = json.loads(result.read_text(encoding="utf-8"))["contents"]
    lines = [line for block in contents for line in block if line["text"].strip()]
    return "\n".join(_marked(line) for line in lines) or "(no text recognized)"


def _marked(line: dict) -> str:
    return line["text"] if line["confidence"] >= c.LOW_CONFIDENCE else f"[?] {line['text']}"
